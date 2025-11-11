"""
Create .env file with your ServiceNow configuration
"""
from pathlib import Path
import os

def create_env_file():
    """Create .env file with user inputs"""
    
    print("\n" + "="*80)
    print("CREATE .ENV FILE - ServiceNow Configuration")
    print("="*80)
    
    # Get current values from environment or defaults
    default_instance = os.getenv('SERVICENOW_INSTANCE_URL', 'https://dev213430.service-now.com')
    default_user = os.getenv('SERVICENOW_USERNAME', 'swathilakshmi.9344@gmail.com')
    default_pass = os.getenv('SERVICENOW_PASSWORD', 'Swathi@12345')
    default_roster = os.getenv('SERVICENOW_ROSTER_TABLE', 'rosters')
    default_incidents = os.getenv('SERVICENOW_INCIDENTS_TABLE', 'incidents_1s')
    
    print("\n📝 Enter your ServiceNow configuration:")
    print("(Press Enter to use default shown in brackets)")
    
    # Instance URL
    print(f"\n🔗 ServiceNow Instance URL:")
    print(f"   Default: {default_instance}")
    instance = input("   Your URL: ").strip() or default_instance
    
    # Username
    print(f"\n👤 ServiceNow Username:")
    print(f"   Default: {default_user}")
    username = input("   Your username: ").strip() or default_user
    
    # Password
    print(f"\n🔐 ServiceNow Password:")
    print(f"   Default: {default_pass}")
    password = input("   Your password: ").strip() or default_pass
    
    # Roster table
    print(f"\n📦 Roster/People Table Name:")
    print(f"   Default: {default_roster}")
    print("   (Check your ServiceNow instance for the exact table name)")
    roster_table = input("   Table name: ").strip() or default_roster
    
    # Incidents table
    print(f"\n📦 Incidents/Tickets Table Name:")
    print(f"   Default: {default_incidents}")
    print("   (Check your ServiceNow instance for the exact table name)")
    incidents_table = input("   Table name: ").strip() or default_incidents
    
    # Generate .env content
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
SERVICENOW_INSTANCE_URL={instance}
SERVICENOW_USERNAME={username}
SERVICENOW_PASSWORD={password}

# ServiceNow Table Names (as created in your instance)
SERVICENOW_ROSTER_TABLE={roster_table}
SERVICENOW_INCIDENTS_TABLE={incidents_table}
SERVICENOW_ASSIGNMENTS_TABLE=assignments_trackings
SERVICENOW_WORKLOAD_TABLE=workload_trackings
"""
    
    # Save .env file
    env_file = Path(".env")
    with open(env_file, 'w') as f:
        f.write(env_content)
    
    print(f"\n\n{'='*80}")
    print(f"✅ .env FILE CREATED SUCCESSFULLY")
    print(f"{'='*80}")
    print(f"\nConfiguration saved:")
    print(f"  Instance: {instance}")
    print(f"  Username: {username}")
    print(f"  Roster Table: {roster_table}")
    print(f"  Incidents Table: {incidents_table}")
    
    print(f"\n\n{'='*80}")
    print(f"📊 NEXT STEPS")
    print(f"{'='*80}")
    print(f"""
1. Discover your table schema:
   python complete_schema_discovery.py
   
   This will analyze your actual ServiceNow tables and show:
   - All available fields
   - Sample data
   - Recommended field mappings
   
2. The code will be automatically optimized based on your schema

3. Test data loading:
   python test_system.py
   
4. Start the application:
   streamlit run app.py
   
5. Click "🔄 Reload Data" to load your data

Your data should now load successfully! 🎉
""")
    
    return env_file

if __name__ == "__main__":
    create_env_file()

