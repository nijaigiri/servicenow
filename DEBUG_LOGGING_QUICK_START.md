# 🔍 Debug Logging - Quick Start Guide

**Status:** Comprehensive logging added to all critical functions  
**Purpose:** See exactly what queries are sent and what results are returned

---

## 🚀 Quick Start (3 Steps)

### Step 1: Start the App
```bash
streamlit run app.py
```

### Step 2: Trigger the Debug Logs

1. Click **"🔄 Reload Data"** button in sidebar
2. Navigate to **"📝 Assign Tickets"** page
3. Go to **"📋 Task Management"** page
4. Click **"🔄 Refresh Data"** button

### Step 3: Check the Console

Look for three major sections in your terminal:

---

## 📋 What You'll See in Console

### Section 1: ServiceNow API Query

```
================================================================================
📤 SERVICENOW INCIDENTS API CALL
================================================================================
URL: https://dev213430.service-now.com/api/now/table/u_incidents1
Query Filter (sysparm_query): state!=6^ORstate!=closed^ORstateISNOTEMPTY
📥 Response Status Code: 200
📦 Records returned by ServiceNow: 3
🔍 Sample records:
   [0] sys_id=abc123, state=Open, desc=Database timeout
   [1] sys_id=xyz789, state=Open, desc=Network error
   [2] sys_id=ghi789, state=Open, desc=Another issue
================================================================================
```

**Read this to find:**
- ✅ What query was sent?
- ✅ How many records came back?
- ✅ What are the sys_ids?
- ✅ What are the states?

---

### Section 2: Assignments Found

```
================================================================================
🔍 TASK MANAGEMENT - FETCHING ASSIGNMENTS
================================================================================
✅ Assignments DF received:
   - Length: 1
📋 Assignment records:
   [0] incident_id=abc123, assigned_to=user_john
📊 Summary:
   - Total assigned incidents: 1
   - Assigned incident IDs: {'abc123'}
================================================================================
```

**Read this to find:**
- ✅ How many assignments in ServiceNow?
- ✅ Which incidents are assigned?
- ✅ Which users are assigned?

---

### Section 3: Filtering Logic

```
================================================================================
🔍 TASK MANAGEMENT - FILTERING INCIDENTS
================================================================================
Total incidents from ServiceNow: 3
Assigned incident IDs to exclude: {'abc123'}

Filtering details:
   sys_id=abc123: ASSIGNED (will exclude) - Database timeout
   sys_id=xyz789: UNASSIGNED (will include) - Network error
   sys_id=ghi789: UNASSIGNED (will include) - Another issue

✅ Final result: 2 unassigned incidents
================================================================================
```

**Read this to find:**
- ✅ Which incidents will be excluded?
- ✅ Which incidents will be included?
- ✅ Final count of unassigned incidents?

---

## 🎯 Interpret the Output

### If You See 3 Incidents (Wrong - Should Be Different Count)

**Check Step 1 Output:**
```
📦 Records returned by ServiceNow: 3

🔍 Sample records:
   [0] state=Closed
   [1] state=Closed
   [2] state=Open
```

**Problem:** Query returned closed incidents!  
**Why:** The query filter might not be working correctly

---

### If Select Incident Shows All 3 Incidents (Wrong - Should Show Only Unassigned)

**Check Step 2 Output:**
```
- Length: 0
✅ No assignments found
```

**Problem:** No assignments being fetched!  
**Why:** Need to check if u_assignment_tracking table has records

---

**Check Step 3 Output:**
```
✅ Final result: 3 unassigned incidents
```

**Problem:** All incidents showing as unassigned!  
**Why:** Either sys_id doesn't match incident_id OR assignments table is empty

---

## 📊 Expected Output Examples

### Correct (1 Assigned, 2 Unassigned)

```
Incidents: 3
Assignments: 1
Final result: 2 unassigned incidents ✅
```

### Incorrect (All Showing, None Filtered)

```
Incidents: 3
Assignments: 0
Final result: 3 unassigned incidents ❌
```

### Incorrect (Query Problem)

```
Query returned: state=Closed
Final result: 3 unassigned incidents (all closed) ❌
```

---

## 🔧 How to Fix Common Issues

### Issue: Task Management shows 3 when should show 1

**Check in console:**
1. What query was sent? → Is it the right query?
2. What records came back? → Are any closed?
3. How many assignments? → Should be 2

**Fix:** Verify ServiceNow query is correct

---

### Issue: Select Incident shows all 3

**Check in console:**
1. Are assignments being fetched? → Length should be > 0
2. Do sys_ids match incident_ids? → Should be exact match

**Fix:** Check if u_assignment_tracking table is populated

---

## 💡 Key Log Markers

Look for these exact markers:

| Marker | Meaning | Location |
|--------|---------|----------|
| `📤 SERVICENOW INCIDENTS API CALL` | API query sent | servicenow_client.py |
| `📦 Records returned by ServiceNow` | Results received | servicenow_client.py |
| `🔍 TASK MANAGEMENT - FETCHING ASSIGNMENTS` | Getting assignments | task_manager.py |
| `🔍 TASK MANAGEMENT - FILTERING INCIDENTS` | Filtering logic | task_manager.py |
| `✅ Final result:` | End result | task_manager.py |

---

## ✨ Summary

The logging shows you:

```
1. Query Sent
   └─ What parameters sent to ServiceNow

2. Results Received
   └─ What records came back (sys_id, state, description)

3. Assignments Found
   └─ Which incidents are assigned to whom

4. Filtering Applied
   └─ Which incidents excluded vs included

5. Final Result
   └─ How many unassigned incidents to show
```

This makes it easy to spot where the problem is!

---

## 🚀 Next Steps

1. Run the app
2. Trigger the debug logs
3. Check the console output
4. Compare with expected output
5. Report back with the console output

That's it! The logging will show us exactly what's happening. 🎉

