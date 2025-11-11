"""
Complete Schema Discovery - Analyzes actual ServiceNow tables and updates code accordingly
"""
import requests
import json
import os
from pathlib import Path
import pandas as pd

def load_env():
    """Load environment variables from .env or use defaults"""
    from dotenv import load_dotenv
    load_dotenv()
    
    config = {
        'instance_url': os.getenv('SERVICENOW_INSTANCE_URL', 'https://dev213430.service-now.com'),
        'username': os.getenv('SERVICENOW_USERNAME', 'swathilakshmi.9344@gmail.com'),
        'password': os.getenv('SERVICENOW_PASSWORD', 'Swathi@12345'),
        'roster_table': os.getenv('SERVICENOW_ROSTER_TABLE', 'rosters'),
        'incidents_table': os.getenv('SERVICENOW_INCIDENTS_TABLE', 'incidents_1s'),
    }
    
    return config

def discover_table_full_schema(table_name, config, limit=1):
    """Discover complete table schema with all details"""
    
    url = f"{config['instance_url'].rstrip('/')}/api/now/table/{table_name}"
    auth = (config['username'], config['password'])
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
    
    params = {
        'sysparm_limit': limit,
        'sysparm_display_value': 'true'
    }
    
    try:
        print(f"\n{'='*100}")
        print(f"📊 DISCOVERING TABLE: {table_name}")
        print(f"{'='*100}")
        
        response = requests.get(url, auth=auth, headers=headers, params=params, timeout=30, verify=True)
        
        if response.status_code != 200:
            print(f"❌ Error: {response.status_code}")
            print(f"Response: {response.text[:500]}")
            
            # Try without any query
            print(f"\n🔄 Retrying without filters...")
            response = requests.get(url, auth=auth, headers=headers, timeout=30, verify=True)
            
            if response.status_code != 200:
                print(f"❌ Still failed: {response.status_code}")
                return None
        
        data = response.json()
        records = data.get('result', [])
        
        if not records:
            print(f"⚠️ No records returned. Table might be empty or query failed.")
            print(f"   Trying again with different parameters...")
            
            # Try with no limit
            response2 = requests.get(url, auth=auth, headers=headers, timeout=30, verify=True)
            data2 = response2.json()
            records = data2.get('result', [])
            
            if not records:
                print(f"❌ Still no records found.")
                return None
        
        print(f"\n✅ Found {len(records)} record(s)")
        
        # Analyze structure
        first_record = records[0]
        
        print(f"\n📋 TABLE STRUCTURE:")
        print(f"{'─'*100}")
        print(f"Total fields: {len(first_record)}")
        
        # Display fields organized by type
        print(f"\n🔑 KEY FIELDS (Most Important):")
        key_fields = ['sys_id', 'name', 'user_id', 'u_user_id', 'username', 'email',
                     'short_description', 'u_short_description', 'description',
                     'category', 'u_category', 'priority', 'u_priority', 'state']
        
        for field in key_fields:
            if field in first_record:
                value = str(first_record[field])[:60]
                print(f"  ✓ {field:<30} = {value}")
        
        # Show other important fields
        print(f"\n📦 OTHER FIELDS:")
        other_fields = [k for k in sorted(first_record.keys()) if k not in key_fields]
        for field in other_fields[:20]:
            value = str(first_record[field])[:40]
            print(f"  - {field:<30} = {value}")
        
        if len(other_fields) > 20:
            print(f"  ... and {len(other_fields) - 20} more fields")
        
        # Full JSON
        print(f"\n📄 FULL FIRST RECORD (JSON):")
        print(f"{'─'*100}")
        print(json.dumps(first_record, indent=2, default=str))
        
        return {
            'table_name': table_name,
            'record_count': len(records),
            'fields': list(first_record.keys()),
            'first_record': first_record,
            'sample_data': records
        }
        
    except requests.exceptions.ConnectionError:
        print(f"❌ Connection error - cannot reach {config['instance_url']}")
        return None
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

def generate_field_mapping(schema_info):
    """Generate optimal field mapping based on discovered schema"""
    
    if not schema_info:
        return None
    
    fields = schema_info['fields']
    first_record = schema_info['first_record']
    
    mapping = {
        'found_fields': [],
        'missing_fields': [],
        'recommendations': {}
    }
    
    # For roster/people tables
    if 'roster' in schema_info['table_name'].lower() or 'people' in schema_info['table_name'].lower():
        
        # User ID candidates
        user_id_candidates = ['u_user_id', 'user_id', 'username', 'name', 'email', 'sys_id']
        for candidate in user_id_candidates:
            if candidate in fields:
                mapping['found_fields'].append(('user_id', candidate))
                mapping['recommendations']['user_id_field'] = candidate
                break
        
        if 'user_id' not in mapping['recommendations']:
            mapping['missing_fields'].append('user_id')
            mapping['recommendations']['user_id_field'] = 'MISSING - use any unique identifier'
        
        # Other roster fields
        roster_fields = {
            'group': ['u_group', 'group', 'department', 'team'],
            'skills_csv': ['u_skills_csv', 'skills_csv', 'skills', 'expertise'],
            'max_concurrent': ['u_max_concurrent', 'max_concurrent', 'max_tasks', 'capacity'],
            'on_call': ['u_on_call', 'on_call', 'available', 'active'],
        }
        
        for field_name, candidates in roster_fields.items():
            for candidate in candidates:
                if candidate in fields:
                    mapping['found_fields'].append((field_name, candidate))
                    mapping['recommendations'][field_name] = candidate
                    break
            else:
                mapping['missing_fields'].append(field_name)
    
    # For incidents/tickets tables
    elif 'incident' in schema_info['table_name'].lower() or 'ticket' in schema_info['table_name'].lower():
        
        # Short description candidates
        desc_candidates = ['u_short_description', 'short_description', 'description', 'summary', 'title', 'subject']
        for candidate in desc_candidates:
            if candidate in fields:
                mapping['found_fields'].append(('short_description', candidate))
                mapping['recommendations']['short_description_field'] = candidate
                break
        
        if 'short_description' not in mapping['recommendations']:
            mapping['missing_fields'].append('short_description')
        
        # Category candidates
        cat_candidates = ['u_category', 'category', 'type', 'group', 'classification']
        for candidate in cat_candidates:
            if candidate in fields:
                mapping['found_fields'].append(('category', candidate))
                mapping['recommendations']['category_field'] = candidate
                break
        
        if 'category' not in mapping['recommendations']:
            mapping['missing_fields'].append('category')
        
        # Priority candidates
        pri_candidates = ['u_priority', 'priority', 'severity', 'priority_code', 'impact']
        for candidate in pri_candidates:
            if candidate in fields:
                mapping['found_fields'].append(('priority', candidate))
                mapping['recommendations']['priority_field'] = candidate
                break
        
        if 'priority' not in mapping['recommendations']:
            mapping['missing_fields'].append('priority')
        
        # State candidates
        state_candidates = ['state', 'u_state', 'status', 'u_status', 'status_code']
        for candidate in state_candidates:
            if candidate in fields:
                mapping['found_fields'].append(('state', candidate))
                mapping['recommendations']['state_field'] = candidate
                break
        
        if 'state' not in mapping['recommendations']:
            mapping['missing_fields'].append('state')
    
    return mapping

def main():
    print("\n" + "🔍 " * 30)
    print("COMPLETE SCHEMA DISCOVERY & ANALYSIS")
    print("🔍 " * 30)
    
    # Load config
    config = load_env()
    
    print(f"\n📡 ServiceNow Instance: {config['instance_url']}")
    print(f"👤 Username: {config['username']}")
    print(f"📦 Roster Table: {config['roster_table']}")
    print(f"📦 Incidents Table: {config['incidents_table']}")
    
    # Discover schemas
    results = {}
    
    print(f"\n\n{'#'*100}")
    print(f"# STEP 1: DISCOVERING ROSTER/PEOPLE TABLE")
    print(f"{'#'*100}")
    
    roster_schema = discover_table_full_schema(config['roster_table'], config)
    if roster_schema:
        results['roster'] = roster_schema
        roster_mapping = generate_field_mapping(roster_schema)
        print(f"\n\n🗺️ FIELD MAPPING FOR ROSTER:")
        print(f"{'─'*100}")
        print(f"Found Fields: {roster_mapping['found_fields']}")
        print(f"Missing Fields: {roster_mapping['missing_fields']}")
        print(f"Recommendations: {roster_mapping['recommendations']}")
    
    print(f"\n\n{'#'*100}")
    print(f"# STEP 2: DISCOVERING INCIDENTS/TICKETS TABLE")
    print(f"{'#'*100}")
    
    incidents_schema = discover_table_full_schema(config['incidents_table'], config)
    if incidents_schema:
        results['incidents'] = incidents_schema
        incidents_mapping = generate_field_mapping(incidents_schema)
        print(f"\n\n🗺️ FIELD MAPPING FOR INCIDENTS:")
        print(f"{'─'*100}")
        print(f"Found Fields: {incidents_mapping['found_fields']}")
        print(f"Missing Fields: {incidents_mapping['missing_fields']}")
        print(f"Recommendations: {incidents_mapping['recommendations']}")
    
    # Save results
    print(f"\n\n{'='*100}")
    print(f"💾 SAVING RESULTS")
    print(f"{'='*100}")
    
    discovery_file = Path("schema_discovery_results.json")
    with open(discovery_file, 'w') as f:
        json.dump(results, f, indent=2, default=str)
    
    print(f"✅ Saved to: {discovery_file}")
    
    # Generate .env file
    print(f"\n\n{'='*100}")
    print(f"📝 GENERATING .env FILE")
    print(f"{'='*100}")
    
    env_content = f"""# LLM Configuration (Azure OpenAI)
LLM_Wrapper_ENDPOINT=https://your-openai-endpoint.openai.azure.com/
AZURE_OPENAI_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENAI_API_VERSION=2024-02-15-preview
DEFAULT_MODEL=gpt-4-turbo-preview

# Assignment Configuration
TOP_K_COUNT=3
MIN_SCORE_THRESHOLD=40

# ServiceNow Configuration
SERVICENOW_ENABLED=true
SERVICENOW_INSTANCE_URL={config['instance_url']}
SERVICENOW_USERNAME={config['username']}
SERVICENOW_PASSWORD={config['password']}

# ServiceNow Table Names (DISCOVERED FROM YOUR INSTANCE)
SERVICENOW_ROSTER_TABLE={config['roster_table']}
SERVICENOW_INCIDENTS_TABLE={config['incidents_table']}
SERVICENOW_ASSIGNMENTS_TABLE=assignments_trackings
SERVICENOW_WORKLOAD_TABLE=workload_trackings
"""
    
    env_file = Path(".env")
    with open(env_file, 'w') as f:
        f.write(env_content)
    
    print(f"✅ Created: {env_file}")
    print(f"   Tables configured:")
    print(f"   - Roster: {config['roster_table']}")
    print(f"   - Incidents: {config['incidents_table']}")
    
    # Summary
    print(f"\n\n{'='*100}")
    print(f"📊 SUMMARY")
    print(f"{'='*100}")
    
    if results:
        for key, schema in results.items():
            print(f"\n{key.upper()}:")
            print(f"  Table: {schema['table_name']}")
            print(f"  Records: {schema['record_count']}")
            print(f"  Fields: {len(schema['fields'])}")
            print(f"  Fields: {', '.join(schema['fields'][:10])}")
            if len(schema['fields']) > 10:
                print(f"           ... and {len(schema['fields']) - 10} more")
    
    print(f"\n\n{'='*100}")
    print(f"✅ NEXT STEPS:")
    print(f"{'='*100}")
    print(f"""
1. Review the discovered schema:
   - Open: schema_discovery_results.json
   - Check: What fields are available
   
2. Your .env file has been created with:
   - Correct instance URL
   - Correct table names
   
3. Test the data loading:
   python test_system.py
   
4. Start the app:
   streamlit run app.py
   
5. Click: "🔄 Reload Data" button

Your data should now load from the NEW tables! 🎉
""")

if __name__ == "__main__":
    main()

