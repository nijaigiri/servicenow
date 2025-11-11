"""ServiceNow API integration for roster and incidents"""
import requests
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime
import os
from ..utils.config import Config

class ServiceNowClient:
    """
    ServiceNow API client for fetching roster and incident data.
    """
    
    def __init__(self, instance_url: str = None, username: str = None, password: str = None):
        """
        Initialize ServiceNow client.
        
        Args:
            instance_url: ServiceNow instance URL (defaults to Config)
            username: ServiceNow username (defaults to Config)
            password: ServiceNow password (defaults to Config)
        """
        self.instance_url = (instance_url or Config.SERVICENOW_INSTANCE_URL).rstrip('/')
        self.username = username or Config.SERVICENOW_USERNAME
        self.password = password or Config.SERVICENOW_PASSWORD
        self.headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
        self.auth = (self.username, self.password)
        
        # Cache for user display names to avoid repeated API calls
        self._user_name_cache = {}
        
        if not all([self.instance_url, self.username, self.password]):
            raise ValueError("ServiceNow credentials not fully configured. Check .env file.")
        
        # Validate instance URL format
        if not self.instance_url.startswith('http://') and not self.instance_url.startswith('https://'):
            raise ValueError(f"ServiceNow instance URL must start with http:// or https://. Got: {self.instance_url}")
        
        # Test basic connectivity (optional, can be disabled if needed)
        try:
            import socket
            from urllib.parse import urlparse
            parsed = urlparse(self.instance_url)
            hostname = parsed.hostname
            # Quick DNS test (non-blocking, just validates URL format)
            print(f"📡 Connecting to ServiceNow instance: {self.instance_url}")
        except Exception as e:
            print(f"⚠️ Warning: Could not parse instance URL: {e}")
    
    def _get_proxies(self):
        """Get proxy settings from environment variables or system defaults"""
        proxies = {}
        # Try to get system proxy from environment
        http_proxy = os.getenv('HTTP_PROXY') or os.getenv('http_proxy')
        https_proxy = os.getenv('HTTPS_PROXY') or os.getenv('https_proxy')
        
        if http_proxy:
            proxies['http'] = http_proxy
        if https_proxy:
            proxies['https'] = https_proxy
        
        # Return None if no proxies (requests will use system defaults)
        return proxies if proxies else None
    
    def get_roster_data(self, table_name: str = None) -> pd.DataFrame:
        """
        Fetch roster data from ServiceNow custom table.
        """
        table_name = table_name or Config.SERVICENOW_ROSTER_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}"

        # Try to filter by active status, but if query fails, will try without filter
        params = {
            'sysparm_query': 'active=true^ORactive=1^ORactiveISNOTEMPTY',
            'sysparm_limit': 1000
        }

        try:
            proxies = self._get_proxies()
            response = requests.get(
                url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                proxies=proxies,
                verify=True,
                timeout=30
            )

            if response.status_code == 401:
                raise requests.exceptions.HTTPError(
                    f"❌ Authentication failed (401 Unauthorized)\nURL: {url}\nUsername: {self.username}"
                )

            if not response.ok:
                print(f"❌ Non-200 HTTP response: {response.status_code}")
                print(f"Response text (first 300 chars): {response.text[:300]}")
                response.raise_for_status()

            try:
                data = response.json()
            except ValueError:
                print("❌ Response is not valid JSON.")
                print(response.text[:500])
                raise ValueError("Invalid JSON from ServiceNow")

            if not data or 'result' not in data:
                print("⚠️ No roster data found in ServiceNow response.")
                return pd.DataFrame()

            records = data['result']
            
            # ✅ NO FALLBACK - Respect the query filter
            if not records:
                print(f"⚠️ No roster records found with current query filter (active=true)")
                print(f"   Query: {params.get('sysparm_query')}")
                # Don't fallback to unfiltered query - respect the filter
            df = pd.DataFrame(records)
            # Ensure columns are strings before stripping
            df.columns = df.columns.astype(str).str.strip()

            rename_map = {
                'u_user_id': 'user_id',
                'u_group': 'group',
                'u_shift_start': 'shift_start',
                'u_shift_end': 'shift_end',
                'u_shift_tz': 'shift_tz',
                'u_on_call': 'on_call',
                'u_skills_csv': 'skills_csv',
                'u_max_concurrent': 'max_concurrent'
            }
            df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns}, inplace=True)

            # ✅ Convert max_concurrent safely to int
            if 'max_concurrent' in df.columns:
                df['max_concurrent'] = pd.to_numeric(df['max_concurrent'], errors='coerce').fillna(0).astype(int)

            # ✅ Ensure user_id exists (with fallback logic)
            if 'user_id' not in df.columns:
                # Try alternative field names
                alt_names = ['u_user_id', 'username', 'name', 'sys_id', 'email']
                found = False
                for alt in alt_names:
                    if alt in df.columns:
                        df['user_id'] = df[alt].astype(str).fillna('Unknown')
                        print(f"⚠️ 'user_id' not found, using '{alt}' as user_id")
                        found = True
                        break
                if not found:
                    # Last resort: create from index
                    df['user_id'] = 'user_' + df.index.astype(str)
                    print(f"⚠️ No user identifier found, creating synthetic user_id from index")
            else:
                df['user_id'] = df['user_id'].astype(str).fillna('Unknown')


            print(f"🧾 DataFrame shape: {df.shape}")
            if not df.empty:
                print("🧠 Sample Record (1st):")
                print(df.head(1).to_dict(orient='records')[0])
            else:
                print("⚠️ Roster DataFrame is empty.")

            required_cols = ['user_id']
            missing = [col for col in required_cols if col not in df.columns]
            if missing:
                print(f"⚠️ Missing columns: {missing}")
                print(f"   Available: {list(df.columns)}")

            print(f"✓ Loaded roster from ServiceNow: {len(df)} records")
            return df

        except requests.exceptions.ConnectionError as e:
            print("❌ Could not connect to ServiceNow instance.")
            print(f"   URL: {self.instance_url}")
            print(f"   Error: {e}")
            raise

        except requests.exceptions.RequestException as e:
            print(f"❌ HTTP request failed: {e}")
            raise

    
    def get_incidents(self, incident_query: str = None, table_name: str = None) -> pd.DataFrame:
        """
        Fetch incident data from ServiceNow custom or standard table.

        Args:
            incident_query (str): Optional query string (e.g., 'state=1') for filtering.
            table_name (str): Name of the ServiceNow table (defaults to Config.SERVICENOW_INCIDENTS_TABLE).

        Returns:
            pd.DataFrame: Incident data as a pandas DataFrame.
        """
        import time
        start = time.time()

        table_name = table_name or Config.SERVICENOW_INCIDENTS_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}"

        # Try multiple query formats - sometimes 'state' field doesn't exist
        query = incident_query or 'state!=6^ORstate!=closed^ORstateISNOTEMPTY'  # Try multiple formats

        params = {
            'sysparm_query': query,
            'sysparm_display_value': 'true',   # Get readable field values instead of sys_ids
            'sysparm_limit': 100,              # Pagination limit per batch
            'sysparm_offset': 0
        }

        try:
            proxies = self._get_proxies()
            all_records = []
            total_fetched = 0
            batch_size = 100

            while True:
                params['sysparm_offset'] = total_fetched
                
                response = requests.get(
                    url,
                    auth=self.auth,
                    headers=self.headers,
                    params=params,
                    proxies=proxies,
                    verify=True,
                    timeout=30
                )
                
                # 🔒 Handle authentication failure
                if response.status_code == 401:
                    error_msg = (
                        f"❌ Authentication failed (401 Unauthorized)\n"
                        f"   URL: {url}\n"
                        f"   Username: {self.username}\n"
                        f"   Possible causes:\n"
                        f"   1. Wrong username/password\n"
                        f"   2. Missing 'web_service_admin' or 'rest_api_explorer' role\n"
                        f"   3. Inactive or locked user account\n"
                    )
                    raise requests.exceptions.HTTPError(error_msg, response=response)

                # ❌ Handle non-successful responses
                if not response.ok:
                    response.raise_for_status()

                # 🧩 Parse JSON safely
                try:
                    data = response.json()
                except ValueError:
                    raise ValueError("Invalid JSON returned from ServiceNow API")

                results = data.get('result', [])
                
                # ✅ NO FALLBACK - Respect the query filter
                if not results:
                    # Don't retry without filter - return what we have
                    break

                all_records.extend(results)
                total_fetched += len(results)

                # Stop pagination if fewer than batch size records returned
                if len(results) < batch_size:
                    break

            # 🧮 Build DataFrame
            if not all_records:
                print("⚠️ No incidents found in ServiceNow.")
                return pd.DataFrame(columns=[
                    'short_description', 'category', 'subcategory', 'priority', 'opened_at'
                ])

            df = pd.DataFrame(all_records)
            # Ensure columns are strings before stripping
            df.columns = df.columns.astype(str).str.strip()

            # 🪄 Rename 'u_' custom fields to clean names
            field_mapping = {
                'u_short_description': 'short_description',
                'u_description': 'description',
                'u_category': 'category',
                'u_subcategory': 'subcategory',
                'u_priority': 'priority',
                'u_opened_at': 'opened_at',
                'u_cmdb_ci': 'cmdb_ci'
            }
            df.rename(columns={k: v for k, v in field_mapping.items() if k in df.columns}, inplace=True)

            # 🆔 Ensure incident number field is preserved (for filtering/matching)
            if 'number' not in df.columns:
                alt_number_fields = ['number', 'u_number', 'incident_number', 'ticket_number']
                for alt in alt_number_fields:
                    if alt in df.columns:
                        df['number'] = df[alt].astype(str)
                        print(f"ℹ️ Preserving incident number from '{alt}' field")
                        break
                if 'number' not in df.columns:
                    df['number'] = df.get('sys_id', 'UNKNOWN').astype(str)
                    print(f"⚠️ No incident number field found, using sys_id")
            
            # 🪄 Handle alternative field names if custom fields don't exist
            if 'short_description' not in df.columns:
                alt_names = ['short_description', 'description', 'summary', 'title', 'text']
                for alt in alt_names:
                    if alt in df.columns:
                        df['short_description'] = df[alt]
                        print(f"⚠️ Using '{alt}' as short_description")
                        break
            
            if 'category' not in df.columns:
                alt_names = ['category', 'type', 'group']
                for alt in alt_names:
                    if alt in df.columns:
                        df['category'] = df[alt]
                        print(f"⚠️ Using '{alt}' as category")
                        break
            
            if 'subcategory' not in df.columns:
                # Subcategory might not exist - that's OK
                if 'category' in df.columns:
                    df['subcategory'] = df['category'].astype(str)
                else:
                    df['subcategory'] = 'General'
                print(f"ℹ️ subcategory not found, using category as subcategory")
            
            if 'priority' not in df.columns:
                # Default to P3 if no priority found
                alt_names = ['priority', 'priority_code', 'severity']
                found = False
                for alt in alt_names:
                    if alt in df.columns:
                        df['priority'] = df[alt]
                        print(f"⚠️ Using '{alt}' as priority")
                        found = True
                        break
                if not found:
                    df['priority'] = 'P3'
                    print(f"ℹ️ No priority field found, defaulting to P3")

            # 🔢 Normalize priority
            if 'priority' in df.columns:
                df['priority'] = df['priority'].apply(self._map_priority_if_needed)

            # 🕒 Convert datetime columns
            if 'opened_at' not in df.columns:
                # Try alternative datetime fields
                alt_names = ['opened_at', 'created_on', 'sys_created_on', 'start_date']
                for alt in alt_names:
                    if alt in df.columns:
                        df['opened_at'] = df[alt]
                        print(f"⚠️ Using '{alt}' as opened_at")
                        break
                if 'opened_at' not in df.columns:
                    df['opened_at'] = pd.Timestamp.now()
                    print(f"ℹ️ No opened_at field found, using current time")
            
            for col in ['opened_at', 'closed_at', 'resolved_at']:
                if col in df.columns:
                    df[col] = pd.to_datetime(df[col], errors='coerce')

            # ⚠️ Warn for missing expected fields
            required_cols = ['short_description', 'category', 'priority']
            missing = [c for c in required_cols if c not in df.columns]
            if missing:
                print(f"⚠️ Missing columns in response: {missing}")
                print(f"   Available columns: {list(df.columns)}")

            # ✅ Final summary
            print(f"✓ Loaded {len(df)} incidents, {len(df.columns)} columns "
                f"in {time.time() - start:.2f}s total.")
            print(f"🔍 Sample fields: {list(df.columns)[:10]}")

            return df

        except requests.exceptions.ConnectionError as e:
            print("❌ Could not connect to ServiceNow instance.")
            print(f"   URL: {self.instance_url}")
            print(f"   Error: {e}")
            raise

        except requests.exceptions.RequestException as e:
            print(f"❌ HTTP request failed: {e}")
            raise

    
    def _map_priority(self, priority: str) -> str:
        """
        Convert ServiceNow priority codes (1–4 or text) to standardized P1–P4 format.
        Defaults to P3 if unknown.
        """
        if priority is None or str(priority).strip() == "":
            return 'P3'  # Default medium priority

        priority_map = {
            '1': 'P1',  # Critical
            '2': 'P2',  # High
            '3': 'P3',  # Medium
            '4': 'P4'   # Low
        }

        # Normalize and map
        p = str(priority).strip().lower()

        # Handle descriptive priorities from some ServiceNow instances
        text_map = {
            'critical': 'P1',
            'high': 'P2',
            'medium': 'P3',
            'low': 'P4'
        }

        if p in priority_map:
            return priority_map[p]
        elif p in text_map:
            return text_map[p]
        else:
            return 'P3'  # Fallback default


    def _map_priority_if_needed(self, priority_value):
        """
        Map priority only if it's numeric or textual, otherwise return as-is.
        Handles None, NaN, and already formatted values gracefully.
        """
        import math

        # Handle NaN or None
        if priority_value is None or (isinstance(priority_value, float) and math.isnan(priority_value)):
            return 'P3'

        # Numeric priorities (1, 2, 3, 4)
        if isinstance(priority_value, (int, float)):
            return self._map_priority(str(int(priority_value)))

        # String priorities
        if isinstance(priority_value, str):
            value = priority_value.strip().upper()
            if value.startswith('P') and len(value) == 2:
                return value  # Already standardized like 'P1'
            else:
                return self._map_priority(value)

        # Unknown type fallback
        return 'P3'

    def _map_field_names(self, data: Dict) -> Dict:
        """
        Map field names to ServiceNow's u_ prefixed custom fields for assignment table.
        This handles the conversion between our internal field names and ServiceNow table column names.
        """
        field_mapping = {
            'incident_id': 'u_incident_id',
            'incident_number': 'u_incident_no',  # ✅ Maps to u_incident_no field
            'assignment_id': 'u_assignment_id',
            'incident_short_desc': 'u_inc_short_description',
            'incident_description': 'u_description',
            'category': 'u_category',
            'subcategory': 'u_subcategory',
            'priority': 'u_priority',
            'opened_at': 'u_openedat',
            'top1_recommended': 'u_top1_recommended',
            'top1_user_id': 'u_top1_user_id',
            'top1_score': 'u_top1_score',
            'selected_person': 'u_selected_person',
            'selected_user_id': 'u_selected_user_id',
            'action': 'u_action',
            'status': 'u_status',
            'llm_explanation': 'u_llm_explanation',
            'time_saved_minutes': 'u_time_saved',
            'assigned_at': 'u_assignedat',
            'assigned_by': 'u_assigned_by',
            'timestamp': 'u_timestamp'
        }
        
        mapped_data = {}
        for key, value in data.items():
            mapped_key = field_mapping.get(key, key)  # Use mapped name if exists, else keep original
            mapped_data[mapped_key] = value
        
        return mapped_data
    
    def _map_workload_fields(self, data: Dict) -> Dict:
        """
        Map field names to ServiceNow's u_ prefixed custom fields for workload table.
        """
        field_mapping = {
            'user_id': 'u_user_id',
            'assignment_id': 'u_assignment_id',
            'incident_short_desc': 'u_incident_short_desc',
            'priority': 'u_priority',
            'status': 'u_status',
            'assigned_at': 'u_assigned_at',
            'closed_at': 'u_closed_at',
            'workload_count': 'u_workload_count'
        }
        
        mapped_data = {}
        for key, value in data.items():
            mapped_key = field_mapping.get(key, key)  # Use mapped name if exists, else keep original
            mapped_data[mapped_key] = value
        
        return mapped_data
    
    def create_assignment_record(self, assignment_data: Dict, table_name: str = None) -> str:
        """
        Create a new assignment record in a ServiceNow custom table.
        
        Args:
            assignment_data: Dictionary with assignment data
            table_name: Name of the custom table (defaults to Config.SERVICENOW_ASSIGNMENTS_TABLE)
            
        Returns:
            sys_id of the created record, or empty string if failed
        """
        table_name = table_name or Config.SERVICENOW_ASSIGNMENTS_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}"

        try:
            import json
            
            # Map field names to ServiceNow's u_ prefixed fields
            assignment_data_mapped = self._map_field_names(assignment_data)
            
            # Log request details BEFORE sending
            print("\n" + "="*80)
            print("📤 OUTGOING REQUEST (CREATE ASSIGNMENT)")
            print("="*80)
            print(f"Method: POST")
            print(f"URL: {url}")
            print(f"Auth: Basic ({self.username}:****)")
            print(f"Headers: {json.dumps(dict(self.headers), indent=2)}")
            print(f"Body (ORIGINAL FIELDS):\n{json.dumps(assignment_data, indent=2)}")
            print(f"\nBody (MAPPED TO SERVICENOW u_ FIELDS):\n{json.dumps(assignment_data_mapped, indent=2)}")
            print("="*80 + "\n")
            
            response = requests.post(
                url,
                auth=self.auth,
                headers=self.headers,
                json=assignment_data_mapped,
                timeout=30,
                verify=True
            )
            
            # Log response details AFTER receiving
            print("\n" + "="*80)
            print("📥 INCOMING RESPONSE (CREATE ASSIGNMENT)")
            print("="*80)
            print(f"Status Code: {response.status_code}")
            print(f"Headers: {json.dumps(dict(response.headers), indent=2)}")
            print(f"Body:\n{response.text[:500]}")
            print("="*80 + "\n")

            # Raise exceptions for non-200 responses
            response.raise_for_status()

            try:
                result = response.json()
            except ValueError:
                print(f"❌ Invalid JSON response: {response.text[:300]}")
                raise ValueError("ServiceNow returned invalid JSON while creating assignment record.")

            sys_id = result.get("result", {}).get("sys_id")
            if sys_id:
                print(f"✅ Created assignment record successfully: {sys_id}")
                return sys_id
            else:
                print(f"⚠️ Assignment record created but sys_id missing in response: {result}")
                return ""

        except requests.exceptions.Timeout:
            print(f"❌ Request timed out while creating assignment record in {table_name}.")
            raise

        except requests.exceptions.RequestException as e:
            print(f"❌ Error creating assignment record: {e}")
            if e.response is not None:
                print(f"🔍 Response: {e.response.text[:300]}")
            raise

    
    def update_workload(self, user_id: str, workload_data: Dict, table_name: str = None) -> bool:
        """
        Create a NEW workload tracking record in ServiceNow for each assignment.
        Changed to create separate records for each workload entry (not update existing).

        Args:
            user_id: User ID
            workload_data: Workload information
            table_name: Name of workload tracking table (defaults to Config.SERVICENOW_WORKLOAD_TABLE)
            
        Returns:
            True if successful, False otherwise
        """
        table_name = table_name or Config.SERVICENOW_WORKLOAD_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}"

        # Ensure user_id field exists
        workload_data.setdefault("user_id", user_id)

        try:
            import json
            
            # ✅ CHANGE: Always create NEW record, don't look for existing
            print(f"➕ Creating NEW workload record for user {user_id} (each assignment gets its own record)")
            
            # Map field names for workload
            workload_data_mapped = self._map_workload_fields(workload_data)
            
            # Log POST request details
            print("\n" + "="*80)
            print("📤 OUTGOING REQUEST (CREATE NEW WORKLOAD RECORD - POST)")
            print("="*80)
            print(f"Method: POST")
            print(f"URL: {url}")
            print(f"Auth: Basic ({self.username}:****)")
            print(f"Headers: {json.dumps(dict(self.headers), indent=2)}")
            print(f"Body (ORIGINAL FIELDS):\n{json.dumps(workload_data, indent=2)}")
            print(f"\nBody (MAPPED TO SERVICENOW u_ FIELDS):\n{json.dumps(workload_data_mapped, indent=2)}")
            print("="*80 + "\n")
            
            response = requests.post(
                url,
                auth=self.auth,
                headers=self.headers,
                json=workload_data_mapped,
                timeout=30,
                verify=True
            )
            
            # Log response
            print("\n" + "="*80)
            print("📥 INCOMING RESPONSE (CREATE WORKLOAD)")
            print("="*80)
            print(f"Status Code: {response.status_code}")
            print(f"Headers: {json.dumps(dict(response.headers), indent=2)}")
            print(f"Body:\n{response.text[:500]}")
            print("="*80 + "\n")

            response.raise_for_status()

            try:
                result = response.json()
                # Log actual values in response
                if 'result' in result:
                    sys_id = result.get('result', {}).get('sys_id', 'unknown')
                    print(f"✅ NEW workload record created with sys_id: {sys_id}")
                    print(f"📋 Response fields: {json.dumps(result.get('result', {}), indent=2)}")
            except ValueError:
                print("⚠️ Create succeeded but returned invalid JSON.")
            
            print(f"✅ NEW workload record created successfully for user {user_id}")
            return True

        except requests.exceptions.Timeout:
            print(f"❌ Timeout while creating workload record for user {user_id}.")
            return False

        except requests.exceptions.RequestException as e:
            print(f"❌ HTTP error creating workload record for {user_id}: {e}")
            if e.response is not None:
                print(f"🔍 Response text (first 300 chars): {e.response.text[:300]}")
            return False

    def _find_workload_record(self, user_id: str, table_name: str) -> Optional[Dict]:
        """
        Find existing workload record for a user in ServiceNow.

        Args:
            user_id: The user ID to search for
            table_name: Workload table name

        Returns:
            Dictionary with record details if found, else None
        """
        url = f"{self.instance_url}/api/now/table/{table_name}"
        params = {
            'sysparm_query': f'user_id={user_id}',
            'sysparm_limit': 1
        }
        
        # Build full query URL for logging
        query_url = f"{url}?sysparm_query=user_id%3D{user_id}&sysparm_limit=1"

        try:
            print("\n" + "="*80)
            print("📤 OUTGOING REQUEST (FIND WORKLOAD - GET)")
            print("="*80)
            print(f"Method: GET")
            print(f"URL: {query_url}")
            print(f"Auth: Basic ({self.username}:****)")
            print(f"Query Params: {params}")
            print("="*80 + "\n")
            
            response = requests.get(
                url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                timeout=30,
                verify=True
            )
            
            print("\n" + "="*80)
            print("📥 INCOMING RESPONSE (FIND WORKLOAD)")
            print("="*80)
            print(f"Status Code: {response.status_code}")
            print(f"Body:\n{response.text[:500]}")
            print("="*80 + "\n")
            
            response.raise_for_status()

            try:
                data = response.json()
            except ValueError:
                print("❌ Invalid JSON response while searching for workload record.")
                print(response.text[:300])
                return None

            results = data.get("result", [])
            if results:
                print(f"🔍 Found existing workload record for user {user_id}")
                print(f"   Record sys_id: {results[0].get('sys_id')}")
                print(f"   Record data: {results[0]}")
                return results[0]

            print(f"ℹ️ No workload record found for user {user_id}")
            return None

        except requests.exceptions.RequestException as e:
            print(f"❌ Error finding workload record for {user_id}: {e}")
            if e.response is not None:
                print(f"🔍 Response text: {e.response.text[:300]}")
            return None

    
    def get_assignments(self, query: str = None, table_name: str = None) -> pd.DataFrame:
        """
        Fetch assignment records from ServiceNow.

        Args:
            query: Optional query string
            table_name: Table name (defaults to Config.SERVICENOW_ASSIGNMENTS_TABLE)

        Returns:
            DataFrame containing assignment data
        """
        table_name = table_name or Config.SERVICENOW_ASSIGNMENTS_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}"

        params = {
            'sysparm_query': query or '',
            'sysparm_limit': 1000,
            'sysparm_display_value': 'all'  # Get both value and display_value for reference fields
        }

        try:
            response = requests.get(
                url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                timeout=30,
                verify=True
            )
            response.raise_for_status()

            try:
                data = response.json()
            except ValueError:
                print("❌ Invalid JSON response when fetching assignments.")
                print(response.text[:300])
                return pd.DataFrame()

            if not data or 'result' not in data:
                print("⚠️ No assignment data found.")
                return pd.DataFrame()

            records = data['result']
            if not records:
                return pd.DataFrame()

            # ✅ Extract actual values from reference fields (convert dict to string)
            for record in records:
                # If u_selected_user_id is a dict, try to get display_value first (user ID like 'u003'), then value (sys_id)
                if isinstance(record.get('u_selected_user_id'), dict):
                    user_ref = record['u_selected_user_id']
                    # Try display_value first (should be the user ID like 'u003')
                    display_value = user_ref.get('display_value', '')
                    value = user_ref.get('value', '')
                    
                    print(f"🔍 DEBUG - u_selected_user_id reference field:")
                    print(f"  display_value: {display_value}")
                    print(f"  value: {value}")
                    
                    # Prefer display_value if it exists and looks like a user ID, otherwise use value
                    if display_value and display_value != value:
                        record['u_selected_user_id'] = display_value
                        print(f"  → Using display_value: {display_value}")
                    else:
                        record['u_selected_user_id'] = value
                        print(f"  → Using value: {value}")
                
                # If u_incident_no is a dict, extract the display_value (incident number like 'INC00117')
                if isinstance(record.get('u_incident_no'), dict):
                    incident_ref = record['u_incident_no']
                    display_value = incident_ref.get('display_value', '')
                    value = incident_ref.get('value', '')
                    
                    print(f"🔍 DEBUG - u_incident_no reference field:")
                    print(f"  display_value: {display_value}")
                    print(f"  value: {value}")
                    
                    # Use display_value for incident number
                    if display_value:
                        record['u_incident_no'] = display_value
                        print(f"  → Using display_value: {display_value}")
                    else:
                        record['u_incident_no'] = value
                        print(f"  → Using value: {value}")
                
                # If u_status is a dict, extract the display_value
                if isinstance(record.get('u_status'), dict):
                    status_ref = record['u_status']
                    display_value = status_ref.get('display_value', '')
                    value = status_ref.get('value', '')
                    
                    print(f"🔍 DEBUG - u_status reference field:")
                    print(f"  display_value: {display_value}")
                    print(f"  value: {value}")
                    
                    # Use display_value for status
                    if display_value:
                        record['u_status'] = display_value
                        print(f"  → Using display_value: {display_value}")
                    else:
                        record['u_status'] = value
                        print(f"  → Using value: {value}")
                
                # If incident_id is a dict with 'value' key, extract the value
                if isinstance(record.get('u_incident_id'), dict):
                    record['u_incident_id'] = record['u_incident_id'].get('value', record['u_incident_id'])

            # Print request/response details
            print("\n" + "="*80)
            print("📤 REQUEST TO SERVICENOW (FETCH ASSIGNMENTS FOR TASK MANAGEMENT)")
            print("="*80)
            print(f"Method: GET")
            print(f"URL: {url}")
            print(f"Query Parameters:")
            print(f"  - sysparm_query: {params.get('sysparm_query', 'EMPTY')}")
            print(f"  - sysparm_limit: {params.get('sysparm_limit')}")
            print("="*80)
            
            print("\n" + "="*80)
            print("📥 RESPONSE FROM SERVICENOW")
            print("="*80)
            print(f"Status Code: {response.status_code}")
            print(f"Records Returned: {len(records)}")
            
            if len(records) > 0:
                # Show all available fields in first record
                print(f"\nAvailable fields in records:")
                first_record = records[0]
                print(f"  Fields: {list(first_record.keys())}")
                
                print(f"\nAll Records (after extracting reference field values):")
                for idx, record in enumerate(records):
                    # Try multiple field names for incident_id
                    incident_id = record.get('u_incident_id') or record.get('incident_id') or record.get('u_incident_no') or 'N/A'
                    print(f"  [{idx}] u_incident_no={record.get('u_incident_no', 'N/A')}, incident_id={incident_id}, u_selected_user_id={record.get('u_selected_user_id', 'N/A')}, u_status={record.get('u_status', 'N/A')}")
            print("="*80 + "\n")

            df = pd.DataFrame(records)
            # Ensure columns are strings before stripping
            df.columns = df.columns.astype(str).str.strip()
            return df

        except requests.exceptions.Timeout:
            print("❌ Timeout while fetching assignments from ServiceNow.")
            return pd.DataFrame()

        except requests.exceptions.RequestException as e:
            print(f"❌ HTTP error fetching assignments: {e}")
            if e.response is not None:
                print(f"🔍 Response text: {e.response.text[:300]}")
            return pd.DataFrame()

    
    def get_user_display_name(self, user_id: str) -> str:
        """
        Get user display name from ServiceNow sys_user table or roster table.
        
        Args:
            user_id: User ID (sys_id or user_id)
            
        Returns:
            User display name or fallback to user_id if not found
        """
        if not user_id or str(user_id).strip() == '':
            return 'Unknown User'
        
        user_id = str(user_id).strip()
        
        # Check cache first
        if user_id in self._user_name_cache:
            return self._user_name_cache[user_id]
        
        # First try to get from roster table (which might have name fields)
        try:
            roster_table = Config.SERVICENOW_ROSTER_TABLE
            url = f"{self.instance_url}/api/now/table/{roster_table}"
            
            # Try multiple query formats to find the user
            queries = [
                f"u_user_id={user_id}",
                f"user_id={user_id}", 
                f"sys_id={user_id}",
                f"username={user_id}"
            ]
            
            for query in queries:
                params = {
                    'sysparm_query': query,
                    'sysparm_limit': 1
                }
                
                response = requests.get(
                    url,
                    auth=self.auth,
                    headers=self.headers,
                    params=params,
                    timeout=10,
                    verify=True
                )
                
                if response.ok:
                    data = response.json()
                    records = data.get('result', [])
                    if records:
                        record = records[0]
                        # Try to find name fields in order of preference
                        name_fields = ['name', 'u_name', 'display_name', 'u_display_name', 
                                     'first_name', 'u_first_name', 'username', 'u_username',
                                     'user_name', 'u_user_name', 'email', 'u_email']
                        
                        for field in name_fields:
                            if field in record and record[field]:
                                display_name = str(record[field]).strip()
                                if display_name and display_name != user_id:
                                    print(f"🔍 Found user display name: {user_id} → {display_name}")
                                    # Cache the result
                                    self._user_name_cache[user_id] = display_name
                                    return display_name
                        break
        
        except Exception as e:
            print(f"⚠️ Could not fetch user name from roster table: {e}")
        
        # Fallback: Try standard ServiceNow sys_user table
        try:
            url = f"{self.instance_url}/api/now/table/sys_user"
            params = {
                'sysparm_query': f"sys_id={user_id}^ORuser_name={user_id}^ORemail={user_id}",
                'sysparm_fields': 'name,user_name,first_name,last_name,email',
                'sysparm_limit': 1
            }
            
            response = requests.get(
                url,
                auth=self.auth,
                headers=self.headers,
                params=params,
                timeout=10,
                verify=True
            )
            
            if response.ok:
                data = response.json()
                records = data.get('result', [])
                if records:
                    record = records[0]
                    # Build display name from available fields
                    display_name = None
                    if record.get('name'):
                        display_name = str(record['name']).strip()
                    elif record.get('first_name') or record.get('last_name'):
                        first = str(record.get('first_name', '')).strip()
                        last = str(record.get('last_name', '')).strip()
                        full_name = f"{first} {last}".strip()
                        if full_name:
                            display_name = full_name
                    elif record.get('user_name'):
                        display_name = str(record['user_name']).strip()
                    elif record.get('email'):
                        display_name = str(record['email']).strip()
                    
                    if display_name:
                        # Cache the result
                        self._user_name_cache[user_id] = display_name
                        return display_name
        
        except Exception as e:
            print(f"⚠️ Could not fetch user name from sys_user table: {e}")
        
        # Final fallback: return the user_id itself but make it more readable
        fallback_name = None
        if len(user_id) > 20:  # Looks like a sys_id
            fallback_name = f"User-{user_id[:8]}..."
        else:
            fallback_name = user_id
        
        # Cache the fallback result too
        self._user_name_cache[user_id] = fallback_name
        return fallback_name

    def update_assignment_status(self, sys_id: str, status: str, table_name: str = None) -> bool:
        """
        Update the status of an assignment record in ServiceNow.

        Args:
            sys_id: ServiceNow sys_id of the assignment record
            status: New status (e.g., 'CLOSED', 'IN_PROGRESS', etc.)
            table_name: Table name (defaults to Config.SERVICENOW_ASSIGNMENTS_TABLE)

        Returns:
            True if successful, False otherwise
        """
        table_name = table_name or Config.SERVICENOW_ASSIGNMENTS_TABLE
        url = f"{self.instance_url}/api/now/table/{table_name}/{sys_id}"

        timestamp_field = 'closed_at' if status.upper() == 'CLOSED' else 'updated_at'
        update_data = {
            'status': status.upper(),
            timestamp_field: datetime.now().isoformat()
        }

        try:
            response = requests.put(
                url,
                auth=self.auth,
                headers=self.headers,
                json=update_data,
                timeout=30,
                verify=True
            )
            response.raise_for_status()

            try:
                _ = response.json()  # Validate JSON structure
            except ValueError:
                print("⚠️ Response returned invalid JSON (but update succeeded).")

            print(f"✅ Assignment {sys_id} updated to status '{status.upper()}'")
            return True

        except requests.exceptions.Timeout:
            print(f"❌ Timeout while updating assignment {sys_id}")
            return False

        except requests.exceptions.RequestException as e:
            print(f"❌ Error updating assignment {sys_id} to {status}: {e}")
            if e.response is not None:
                print(f"🔍 Response text: {e.response.text[:300]}")
            return False


