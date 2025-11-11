"""Configuration management"""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # LLM Configuration
    LLM_ENDPOINT = os.getenv('LLM_Wrapper_ENDPOINT')
    AZURE_OPENAI_KEY = os.getenv('AZURE_OPENAI_KEY')
    OPENAI_API_VERSION = os.getenv('OPENAI_API_VERSION', '2024-02-15-preview')
    DEFAULT_MODEL = os.getenv('DEFAULT_MODEL', 'gpt-4-turbo-preview')
    
    # Assignment Configuration
    TOP_K = int(os.getenv('TOP_K_COUNT', 3))
    MIN_SCORE_THRESHOLD = int(os.getenv('MIN_SCORE_THRESHOLD', 40))
    
    # File Paths
    INPUT_DIR = "inputs"
    OUTPUT_DIR = "outputs"
    STORAGE_FILE = "outputs/assignments.xlsx"
    
    # Roster columns (MAPPING ServiceNow field names)
    # ServiceNow custom tables use 'u_' prefix for custom fields
    # These are fallback defaults - actual field names will be auto-detected from table
    ROSTER_COLS = {
        'user_id': 'user_id',  # Will try: user_id, u_user_id, username, name, sys_id
        'group': 'group',      # Will try: group, u_group, team, department
        'skills': 'skills_csv', # Will try: skills_csv, u_skills_csv, skills, expertise
        'shift_tz': 'shift_tz',
        'shift_start': 'shift_start',  # Will try: shift_start, u_shift_start, start_time
        'shift_end': 'shift_end',      # Will try: shift_end, u_shift_end, end_time
        'on_call': 'on_call',          # Will try: on_call, u_on_call, available
        'max_concurrent': 'max_concurrent'  # Will try: max_concurrent, u_max_concurrent, capacity
    }
    
    # Priority weights
    PRIORITY_WEIGHTS = {
        'P1': 100,
        'P2': 75,
        'P3': 50,
        'P4': 25
    }
    
    # ServiceNow Configuration
    SERVICENOW_ENABLED = os.getenv('SERVICENOW_ENABLED', 'false').lower() == 'true'
    SERVICENOW_INSTANCE_URL = os.getenv('SERVICENOW_INSTANCE_URL', '')
    SERVICENOW_USERNAME = os.getenv('SERVICENOW_USERNAME', '')
    SERVICENOW_PASSWORD = os.getenv('SERVICENOW_PASSWORD', '')
    
    # ServiceNow Table Names (as created by user)
    SERVICENOW_ROSTER_TABLE = os.getenv('SERVICENOW_ROSTER_TABLE', 'rosters')
    SERVICENOW_INCIDENTS_TABLE = os.getenv('SERVICENOW_INCIDENTS_TABLE', 'incidents_1s')
    SERVICENOW_ASSIGNMENTS_TABLE = os.getenv('SERVICENOW_ASSIGNMENTS_TABLE', 'assignments_trackings')
    SERVICENOW_WORKLOAD_TABLE = os.getenv('SERVICENOW_WORKLOAD_TABLE', 'workload_trackings')

