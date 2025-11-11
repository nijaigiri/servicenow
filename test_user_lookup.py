#!/usr/bin/env python3
"""
Test script to verify user display name lookup functionality
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.data.servicenow_client import ServiceNowClient
from src.utils.config import Config

def test_user_lookup():
    """Test the user display name lookup functionality"""
    
    print("🧪 Testing User Display Name Lookup")
    print("=" * 50)
    
    try:
        # Initialize ServiceNow client
        sn_client = ServiceNowClient()
        print(f"✅ ServiceNow client initialized successfully")
        print(f"   Instance: {sn_client.instance_url}")
        print(f"   Username: {sn_client.username}")
        
        # Test cases with different user ID formats
        test_user_ids = [
            "4ceb5eed83cdf6104dc295d0deaad3cf",  # The problematic sys_id from the issue
            "admin",                              # Simple username
            "john.doe",                          # Email-style username
            "",                                  # Empty string
            None,                               # None value
            "user123",                          # Short user ID
        ]
        
        print(f"\n📋 Testing assignment field extraction:")
        print("-" * 50)
        
        # Test getting assignments to see the actual field values
        try:
            assignments_df = sn_client.get_assignments()
            if assignments_df is not None and not assignments_df.empty:
                print(f"Found {len(assignments_df)} assignment records")
                print(f"Available columns: {list(assignments_df.columns)}")
                
                for idx, row in assignments_df.iterrows():
                    user_id = row.get('u_selected_user_id', 'N/A')
                    incident_no = row.get('u_incident_no', 'N/A')
                    status = row.get('u_status', 'N/A')
                    print(f"  Assignment {idx}:")
                    print(f"    u_incident_no: '{incident_no}' (type: {type(incident_no)})")
                    print(f"    u_selected_user_id: '{user_id}' (type: {type(user_id)})")
                    print(f"    u_status: '{status}' (type: {type(status)})")
                    print()
                    if idx >= 2:  # Only show first 3 records
                        break
                        
                # Test assignment mapping logic (same as task manager)
                print(f"\n📋 Testing assignment mapping logic:")
                print("-" * 50)
                assignments_map = {}
                for idx, row in assignments_df.iterrows():
                    incident_no = (row.get('u_incident_no') or 
                                  row.get('u_incident_id') or 
                                  row.get('incident_id') or
                                  row.get('sys_id'))
                    if incident_no and str(incident_no).strip() and str(incident_no) != 'N/A':
                        user_id = row.get('u_selected_user_id', 'Unknown')
                        print(f"  Mapping: '{incident_no}' → user_id='{user_id}'")
                        assignments_map[str(incident_no)] = {
                            'assigned_to': user_id,
                            'status': row.get('u_status', 'Unknown')
                        }
                
                print(f"\nFinal assignment map keys: {list(assignments_map.keys())}")
                
            else:
                print("No assignment records found")
        except Exception as e:
            print(f"Error getting assignments: {e}")
            import traceback
            traceback.print_exc()
        
        print(f"\n🔍 Testing user lookup for different ID formats:")
        print("-" * 50)
        
        for user_id in test_user_ids:
            try:
                display_name = sn_client.get_user_display_name(user_id)
                print(f"Input: '{user_id}' → Display: '{display_name}'")
            except Exception as e:
                print(f"Input: '{user_id}' → ERROR: {e}")
        
        # Test cache functionality
        print(f"\n💾 Testing cache functionality:")
        print("-" * 50)
        
        # First call (should hit API)
        test_id = "4ceb5eed83cdf6104dc295d0deaad3cf"
        print(f"First call for {test_id}...")
        result1 = sn_client.get_user_display_name(test_id)
        
        # Second call (should use cache)
        print(f"Second call for {test_id} (should use cache)...")
        result2 = sn_client.get_user_display_name(test_id)
        
        print(f"Results match: {result1 == result2}")
        print(f"Cache size: {len(sn_client._user_name_cache)}")
        
        print(f"\n✅ User lookup test completed successfully!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_user_lookup()
