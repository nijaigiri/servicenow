"""
Script to discover actual ServiceNow table structure and data types
This will help us understand what fields actually exist in your tables
"""
import requests
import pandas as pd
import json
from src.utils.config import Config

def discover_table_structure(table_name: str):
    """
    Fetch actual data from ServiceNow table and analyze structure
    """
    instance_url = Config.SERVICENOW_INSTANCE_URL.rstrip('/')
    username = Config.SERVICENOW_USERNAME
    password = Config.SERVICENOW_PASSWORD
    
    auth = (username, password)
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    
    url = f"{instance_url}/api/now/table/{table_name}"
    
    params = {
        'sysparm_limit': 10,  # Get first 10 records to analyze
        'sysparm_display_value': 'true'
    }
    
    try:
        print(f"\n{'='*80}")
        print(f"📊 Analyzing Table: {table_name}")
        print(f"{'='*80}")
        
        response = requests.get(
            url,
            auth=auth,
            headers=headers,
            params=params,
            timeout=30,
            verify=True
        )
        
        if response.status_code != 200:
            print(f"❌ Error: {response.status_code}")
            print(f"Response: {response.text[:300]}")
            return None
        
        data = response.json()
        records = data.get('result', [])
        
        if not records:
            print("⚠️ No data in table")
            return None
        
        # Create DataFrame
        df = pd.DataFrame(records)
        
        print(f"\n📈 Table Statistics:")
        print(f"  Records fetched: {len(df)}")
        print(f"  Total columns: {len(df.columns)}")
        
        print(f"\n🔍 Column Details:")
        print(f"  {'Column Name':<40} {'Data Type':<15} {'Sample Value':<40}")
        print(f"  {'-'*95}")
        
        for col in sorted(df.columns):
            dtype = str(df[col].dtype)
            sample = str(df[col].iloc[0] if len(df) > 0 else 'N/A')[:40]
            print(f"  {col:<40} {dtype:<15} {sample:<40}")
        
        # Show raw JSON for first record
        print(f"\n📋 First Record (Raw JSON):")
        print(json.dumps(records[0], indent=2))
        
        # Check for key fields
        print(f"\n🔑 Key Field Analysis:")
        key_fields = ['user_id', 'u_user_id', 'sys_id', 'name', 'username', 
                     'short_description', 'u_short_description',
                     'category', 'u_category',
                     'priority', 'u_priority']
        
        found_fields = {}
        for field in key_fields:
            if field in df.columns:
                found_fields[field] = df[field].dtype
                print(f"  ✅ Found: {field} ({df[field].dtype})")
        
        if not found_fields:
            print(f"  ⚠️ Warning: Key fields not found. Available fields:")
            for col in df.columns[:20]:
                print(f"     - {col}")
        
        return df
        
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection error - cannot reach {instance_url}")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    return None

def main():
    """Discover all table structures"""
    print("\n" + "🔎 " * 20)
    print(" SERVICENOW TABLE STRUCTURE DISCOVERY")
    print("🔎 " * 20)
    
    # List of tables to analyze
    tables = [
        Config.SERVICENOW_ROSTER_TABLE,
        Config.SERVICENOW_INCIDENTS_TABLE,
        Config.SERVICENOW_ASSIGNMENTS_TABLE,
        Config.SERVICENOW_WORKLOAD_TABLE
    ]
    
    results = {}
    for table in tables:
        print(f"\n📡 Discovering: {table}")
        df = discover_table_structure(table)
        if df is not None:
            results[table] = {
                'columns': list(df.columns),
                'dtypes': df.dtypes.to_dict(),
                'shape': df.shape,
                'data': df.to_dict('records')
            }
    
    # Save results to file for reference
    print(f"\n{'='*80}")
    print("💾 Saving discovery results...")
    
    discovery_file = "servicenow_schema_discovery.json"
    with open(discovery_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"✅ Results saved to: {discovery_file}")
    
    # Print summary
    print(f"\n{'='*80}")
    print("📊 SUMMARY")
    print(f"{'='*80}")
    
    for table, info in results.items():
        print(f"\n{table}:")
        print(f"  Shape: {info['shape']}")
        print(f"  Columns: {', '.join(info['columns'][:10])}")
        if len(info['columns']) > 10:
            print(f"  ... and {len(info['columns']) - 10} more columns")

if __name__ == "__main__":
    main()

