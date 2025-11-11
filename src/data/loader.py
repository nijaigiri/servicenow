"""Data loading from Excel files or ServiceNow"""
import pandas as pd
from pathlib import Path
from typing import Tuple, Optional
from ..utils.config import Config
from .servicenow_client import ServiceNowClient

class DataLoader:
    def __init__(self, use_servicenow: bool = None, sn_client: Optional[ServiceNowClient] = None):
        self.input_dir = Path(Config.INPUT_DIR)
        self.use_servicenow = use_servicenow if use_servicenow is not None else Config.SERVICENOW_ENABLED
        self.sn_client = sn_client
        
        # Initialize ServiceNow client if needed
        if self.use_servicenow and not self.sn_client:
            try:
                self.sn_client = ServiceNowClient()
            except Exception as e:
                print(f"❌ ServiceNow client initialization failed: {e}")
                raise
    
    def load_roster(self, filename: str = "dummy_roster_servicenow.xlsx") -> pd.DataFrame:
        """Load roster data from ServiceNow (no Excel fallback)"""
        if self.use_servicenow and self.sn_client:
            try:
                print("📡 Loading roster from ServiceNow...")
                roster_df = self.sn_client.get_roster_data()
                if roster_df is not None and len(roster_df) > 0:
                    print(f"✓ Loaded roster from ServiceNow: {len(roster_df)} people")
                    return roster_df
                else:
                    print("⚠️ No roster data from ServiceNow")
                    return pd.DataFrame()
            except Exception as e:
                print(f"❌ Error loading from ServiceNow: {e}")
                raise
        
        # If ServiceNow not enabled, raise error
        raise ValueError("ServiceNow must be enabled. Set SERVICENOW_ENABLED=true in .env")
    
    def load_incidents(self, filename: str = "incidents.xlsx") -> pd.DataFrame:
        """Load incidents data from ServiceNow (no Excel fallback)"""
        if self.use_servicenow and self.sn_client:
            try:
                print("📡 Loading incidents from ServiceNow...")
                incidents_df = self.sn_client.get_incidents()
                if incidents_df is not None and len(incidents_df) > 0:
                    print(f"✓ Loaded incidents from ServiceNow: {len(incidents_df)} incidents")
                    return incidents_df
                else:
                    print("⚠️ No incidents from ServiceNow")
                    return pd.DataFrame()
            except Exception as e:
                print(f"❌ Error loading from ServiceNow: {e}")
                raise
        
        # If ServiceNow not enabled, raise error
        raise ValueError("ServiceNow must be enabled. Set SERVICENOW_ENABLED=true in .env")
    
    def load_all(self) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Load both roster and incidents"""
        roster_df = self.load_roster()
        incidents_df = self.load_incidents()
        return roster_df, incidents_df

