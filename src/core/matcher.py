"""Matching engine for incidents and roster with Indian timezone support"""
from typing import Dict
import pandas as pd
from datetime import datetime, time
import pytz
from ..utils.config import Config

class Matcher:
    def __init__(self, roster_df: pd.DataFrame = None, storage=None):
        # EXPLICIT None check to avoid pandas truth-value error
        if roster_df is None:
            self.roster_df = pd.DataFrame()
        else:
            # keep a copy to avoid side-effects
            self.roster_df = roster_df.copy()
        self.cols = Config.ROSTER_COLS
        self.storage = storage
        self.indian_tz = pytz.timezone('Asia/Kolkata')

    def find_candidates(self, incident: Dict) -> pd.DataFrame:
        """Return filtered roster candidates based on skills, shift, and capacity"""
        if self.roster_df is None or self.roster_df.empty:
            print("❌ find_candidates(): roster_df is empty or None")
            return pd.DataFrame()

        candidates = self.roster_df.copy()
        
        # Get subcategory (this is what we match against skills)
        subcategory = (incident.get('subcategory') or incident.get('category', '')).lower().strip()
        print(f"\n🔍 Matching for subcategory: '{subcategory}'")
        print(f"📋 Total roster records: {len(candidates)}")

        # Find the correct skills column
        skills_col = self.cols.get('skills', 'skills_csv')
        if skills_col not in candidates.columns:
            alt_cols = ['skills_csv', 'u_skills_csv', 'skills', 'expertise', 'u_skills']
            for col in alt_cols:
                if col in candidates.columns:
                    skills_col = col
                    print(f"📌 Skills column found: {col}")
                    break
            else:
                print(f"⚠️ No skills column found. Using all roster members.")
                skills_col = None

        # Skill-based filtering (required match)
        if skills_col and subcategory:
            def matches_skill(skills_csv):
                if pd.isna(skills_csv) or not skills_csv:
                    return False
                skills_str = str(skills_csv).strip().lower()
                if not skills_str:
                    return False
                # Split by comma and check if subcategory matches any skill
                skills = [s.strip().lower() for s in skills_str.split(',')]
                # Match if subcategory is exact match or is substring of any skill
                match = subcategory in skills or any(subcategory in skill.strip() for skill in skills)
                return match

            skill_mask = candidates[skills_col].apply(matches_skill)
            matched_count = skill_mask.sum()
            print(f"✅ Skill matches: {matched_count} / {len(candidates)} candidates")
            
            if matched_count > 0:
                candidates = candidates[skill_mask]
            else:
                # If no skill matches, log available skills
                print(f"\n⚠️ No skill matches for '{subcategory}'")
                print(f"   Available skills in roster:")
                for idx, row in self.roster_df.iterrows():
                    user = row.get(self.cols.get('user_id', 'user_id'), f'User-{idx}')
                    skills = row.get(skills_col, '')
                    print(f"     - {user}: {skills}")
                # Return empty to show no candidates match
                return pd.DataFrame()
        elif not subcategory:
            print(f"⚠️ No subcategory to match - returning all roster members")
        
        print(f"📊 After skill filtering: {len(candidates)} candidates")

        # Capacity-based filtering (only when storage provided)
        if self.storage is not None and not candidates.empty:
            user_id_col = self.cols.get('user_id', 'u_user_id')
            if user_id_col not in candidates.columns:
                if 'u_user_id' in candidates.columns:
                    user_id_col = 'u_user_id'
                elif 'user_id' in candidates.columns:
                    user_id_col = 'user_id'
            print(f"📌 DEBUG: Using user_id column = '{user_id_col}' for capacity checks")

            def has_capacity(row):
                try:
                    user_id = row.get(user_id_col)
                    if not user_id or pd.isna(user_id):
                        return False
                    return bool(self.storage.is_user_available(str(user_id), self.roster_df))
                except Exception as e:
                    print(f"⚠️ has_capacity exception for row: {e}")
                    return False

            cap_mask = candidates.apply(has_capacity, axis=1)
            print(f"⚙️ Capacity-available: {cap_mask.sum()} / {len(candidates)}")
            # ✅ STRICT: Only keep users with available capacity
            # DO NOT suggest users at max_concurrent
            if cap_mask.sum() > 0:
                candidates = candidates[cap_mask]
                print(f"✅ Filtering: Keeping only {len(candidates)} users with available capacity")
            else:
                print("⚠️ No users available with capacity! All users at max_concurrent.")
                print("   Returning empty - no suggestions until capacity frees up.")
                return pd.DataFrame()  # Return empty if no one has capacity

        # ✅ Ensure user_id is properly available for recommendations
        # Find user_id column if not already present
        user_id_col = self.cols.get('user_id', 'user_id')
        if user_id_col not in candidates.columns:
            # Try alternatives
            for alt_col in ['user_id', 'u_user_id', 'username', 'name', 'sys_id']:
                if alt_col in candidates.columns:
                    candidates['user_id'] = candidates[alt_col]
                    print(f"📌 Mapped {alt_col} → user_id")
                    break
            else:
                print("⚠️ No user identifier found in candidates")
        else:
            candidates['user_id'] = candidates[user_id_col]
        
        # Ensure user_id column is string
        if 'user_id' in candidates.columns:
            candidates['user_id'] = candidates['user_id'].astype(str).fillna('Unknown')

        # Final summary
        print(f"🎯 Total eligible candidates: {len(candidates)}")
        if len(candidates) > 0:
            print(f"   Sample candidates:")
            for idx in range(min(3, len(candidates))):
                user_name = candidates.iloc[idx].get('name', candidates.iloc[idx].get('user_id', 'Unknown'))
                skills = candidates.iloc[idx].get(skills_col, 'N/A') if skills_col else 'N/A'
                print(f"     - {user_name}: {skills}")
        
        # ensure DataFrame return type
        return candidates.reset_index(drop=True) if isinstance(candidates, pd.DataFrame) else pd.DataFrame()

    def match_skill(self, incident_subcategory: str, skills_csv: str) -> bool:
        if pd.isna(skills_csv) or not incident_subcategory:
            return False
        skills = [s.strip().lower() for s in str(skills_csv).split(',')]
        incident_sub = incident_subcategory.lower()
        return any(incident_sub == skill or incident_sub in skill for skill in skills)

    def _check_shift_time(self, incident_time_str: str, person: pd.Series) -> bool:
        """Check if incident opened during person's shift (India tz)."""
        try:
            from dateutil import parser
            # parse incident time
            incident_time = parser.parse(incident_time_str) if isinstance(incident_time_str, str) \
                else pd.to_datetime(incident_time_str)

            if incident_time.tzinfo is None:
                incident_time = pytz.utc.localize(incident_time)
            incident_time_indian = incident_time.astimezone(self.indian_tz)

            shift_start_col = self.cols.get('shift_start', 'shift_start')
            shift_end_col = self.cols.get('shift_end', 'shift_end')
            shift_start = person.get(shift_start_col, '') or person.get('u_shift_start', '') or person.get('shift_start', '')
            shift_end = person.get(shift_end_col, '') or person.get('u_shift_end', '') or person.get('shift_end', '')

            if pd.isna(shift_start) or pd.isna(shift_end) or not shift_start or not shift_end:
                return True

            # normalize strings to HH:MM or HH:MM:SS
            start_s = str(shift_start).strip()[:8]
            end_s = str(shift_end).strip()[:8]
            # allow "08:00" or "08:00:00"
            try:
                start_time = time.fromisoformat(start_s if len(start_s) >= 5 else start_s + ':00')
                end_time = time.fromisoformat(end_s if len(end_s) >= 5 else end_s + ':00')
            except Exception:
                return True

            today = datetime.now(self.indian_tz).date()
            start_dt = self.indian_tz.localize(datetime.combine(today, start_time))
            end_dt = self.indian_tz.localize(datetime.combine(today, end_time))

            if start_time < end_time:
                return start_dt <= incident_time_indian <= end_dt
            else:
                # overnight shift
                return incident_time_indian >= start_dt or incident_time_indian <= end_dt

        except Exception as e:
            print(f"⚠️ Shift validation error: {e}")
            return True

    def is_on_call(self, person: pd.Series) -> bool:
        on_call_col = self.cols.get('on_call', 'on_call')
        if on_call_col not in person.index:
            for candidate in ['u_on_call', 'on_call']:
                if candidate in person.index:
                    on_call_col = candidate
                    break
        on_call_val = person.get(on_call_col, 'No')
        return str(on_call_val).strip().lower() in ['yes', 'y', 'true', '1']

    def get_availability_message(self) -> str:
        if self.storage is None:
            return "⚠️ Workload tracking unavailable"

        available_count = 0
        total = 0
        user_id_col = self.cols.get('user_id', 'u_user_id')
        for _, row in self.roster_df.iterrows():
            total += 1
            user_id = row.get(user_id_col) or row.get('u_user_id') or row.get('user_id')
            if user_id and not pd.isna(user_id):
                try:
                    if self.storage.is_user_available(str(user_id), self.roster_df):
                        available_count += 1
                except Exception as e:
                    print(f"⚠️ is_user_available error for {user_id}: {e}")

        if available_count == 0:
            return "❌ No team members available"
        return f"✅ {available_count}/{total} available for assignment"
