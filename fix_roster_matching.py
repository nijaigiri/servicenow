"""
Script to analyze and fix roster matching issues
Shows what fields are actually in u_roster1 and fixes the mapping
"""
import sys
from src.data.servicenow_client import ServiceNowClient
from src.utils.config import Config
import pandas as pd
import json

def analyze_roster_structure():
    """Analyze the actual u_roster1 table structure"""
    
    print("\n" + "="*100)
    print("🔍 ANALYZING ROSTER TABLE STRUCTURE")
    print("="*100)
    
    try:
        client = ServiceNowClient()
        
        # Fetch roster data
        print(f"\n📡 Fetching from table: {Config.SERVICENOW_ROSTER_TABLE}")
        roster_df = client.get_roster_data()
        
        if roster_df is None or roster_df.empty:
            print("❌ No roster data returned")
            return None
        
        print(f"\n✅ Fetched {len(roster_df)} roster records")
        
        # Analyze structure
        print(f"\n📊 ROSTER TABLE STRUCTURE:")
        print(f"{'─'*100}")
        print(f"Total fields: {len(roster_df.columns)}")
        print(f"\nAll columns in u_roster1:")
        for i, col in enumerate(roster_df.columns, 1):
            sample_val = str(roster_df[col].iloc[0])[:60] if len(roster_df) > 0 else "N/A"
            print(f"  {i:2d}. {col:<35} = {sample_val}")
        
        # Look for key fields
        print(f"\n🔑 KEY FIELDS FOR MATCHING:")
        print(f"{'─'*100}")
        
        key_fields = {
            'user_id': ['u_user_id', 'user_id', 'username', 'name', 'sys_id'],
            'skills': ['u_skills_csv', 'skills_csv', 'u_skills', 'skills', 'expertise'],
            'shift_start': ['u_shift_start', 'shift_start', 'start_time'],
            'shift_end': ['u_shift_end', 'shift_end', 'end_time'],
            'max_concurrent': ['u_max_concurrent', 'max_concurrent', 'max_tasks', 'capacity'],
            'on_call': ['u_on_call', 'on_call', 'available', 'status'],
            'group': ['u_group', 'group', 'team', 'department']
        }
        
        found_mapping = {}
        for logical_name, candidates in key_fields.items():
            for candidate in candidates:
                if candidate in roster_df.columns:
                    sample = str(roster_df[candidate].iloc[0])[:40] if len(roster_df) > 0 else "N/A"
                    print(f"  ✅ {logical_name:<20} = {candidate:<25} [{sample}]")
                    found_mapping[logical_name] = candidate
                    break
            else:
                print(f"  ❌ {logical_name:<20} = NOT FOUND")
        
        # First record details
        print(f"\n📝 FIRST RECORD (Full Details):")
        print(f"{'─'*100}")
        if len(roster_df) > 0:
            first = roster_df.iloc[0].to_dict()
            for key, value in first.items():
                print(f"  {key:<35} = {str(value)[:60]}")
        
        # Generate suggested config
        print(f"\n💾 SUGGESTED CONFIG.PY ROSTER_COLS:")
        print(f"{'─'*100}")
        print(f"""
ROSTER_COLS = {{
    "user_id": "{found_mapping.get('user_id', 'user_id')}",
    "group": "{found_mapping.get('group', 'group')}",
    "on_call": "{found_mapping.get('on_call', 'on_call')}",
    "skills": "{found_mapping.get('skills', 'skills_csv')}",
    "shift_start": "{found_mapping.get('shift_start', 'shift_start')}",
    "shift_end": "{found_mapping.get('shift_end', 'shift_end')}",
    "max_concurrent": "{found_mapping.get('max_concurrent', 'max_concurrent')}"
}}
""")
        
        return roster_df, found_mapping
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None, None

def analyze_incidents_and_match():
    """Analyze incidents and show what matching should look like"""
    
    print(f"\n\n" + "="*100)
    print("🔍 ANALYZING INCIDENTS & MATCHING")
    print("="*100)
    
    try:
        client = ServiceNowClient()
        
        # Fetch incidents
        print(f"\n📡 Fetching from table: {Config.SERVICENOW_INCIDENTS_TABLE}")
        incidents_df = client.get_incidents()
        
        if incidents_df is None or incidents_df.empty:
            print("❌ No incidents returned")
            return
        
        print(f"\n✅ Fetched {len(incidents_df)} incidents")
        
        # Show first incident
        if len(incidents_df) > 0:
            print(f"\n📋 FIRST INCIDENT:")
            print(f"{'─'*100}")
            incident = incidents_df.iloc[0].to_dict()
            
            subcategory = incident.get('subcategory') or incident.get('category', 'Unknown')
            priority = incident.get('priority', 'P3')
            opened_at = incident.get('opened_at', 'Unknown')
            
            print(f"  Subcategory: {subcategory}")
            print(f"  Priority: {priority}")
            print(f"  Opened At: {opened_at}")
            print(f"  Description: {str(incident.get('short_description', 'N/A'))[:80]}")
        
        return incidents_df
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

def main():
    print("\n" + "🔧 " * 30)
    print(" ROSTER MATCHING ANALYSIS & FIX")
    print("🔧 " * 30)
    
    # Analyze roster
    roster_df, found_mapping = analyze_roster_structure()
    
    if roster_df is None:
        print("\n❌ Could not analyze roster. Check ServiceNow connection.")
        return
    
    # Analyze incidents
    incidents_df = analyze_incidents_and_match()
    
    # Show matching example
    if incidents_df is not None and len(incidents_df) > 0 and len(roster_df) > 0:
        print(f"\n\n" + "="*100)
        print("🎯 EXAMPLE MATCHING FOR FIRST INCIDENT")
        print("="*100)
        
        incident = incidents_df.iloc[0]
        subcategory = (incident.get('subcategory') or incident.get('category', '')).lower().strip()
        
        print(f"\nIncident Subcategory to match: '{subcategory}'")
        print(f"Looking for matching skills in roster...\n")
        
        skills_col = found_mapping.get('skills', 'skills_csv')
        user_id_col = found_mapping.get('user_id', 'user_id')
        
        matched_count = 0
        for idx, person in roster_df.iterrows():
            skills = str(person.get(skills_col, '')).lower()
            user_id = person.get(user_id_col, 'Unknown')
            
            if subcategory and subcategory in skills:
                matched_count += 1
                on_call = person.get(found_mapping.get('on_call', 'on_call'), 'No')
                max_conc = person.get(found_mapping.get('max_concurrent', 'max_concurrent'), 'N/A')
                print(f"  ✅ {user_id}: Skills={skills[:40]} | On-call={on_call} | Max={max_conc}")
        
        if matched_count == 0:
            print(f"  ❌ No matches found for '{subcategory}'")
            print(f"\n  Available skills in roster:")
            for idx, person in roster_df.iterrows():
                skills = str(person.get(skills_col, ''))
                user_id = person.get(user_id_col, 'Unknown')
                print(f"    - {user_id}: {skills}")
    
    # Summary
    print(f"\n\n" + "="*100)
    print("📋 SUMMARY & NEXT STEPS")
    print("="*100)
    print(f"""
1. Field Mapping Found:
   {json.dumps(found_mapping, indent=2)}

2. What's happening:
   - Roster is loaded from: {Config.SERVICENOW_ROSTER_TABLE}
   - Incidents are loaded from: {Config.SERVICENOW_INCIDENTS_TABLE}
   - Matching by: Subcategory → Skills CSV

3. For proper matching to work:
   ✓ Roster must have skills field with comma-separated values
   ✓ Each skill should match incident subcategory
   ✓ Shift times should be in HH:MM format
   ✓ Max concurrent should be an integer
   ✓ On-call should be Yes/No or 1/0

4. Update Config if needed:
   - Edit: src/utils/config.py
   - Update ROSTER_COLS with the mapped fields shown above

5. Restart app:
   $ streamlit run app.py
""")

if __name__ == "__main__":
    main()

