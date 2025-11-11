"""
Diagnostic script to find why queries return no data
"""
import requests
import pandas as pd
import json
from src.utils.config import Config

def test_raw_query(table_name: str, with_query=True):
    """Test fetching data with and without query filters"""
    
    instance_url = Config.SERVICENOW_INSTANCE_URL.rstrip('/')
    username = Config.SERVICENOW_USERNAME
    password = Config.SERVICENOW_PASSWORD
    
    auth = (username, password)
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    
    url = f"{instance_url}/api/now/table/{table_name}"
    
    print(f"\n{'='*80}")
    print(f"🔍 Testing Table: {table_name}")
    print(f"{'='*80}")
    
    # Test 1: WITHOUT query filter (get all records)
    print(f"\n📊 TEST 1: No Query Filter (Get ALL records)")
    print(f"{'─'*80}")
    
    params_no_filter = {
        'sysparm_limit': 5,
        'sysparm_display_value': 'true'
    }
    
    try:
        response = requests.get(
            url,
            auth=auth,
            headers=headers,
            params=params_no_filter,
            timeout=30,
            verify=True
        )
        
        print(f"Status: {response.status_code}")
        data = response.json()
        records = data.get('result', [])
        
        print(f"Records returned: {len(records)}")
        
        if records:
            print(f"✅ SUCCESS - Data found without filters!")
            print(f"\nFirst record fields:")
            first = records[0]
            for key in sorted(first.keys())[:15]:
                print(f"  - {key}: {str(first[key])[:60]}")
            print(f"  ... and {len(first) - 15} more fields")
        else:
            print(f"⚠️ No records returned even without filters!")
            
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # Test 2: WITH original query filter
    if with_query:
        print(f"\n📊 TEST 2: With Original Query Filter")
        print(f"{'─'*80}")
        
        if table_name == Config.SERVICENOW_ROSTER_TABLE:
            query_filter = 'active=true'
        else:
            query_filter = 'state!=6'
        
        print(f"Query: {query_filter}")
        
        params_with_filter = {
            'sysparm_query': query_filter,
            'sysparm_limit': 5,
            'sysparm_display_value': 'true'
        }
        
        try:
            response = requests.get(
                url,
                auth=auth,
                headers=headers,
                params=params_with_filter,
                timeout=30,
                verify=True
            )
            
            print(f"Status: {response.status_code}")
            data = response.json()
            records = data.get('result', [])
            
            print(f"Records returned: {len(records)}")
            
            if records:
                print(f"✅ Query filter works!")
            else:
                print(f"❌ Query filter returns no results")
                print(f"   → Likely cause: Field 'active' or 'state' doesn't exist in table")
                
        except Exception as e:
            print(f"❌ Error: {e}")
    
    # Test 3: Try alternative queries
    if table_name == Config.SERVICENOW_ROSTER_TABLE:
        alt_queries = [
            'active=1',
            'activeISNOTEMPTY',
            '',  # Empty query
        ]
        query_name = 'active field'
    else:
        alt_queries = [
            'state!=closed',
            'stateISNOTEMPTY',
            'state!=7',
            '',  # Empty query
        ]
        query_name = 'state field'
    
    print(f"\n📊 TEST 3: Alternative Query Filters")
    print(f"{'─'*80}")
    
    for alt_query in alt_queries:
        print(f"\nTrying: '{alt_query}' ({query_name})")
        
        params_alt = {
            'sysparm_query': alt_query,
            'sysparm_limit': 5,
            'sysparm_display_value': 'true'
        }
        
        try:
            response = requests.get(
                url,
                auth=auth,
                headers=headers,
                params=params_alt,
                timeout=30,
                verify=True
            )
            
            data = response.json()
            records = data.get('result', [])
            
            if records:
                print(f"  ✅ {len(records)} records found!")
            else:
                print(f"  ❌ No records")
                
        except Exception as e:
            print(f"  ❌ Error: {e}")

def main():
    print("\n" + "🔍 " * 20)
    print(" DIAGNOSTIC: Why Are Queries Returning No Data?")
    print("🔍 " * 20)
    
    # Test all configured tables
    tables = [
        (Config.SERVICENOW_ROSTER_TABLE, "Roster"),
        (Config.SERVICENOW_INCIDENTS_TABLE, "Incidents"),
    ]
    
    for table_name, label in tables:
        print(f"\n\n{'#'*80}")
        print(f"# {label.upper()} TABLE")
        print(f"{'#'*80}")
        test_raw_query(table_name)
    
    # Summary
    print(f"\n\n{'='*80}")
    print("📋 SUMMARY & RECOMMENDATIONS")
    print(f"{'='*80}")
    print("""
If TEST 1 (no filter) returns data but TEST 2 (with filter) doesn't:
  → The query syntax is wrong for your table
  → Solution: Update the query parameters in the code

If TEST 1 (no filter) returns no data:
  → Either:
    a) Data doesn't exist in the table
    b) Table name is wrong
    c) User doesn't have read permissions
  → Check: .env file table names match ServiceNow exactly

If TEST 3 finds working queries:
  → Use that query format in the code

Next Steps:
  1. Look at the output above
  2. Note which query works (if any)
  3. Share the working query with me
  4. I'll update the code to use it
    """)

if __name__ == "__main__":
    main()

