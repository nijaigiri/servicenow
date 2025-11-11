# 🔍 Complete HTTP Request/Response Logging - Debug Guide

## ✅ What's Been Added

I've added comprehensive logging to capture ALL HTTP requests and responses to/from ServiceNow.

---

## 📊 What You'll See in Console

### When Creating an Assignment:

```
================================================================================
📤 OUTGOING REQUEST (CREATE ASSIGNMENT)
================================================================================
Method: POST
URL: https://dev213430.service-now.com/api/now/table/u_assignment_tracking
Auth: Basic (username:****)
Headers: {
  "Content-Type": "application/json",
  "Accept": "application/json"
}
Body (JSON):
{
  "assignment_id": "ASSIGN_20251107_160358_u004",
  "incident_short_desc": "P2: SSO loop after password reset",
  "category": "Access",
  "subcategory": "SSO",
  "priority": "P3",
  "opened_at": "2025-11-06T23:07:36",
  "selected_user_id": "u004",
  "status": "OPEN",
  "assigned_at": "2025-11-07T16:03:58.391487",
  ...
}
================================================================================

================================================================================
📥 INCOMING RESPONSE (CREATE ASSIGNMENT)
================================================================================
Status Code: 201
Headers: {
  "Content-Type": "application/json",
  "Content-Length": "234"
}
Body:
{"result": {"sys_id": "3a604ffd838932104dc295d0deaad352", ...}}
================================================================================
```

### When Finding Workload Record:

```
================================================================================
📤 OUTGOING REQUEST (FIND WORKLOAD - GET)
================================================================================
Method: GET
URL: https://dev213430.service-now.com/api/now/table/u_workload_tracking?sysparm_query=user_id%3Du004&sysparm_limit=1
Auth: Basic (username:****)
Query Params: {'sysparm_query': 'user_id=u004', 'sysparm_limit': 1}
================================================================================

================================================================================
📥 INCOMING RESPONSE (FIND WORKLOAD)
================================================================================
Status Code: 200
Body:
{"result": [{"sys_id": "a44d3e79838932104dc295d0deaad3f2", "user_id": "u004", "workload_count": "2", ...}]}
================================================================================
```

### When Updating Workload:

```
================================================================================
📤 OUTGOING REQUEST (UPDATE WORKLOAD - PATCH/PUT)
================================================================================
Method: PATCH (or PUT)
URL: https://dev213430.service-now.com/api/now/table/u_workload_tracking/a44d3e79838932104dc295d0deaad3f2
Auth: Basic (username:****)
Headers: {
  "Content-Type": "application/json",
  "Accept": "application/json"
}
Body (JSON):
{
  "assignment_id": "ASSIGN_20251107_160358_u004",
  "status": "OPEN",
  "workload_count": 3,
  "assigned_at": "2025-11-07T16:04:03.380492",
  "user_id": "u004"
}
================================================================================

================================================================================
📥 INCOMING RESPONSE (UPDATE WORKLOAD)
================================================================================
Status Code: 200
Body:
{"result": {"sys_id": "a44d3e79838932104dc295d0deaad3f2", "workload_count": "3", ...}}
================================================================================
```

---

## 🔧 How to Use This Logging

### 1. **Check Authentication**
Look for:
```
Auth: Basic (username:****)
```
This confirms Basic Auth is being sent. If missing, there's an auth problem.

### 2. **Verify HTTP Method**
Check:
- POST → Creating new record ✅
- PUT/PATCH → Updating record ✅
- GET → Finding/fetching record ✅

### 3. **Check Request Body**
Look for:
```json
{
  "assignment_id": "ASSIGN_20251107_160358_u004",
  "incident_short_desc": "...",
  "workload_count": 3
}
```

**Issues to look for:**
- ❌ Empty strings `""` for fields (should have values)
- ❌ `null` values instead of actual data
- ❌ Missing expected fields
- ❌ Field names don't match ServiceNow column names

### 4. **Check Status Codes**
- ✅ 200-201: Success
- ❌ 400: Bad request (check field names, data types)
- ❌ 401: Auth failed (check username/password)
- ❌ 403: Permission denied (ACLs on table)
- ❌ 404: Table not found

### 5. **Check Response Body**
Success response:
```json
{
  "result": {
    "sys_id": "3a604ffd838932104dc295d0deaad352",
    "assignment_id": "ASSIGN_20251107_160358_u004",
    "workload_count": "3"
  }
}
```

Error response:
```json
{
  "error": {
    "message": "Invalid table name",
    "detail": null
  },
  "status": "failure"
}
```

---

## 📋 Complete Request Flow Logging

When you assign a ticket, you'll see this sequence:

```
1️⃣ FIND WORKLOAD (GET)
   └─ Search for existing workload record
   └─ Check response for sys_id or empty result

2️⃣ CREATE or UPDATE WORKLOAD (POST or PUT)
   └─ Create new workload record OR
   └─ Update existing record with new workload_count

3️⃣ CREATE ASSIGNMENT (POST)
   └─ Create new assignment record
   └─ All data fields logged
```

---

## 🎯 Debugging Checklist

When something goes wrong, follow this:

### ✅ Is authentication working?
Look for 401 status code:
```
Status Code: 401
```
If yes → Check username/password in .env

### ✅ Are field names correct?
Look for 400 status code with message like:
```
"message": "Field 'xyz' is not a valid field"
```
If yes → Field name doesn't match ServiceNow column name

### ✅ Are values being sent?
Look at request body:
```
"workload_count": 3  ✅ (number, not empty)
"assigned_at": "2025-11-07T16:04:03.380492"  ✅ (ISO string)
"status": "OPEN"  ✅ (value)
```

### ✅ Are values being saved in ServiceNow?
Look at response body:
```
"result": {
  "workload_count": "3",  ✅ (value present)
  "assigned_at": "2025-11-07 16:04:03",  ✅ (value present)
}
```

If values empty in response → Check ServiceNow:
- ACLs (Access Control Lists)
- Business rules that clear fields
- UI policies that might block updates

---

## 💡 Example: Debugging Empty Values

### Problem: Record created but workload_count is empty

### Check 1: Request Body
```json
{
  "workload_count": 3  ✅ Sent correctly
}
```

### Check 2: Response Body
```json
{
  "result": {
    "workload_count": ""  ❌ Empty in response!
  }
}
```

### Possible Causes:
1. ❌ ServiceNow ACL prevents setting this field
2. ❌ Business rule clears the field on insert
3. ❌ Field has validation rule
4. ❌ Field type mismatch (e.g., sending number to text field)

### Solution:
1. Check ServiceNow ACLs for the table
2. Check Business Rules for the table
3. Verify field data types match your values
4. Test with curl/Postman as admin

---

## 🚀 Test with Curl (Direct API Test)

If you see data going in but not saving, test directly:

```bash
curl -X PUT \
  https://dev213430.service-now.com/api/now/table/u_workload_tracking/a44d3e79838932104dc295d0deaad3f2 \
  -H "Content-Type: application/json" \
  -H "Accept: application/json" \
  -u username:password \
  -d '{
    "workload_count": 5,
    "status": "OPEN",
    "assigned_at": "2025-11-07T16:04:03Z"
  }'
```

If this works → Issue is in your Python code
If this fails → Issue is with ServiceNow (ACLs, business rules, etc.)

---

## 📝 Log File Suggestions

To save logs to file for later analysis:

```bash
streamlit run app.py 2>&1 | tee debug.log
```

This creates `debug.log` with all console output.

---

## ✨ Summary

You now have complete visibility into:
✅ Every request sent to ServiceNow
✅ Request method, URL, headers, body
✅ Every response from ServiceNow
✅ Response status code and body
✅ Exact field names and values

Use this to diagnose:
✅ Authentication issues
✅ Field name mismatches
✅ Data type problems
✅ Empty value issues
✅ ServiceNow ACL/business rule blocks

---

**Next Step:**
1. Restart the app
2. Try assigning a ticket
3. Look for the logging output
4. Share the logs if there are issues

This will help us identify exactly what's going wrong! 🔍

