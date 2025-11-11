"""Storage layer for assignments and audit data with workload tracking"""
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import pytz
from ..utils.config import Config
import os
 
class Storage:
    def __init__(self, use_servicenow: bool = False, sn_client=None):
        self.storage_file = Path(Config.STORAGE_FILE)
        self.workload_file = Path(Config.OUTPUT_DIR) / "workload_tracking.xlsx"
        self.storage_file.parent.mkdir(exist_ok=True)
       
        # ServiceNow integration
        self.use_servicenow = use_servicenow if use_servicenow is not None else Config.SERVICENOW_ENABLED
        self.sn_client = sn_client
       
        # ServiceNow table names from Config
        self.sn_assignments_table = Config.SERVICENOW_ASSIGNMENTS_TABLE
        self.sn_workload_table = Config.SERVICENOW_WORKLOAD_TABLE
       
        self._initialize_storage()
   
    def _initialize_storage(self):
        """Initialize storage files if they don't exist"""
        if not self.storage_file.exists():
            # Create empty DataFrame with columns
            columns = [
                'timestamp', 'incident_short_desc', 'category', 'subcategory',
                'priority', 'opened_at', 'top1_recommended', 'top1_score',
                'selected_person', 'action', 'llm_explanation', 'time_saved_minutes',
                'top1_user_id', 'selected_user_id', 'assignment_id', 'status'
            ]
            df = pd.DataFrame(columns=columns)
            df.to_excel(self.storage_file, index=False)
       
        if not self.workload_file.exists():
            # Create workload tracking file
            workload_columns = [
                'assignment_id', 'user_id', 'incident_short_desc', 'priority',
                'assigned_at', 'closed_at', 'status', 'workload_count'
            ]
            df = pd.DataFrame(columns=workload_columns)
            df.to_excel(self.workload_file, index=False)
   
    def _sanitize_for_json(self, obj):
        """Convert non-JSON-serializable objects to strings"""
        if obj is None:
            return ''
        elif isinstance(obj, pd.Timestamp):
            return obj.isoformat()
        elif isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, (int, float)):
            return obj
        elif isinstance(obj, bool):
            return obj
        else:
            return str(obj) if obj is not None else ''
    
    def save_assignment(self, incident: Dict, recommendations: Dict,
                       selected_person: str, action: str, selected_user_id: str = None) -> str:
        """
        Save assignment DIRECTLY to ServiceNow (no fallback/Excel).
        AI Agent updates both u_assignment_tracking and u_workload_trackings tables.
       
        Args:
            incident: Incident data
            recommendations: LLM recommendations
            selected_person: Person assigned (or "OVERRIDE-{name}")
            action: "Accept" or "Override"
            selected_user_id: Optional user ID if available
           
        Returns:
            assignment_id: Unique identifier for the assignment
        """
        assignment_id = f"ASSIGN_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{selected_user_id}"
        top1 = recommendations.get('top1', {})
       
        # Get short description - try multiple field names
        short_desc = (incident.get('short_description') or
                     incident.get('incident_short_desc') or
                     incident.get('description') or
                     '')[:100]
       
        # ✅ PRIMARY: Save directly to ServiceNow (NO FALLBACK)
        if not self.use_servicenow or not self.sn_client:
            print("❌ ERROR: ServiceNow is required! Cannot save assignment.")
            raise ValueError("ServiceNow is not configured. Set SERVICENOW_ENABLED=true in .env")
       
        try:
            # 1️⃣ Create assignment record in u_assignment_tracking
            # IMPORTANT: Sanitize all values to be JSON-serializable
            
            # Extract incident_id from incident data (try multiple field names)
            incident_id = (incident.get('sys_id') or 
                          incident.get('incident_id') or 
                          incident.get('number') or 
                          incident.get('u_number') or 
                          '')
            
            # ✅ Extract incident_number (user-friendly ID like INC00116)
            incident_number = (incident.get('number') or 
                              incident.get('u_number') or 
                              incident.get('incident_number') or 
                              '')
            
            assignment_data = {
                'incident_id': self._sanitize_for_json(incident_id),
                'incident_number': self._sanitize_for_json(incident_number),
                'assignment_id': self._sanitize_for_json(assignment_id),
                'incident_short_desc': self._sanitize_for_json(short_desc),
                'incident_description': self._sanitize_for_json(incident.get('description') or incident.get('incident_description') or ''),
                'category': self._sanitize_for_json(incident.get('category', '')),
                'subcategory': self._sanitize_for_json(incident.get('subcategory', '')),
                'priority': self._sanitize_for_json(incident.get('priority', '')),
                'opened_at': self._sanitize_for_json(incident.get('opened_at', '')),
               
                'top1_recommended': self._sanitize_for_json(top1.get('name', 'N/A')),
                'top1_user_id': self._sanitize_for_json(top1.get('user_id', 'N/A')),
                'top1_score': int(top1.get('recommendation_score', 0)),
               
                'selected_person': self._sanitize_for_json(selected_person),
                'selected_user_id': self._sanitize_for_json(selected_user_id or 'N/A'),
                'action': self._sanitize_for_json(action),
                'status': 'OPEN',
               
                'llm_explanation': self._sanitize_for_json(recommendations.get('overall_analysis', '')),
                'time_saved_minutes': int(self._estimate_time_saved(action)),
                'assigned_at': self._sanitize_for_json(datetime.now().isoformat()),
                'assigned_by': 'AI_Assignment_System',
                'timestamp': self._sanitize_for_json(datetime.now().isoformat())
            }
           
            print(f"📤 Saving assignment to ServiceNow table: {self.sn_assignments_table}")
            # Create the assignment record in ServiceNow
            sys_id = self.sn_client.create_assignment_record(assignment_data)
            print(f"✅ Assignment created in ServiceNow (sys_id: {sys_id})")
           
            # 2️⃣ Update workload in u_workload_trackings
            self._update_workload_in_sn(assignment_id, selected_user_id, incident, 'OPEN')
           
            # 3️⃣ Recommendations table - SKIPPED (table not available in ServiceNow)
           
            print(f"✅ Successfully saved assignment: {selected_person}")
            print(f"   - Assignment ID: {assignment_id}")
            print(f"   - ServiceNow Table: {self.sn_assignments_table}")
            print(f"   - Workload Table: {self.sn_workload_table}")
           
            return assignment_id
           
        except Exception as e:
            print(f"❌ CRITICAL: Failed to save assignment to ServiceNow: {e}")
            raise  # Re-raise error - DO NOT FALLBACK
   
    def get_user_workload(self, user_id: str) -> int:
        """Get current open workload for user from ServiceNow (PRIMARY SOURCE)"""
        # ✅ ONLY ServiceNow - NO fallback
        if not self.use_servicenow or not self.sn_client:
            print("⚠️ Warning: ServiceNow not available for workload check")
            return 0
       
        try:
            # Fetch open assignments for this user from ServiceNow
            assignments_df = self.sn_client.get_assignments(
                query=f'selected_user_id={user_id}^status=OPEN'
            )
            if assignments_df is not None and len(assignments_df) > 0:
                count = len(assignments_df)
                print(f"📊 User {user_id} current workload: {count} assignments")
                return count
            else:
                print(f"📊 User {user_id} has no open assignments")
                return 0
        except Exception as e:
            print(f"❌ Error getting workload from ServiceNow: {e}")
            # DO NOT FALLBACK - raise error so user knows there's a problem
            raise ValueError(f"Cannot fetch workload from ServiceNow: {e}")
   
    def get_user_max_concurrent(self, roster_df: pd.DataFrame, user_id: str) -> int:
        """Get max concurrent limit for a user from roster"""
        # Use the configured column name from Config
        user_id_col = Config.ROSTER_COLS.get('user_id', 'u_user_id')
       
        # Try multiple field names
        if user_id_col in roster_df.columns:
            user_row = roster_df[roster_df[user_id_col] == user_id]
        elif 'u_user_id' in roster_df.columns:
            user_row = roster_df[roster_df['u_user_id'] == user_id]
        elif 'user_id' in roster_df.columns:
            user_row = roster_df[roster_df['user_id'] == user_id]
        else:
            return 0  # Column not found
       
        if len(user_row) == 0:
            return 0
       
        # Also fix max_concurrent column access
        max_concurrent_col = Config.ROSTER_COLS.get('max_concurrent', 'u_max_concurrent')
        max_concurrent = 0
       
        if max_concurrent_col in user_row.columns:
            max_concurrent = user_row.iloc[0].get(max_concurrent_col, 0)
        elif 'u_max_concurrent' in user_row.columns:
            max_concurrent = user_row.iloc[0].get('u_max_concurrent', 0)
        else:
            max_concurrent = user_row.iloc[0].get('max_concurrent', 0)
       
        # Convert to int (ServiceNow may return strings)
        try:
            return int(max_concurrent) if max_concurrent else 0
        except (ValueError, TypeError):
            return 0
   
    def is_user_available(self, user_id: str, roster_df: pd.DataFrame) -> bool:
        """
        Check if user has capacity for new assignment.
        Uses ONLY ServiceNow as source of truth.
        """
        try:
            current_workload = self.get_user_workload(user_id)
            max_concurrent = self.get_user_max_concurrent(roster_df, user_id)
           
            # Ensure both are integers for comparison
            current_workload = int(current_workload)
            max_concurrent = int(max_concurrent)
           
            # If max_concurrent is 0 or not set, assume unlimited capacity
            if max_concurrent <= 0:
                print(f"✅ User {user_id}: Unlimited capacity")
                return True
           
            # Check if current workload is below max
            is_available = current_workload < max_concurrent
            status = "✅ Available" if is_available else "❌ At capacity"
            print(f"{status} - User {user_id}: {current_workload}/{max_concurrent} tasks")
            return is_available
           
        except Exception as e:
            print(f"❌ Error checking availability for user {user_id}: {e}")
            # DO NOT FALLBACK - let the error propagate
            raise
   
    def get_all_open_assignments(self) -> pd.DataFrame:
        """Get all open assignments from ServiceNow ONLY"""
        if not self.use_servicenow or not self.sn_client:
            print("⚠️ ServiceNow not available")
            return pd.DataFrame()
       
        try:
            # Get all OPEN assignments from ServiceNow
            assignments_df = self.sn_client.get_assignments(query='status=OPEN')
            return assignments_df if assignments_df is not None else pd.DataFrame()
        except Exception as e:
            print(f"❌ Error fetching open assignments: {e}")
            return pd.DataFrame()
   
    def close_assignment(self, assignment_id: str) -> bool:
        """Close an assignment in ServiceNow ONLY (NO FALLBACK)"""
        # ✅ ONLY ServiceNow - NO FALLBACK
        if not self.use_servicenow or not self.sn_client:
            print("❌ ERROR: ServiceNow is required!")
            raise ValueError("ServiceNow is not configured. Cannot close assignment.")
       
        try:
            # Find assignment by assignment_id
            assignments_df = self.sn_client.get_assignments(query=f'assignment_id={assignment_id}')
            if assignments_df is not None and len(assignments_df) > 0:
                sys_id = assignments_df.iloc[0].get('sys_id')
                if sys_id:
                    success = self.sn_client.update_assignment_status(sys_id, 'CLOSED')
                    if success:
                        print(f"✅ Assignment closed in ServiceNow: {assignment_id}")
                        return True
                    else:
                        print(f"❌ Failed to close assignment in ServiceNow: {assignment_id}")
                        return False
            else:
                print(f"⚠️ Assignment not found: {assignment_id}")
                return False
        except Exception as e:
            print(f"❌ CRITICAL: Error closing assignment in ServiceNow: {e}")
            raise  # DO NOT FALLBACK
   
    def get_statistics(self) -> Dict:
        """Get audit statistics from ServiceNow ONLY"""
        if not self.use_servicenow or not self.sn_client:
            return {
                'total_assignments': 0,
                'acceptance_rate': 0,
                'total_time_saved': 0,
                'open_assignments': 0,
                'closed_assignments': 0
            }
       
        try:
            # Get all assignments from ServiceNow
            all_assignments = self.sn_client.get_assignments()
            
            if all_assignments is None or len(all_assignments) == 0:
                return {
                    'total_assignments': 0,
                    'acceptance_rate': 0,
                    'total_time_saved': 0,
                    'open_assignments': 0,
                    'closed_assignments': 0
                }
           
            total = len(all_assignments)
            # Count by action type (Accept/Override)
            action_col = 'action' if 'action' in all_assignments.columns else 'u_action'
            accepts = len(all_assignments[all_assignments[action_col] == 'Accept']) if action_col in all_assignments.columns else 0
            
            # Count by status
            status_col = 'status' if 'status' in all_assignments.columns else 'u_status'
            open_count = len(all_assignments[all_assignments[status_col] == 'OPEN']) if status_col in all_assignments.columns else 0
            closed_count = len(all_assignments[all_assignments[status_col] == 'CLOSED']) if status_col in all_assignments.columns else 0
           
            return {
                'total_assignments': total,
                'acceptance_rate': (accepts / total * 100) if total > 0 else 0,
                'total_time_saved': 0,  # Would need to sum from ServiceNow
                'open_assignments': open_count,
                'closed_assignments': closed_count
            }
        except Exception as e:
            print(f"❌ Error getting statistics: {e}")
            return {
                'total_assignments': 0,
                'acceptance_rate': 0,
                'total_time_saved': 0,
                'open_assignments': 0,
                'closed_assignments': 0
            }
   
    def get_all_assignments(self) -> pd.DataFrame:
        """Get all assignment history from ServiceNow ONLY"""
        # ✅ ONLY ServiceNow
        if not self.use_servicenow or not self.sn_client:
            print("⚠️ ServiceNow not available")
            return pd.DataFrame()
       
        try:
            assignments_df = self.sn_client.get_assignments()
            return assignments_df if assignments_df is not None else pd.DataFrame()
        except Exception as e:
            print(f"❌ Error getting assignments: {e}")
            return pd.DataFrame()
   
    def _estimate_time_saved(self, action: str) -> float:
        """Estimate time saved (in minutes)"""
        # Accept saves ~10 minutes, Override saves ~5 minutes
        return 10.0 if action == 'Accept' else 5.0
   
    # ServiceNow Integration Methods
    def _save_to_servicenow(self, assignment_id: str, incident: Dict, recommendations: Dict,
                            selected_person: str, action: str, selected_user_id: str) -> bool:
        """Save assignment to ServiceNow tables"""
        if not self.use_servicenow or not self.sn_client:
            return False
       
        try:
            top1 = recommendations.get('top1', {})
           
            # Get short description - try multiple field names
            short_desc = (incident.get('short_description') or
                         incident.get('incident_short_desc') or
                         incident.get('description') or
                         '')[:160]
           
            # Prepare data for u_assignment_tracking_1 table (matching ServiceNow schema)
            assignment_data = {
                'assignment_id': assignment_id,
                'incident_short_desc': short_desc,
                'incident_description': incident.get('description') or incident.get('incident_description') or '',
                'category': incident.get('category', ''),
                'subcategory': incident.get('subcategory', ''),
                'priority': incident.get('priority', ''),
                'opened_at': incident.get('opened_at', ''),
                'top1_recommended': top1.get('name', 'N/A'),
                'top1_user_id': top1.get('user_id', 'N/A'),  # Fixed: changed from top1_recommended_user_id
                'top1_score': int(top1.get('recommendation_score', 0)),
                'selected_person': selected_person,
                'selected_user_id': selected_user_id or 'N/A',
                'action': action,
                'status': 'OPEN',
                'llm_explanation': recommendations.get('overall_analysis', ''),
                'time_saved_minutes': int(self._estimate_time_saved(action)),
                'assigned_at': datetime.now().isoformat(),
                'assigned_by': 'AI_Assignment_System',
                'timestamp': datetime.now().isoformat()  # Added timestamp field from schema
            }
           
            # Save to assignments table
            self.sn_client.create_assignment_record(assignment_data)
           
            # Save recommendations to u_ai_recommendations table
            self._save_recommendations_to_sn(assignment_id, recommendations)
           
            # Update workload tracking
            self._update_workload_in_sn(assignment_id, selected_user_id, incident, 'OPEN')
           
            return True
           
        except Exception as e:
            print(f"Error saving to ServiceNow: {e}")
            return False
   
   
    def _update_workload_in_sn(self, assignment_id: str, user_id: str, incident: Dict, status: str):
        """Update workload tracking in ServiceNow"""
        if not self.use_servicenow or not self.sn_client:
            return
       
        try:
            # Get short description - try multiple field names
            short_desc = (incident.get('short_description') or
                         incident.get('incident_short_desc') or
                         incident.get('description') or
                         '')[:160]
           
            workload_data = {
                'assignment_id': self._sanitize_for_json(assignment_id),
                'incident_short_desc': self._sanitize_for_json(short_desc),
                'priority': self._sanitize_for_json(incident.get('priority', '')),
                'status': self._sanitize_for_json(status),
                'assigned_at': self._sanitize_for_json(datetime.now().isoformat()),
                'workload_count': self.get_user_workload(user_id)
            }
           
            self.sn_client.update_workload(user_id, workload_data)
            print(f"✅ Updated workload for user {user_id}")
           
        except Exception as e:
            print(f"❌ Error updating workload in ServiceNow: {e}")
            raise
 