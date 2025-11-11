"""Task Management UI page"""
import streamlit as st
import pandas as pd
from datetime import datetime
import pytz

def render(storage, roster_df, sn_client=None):
    st.title("📋 Task Management")
    st.markdown("---")
    
    # Add refresh button to fetch data from ServiceNow
    if st.button("🔄 Refresh Data", use_container_width=True, key="refresh_incidents"):
        
        st.info("🔄 Syncing with ServiceNow u_assignment_tracking table...")
        
        if sn_client:
            try:
                with st.spinner("Loading incidents from ServiceNow..."):
                    # ✅ ALWAYS fetch fresh data from ServiceNow (no caching)
                    incidents_df = sn_client.get_incidents(
                        incident_query='state!=6^ORstate!=closed^ORstateISNOTEMPTY'
                    )
                    
                    # Get all assignments to show assignment status
                    try:
                        assignments_df = sn_client.get_assignments()
                        assignments_map = {}  # Maps incident_no to assignment info
                        
                        if assignments_df is not None and not assignments_df.empty:
                            for idx, row in assignments_df.iterrows():
                                # Try multiple field names for incident_id
                                incident_no = (row.get('u_incident_no') or 
                                              row.get('u_incident_id') or 
                                              row.get('incident_id') or
                                              row.get('sys_id'))
                                if incident_no and str(incident_no).strip() and str(incident_no) != 'N/A':
                                    user_id = row.get('u_selected_user_id', 'Unknown')
                                    print(f"🔍 DEBUG - Assignment mapping: incident={incident_no}, u_selected_user_id={user_id}")
                                    assignments_map[str(incident_no)] = {
                                        'assigned_to': user_id,
                                        'status': row.get('u_status', 'Unknown')
                                    }
                        
                    except Exception as e:
                        assignments_map = {}
                    
                    # ✅ SHOW ONLY ASSIGNED INCIDENTS (those in u_assignment_tracking table)
                    # Filter incidents to show only those that have assignments
                    assigned_incident_numbers = set(assignments_map.keys())
                    
                    if len(assigned_incident_numbers) > 0:
                        mask = incidents_df.apply(
                            lambda row: str(row.get('number', row.get('sys_id', ''))) in assigned_incident_numbers,
                            axis=1
                        )
                        open_unassigned = incidents_df[mask].copy()
                    else:
                        open_unassigned = pd.DataFrame()
                    
                    print(f"\n🔍 DEBUG - TASK MANAGEMENT DISPLAY:")
                    print(f"  Total open incidents from ServiceNow: {len(incidents_df)}")
                    print(f"  Incidents with assignments: {len(assignments_map)}")
                    print(f"  Assigned incident numbers: {assigned_incident_numbers}")
                    print(f"  After filtering (showing only assigned): {len(open_unassigned)}")
                    print(f"  Assignment map: {assignments_map}")
                    
                    # Debug incident number matching
                    if len(incidents_df) > 0:
                        print(f"\n🔍 DEBUG - Incident number matching:")
                        for idx, incident in incidents_df.head(3).iterrows():
                            incident_no = str(incident.get('number', incident.get('sys_id', '')))
                            print(f"  Incident {idx}: number='{incident_no}', in assignments? {incident_no in assigned_incident_numbers}")
                            if 'number' in incident:
                                print(f"    incident['number'] = '{incident['number']}'")
                            if 'sys_id' in incident:
                                print(f"    incident['sys_id'] = '{incident['sys_id']}'")
                            print()
                    
                    # Display results
                    st.header("📋 Assigned Incidents in ServiceNow")
                    st.metric("Total Assigned Incidents", len(open_unassigned))
                    
                    if len(open_unassigned) == 0:
                        st.info("ℹ️ No assigned incidents at the moment.")
                    else:
                        # Display incidents with full details
                        for idx, incident in open_unassigned.iterrows():
                            with st.container():
                                col1, col2, col3 = st.columns([2, 1, 1])
                                
                                # Get incident number for assignment lookup
                                incident_no = incident.get('number') or incident.get('u_number') or incident.get('sys_id', '')
                                assignment_info = assignments_map.get(str(incident_no), {})
                                assigned_to_id = assignment_info.get('assigned_to', '')
                                assignment_status = assignment_info.get('status', '')
                                
                                with col1:
                                    description = incident.get('short_description') or incident.get('description') or 'N/A'
                                    st.markdown(f"**{description[:80]}**")
                                    st.markdown(f"🔗 Incident ID: {incident_no}")
                                    st.markdown(f"📂 Category: {incident.get('category', 'N/A')} | Sub: {incident.get('subcategory', 'N/A')}")
                                    
                                    # Show assignment status with u_selected_user_id value
                                    if assigned_to_id:
                                        print(f"🔍 DEBUG - Displaying u_selected_user_id: {assigned_to_id}")
                                        st.markdown(f"👤 **Assigned to:** {assigned_to_id}")
                                        st.markdown(f"📊 **Status:** {assignment_status}")
                                
                                with col2:
                                    priority = incident.get('priority', 'N/A')
                                    if priority == 'P1':
                                        st.markdown("🔴 **P1-Critical**")
                                    elif priority == 'P2':
                                        st.markdown("🟠 **P2-High**")
                                    elif priority == 'P3':
                                        st.markdown("🟡 **P3-Medium**")
                                    else:
                                        st.markdown(f"⚪ **{priority}**")
                                
                                with col3:
                                    created = incident.get('sys_created_on') or incident.get('opened_at') or 'N/A'
                                    st.markdown(f"⏱️ {str(created)[:10]}")
                                
                                st.markdown("---")
            
            except Exception as e:
                st.error(f"❌ Error fetching incidents: {e}")
                print(f"Error: {e}")
        else:
            st.warning("ServiceNow client not available")
    else:
        # Show instructions before clicking refresh
        st.info("👆 Click '🔄 Refresh Data' button above to load open incidents from ServiceNow")
