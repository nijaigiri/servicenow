# Assignment Display Fix

## Problem
1. **User ID Issue**: The task management interface was showing ServiceNow sys_ids like `4ceb5eed83cdf6104dc295d0deaad3cf` instead of the actual user IDs like `u003` in the "Assigned to" field.
2. **Incident Mapping Issue**: Assignments were not showing up in the UI because incident numbers were being stored as dictionary strings instead of plain incident numbers.

## Root Cause
1. **Reference Fields**: ServiceNow reference fields (`u_selected_user_id`, `u_incident_no`, `u_status`) return both `value` (sys_id) and `display_value` (readable value). The system was extracting the wrong values.
2. **Incident Number Mismatch**: Assignment map keys were like `"{'display_value': 'INC00117', 'value': 'INC00117'}"` but incident filtering was looking for just `"INC00117"`.

## Solution Implemented

### 1. Fixed Reference Field Extraction
**File:** `src/data/servicenow_client.py`

Modified the `get_assignments()` method to properly extract reference field values:
- **u_selected_user_id**: Extract `display_value` (user ID like 'u003') instead of `value` (sys_id)
- **u_incident_no**: Extract `display_value` (incident number like 'INC00117') instead of dict string
- **u_status**: Extract `display_value` (status like 'OPEN') instead of dict string
- **Added sysparm_display_value='all'**: Get both value and display_value from ServiceNow API
- **Debug logging**: Added comprehensive logging to show field extraction process

```python
# If u_selected_user_id is a dict, try to get display_value first (user ID like 'u003')
if isinstance(record.get('u_selected_user_id'), dict):
    user_ref = record['u_selected_user_id']
    display_value = user_ref.get('display_value', '')
    value = user_ref.get('value', '')
    
    # Prefer display_value if it exists
    if display_value and display_value != value:
        record['u_selected_user_id'] = display_value
    else:
        record['u_selected_user_id'] = value
```

### 2. Simplified Task Manager Display
**File:** `src/ui/task_manager.py`

Simplified the display logic to show the raw `u_selected_user_id` value directly:
- Use the existing `u_selected_user_id` field extraction (now gets display_value)
- Display the user ID directly without any lookup or conversion
- Added debug logging to track what user ID is being displayed

## Files Modified

1. **`src/data/servicenow_client.py`**
   - Modified `get_assignments()` to extract `display_value` from reference fields
   - Added `sysparm_display_value='all'` parameter to API calls
   - Added debug logging for reference field extraction

2. **`src/ui/task_manager.py`**
   - Simplified assignment display to show raw user ID
   - Removed user name lookup functionality
   - Added debug logging for displayed user ID

## Expected Result

**Before:** `👤 Assigned to: 4ceb5eed83cdf6104dc295d0deaad3cf`

**After:** `👤 Assigned to: u003`

## Testing

Use `test_user_lookup.py` to verify:
- Extraction of `u_selected_user_id` from assignment tracking table
- Correct display of user IDs (should be like 'u003', not sys_ids)

## Usage

The fix is automatically applied when viewing the Task Management page. The system will now show the actual user IDs from the `u_selected_user_id` field instead of sys_ids.
