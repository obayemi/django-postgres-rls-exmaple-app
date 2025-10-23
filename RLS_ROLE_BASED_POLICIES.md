# Role-Based RLS Policies

## Overview

This document describes the role-based Row-Level Security (RLS) implementation. Unlike traditional RLS where staff/superuser bypass is handled within each policy, this implementation uses **explicit role-based policies** where each role (user, staff, superuser) has its own dedicated policies.

## Key Principle

**Access is granted based on the active role, not user attributes.**

- When role = `'user'` → User role policies apply
- When role = `'staff'` → Staff role policies apply
- When role = `'superuser'` → Superuser role policies apply

No role checks user database attributes (`is_staff`, `is_superuser`). Everything is determined by the session variable `app.current_user_role`.

## Architecture

### Session Variables

Two session variables control RLS:

```sql
-- User's UUID
app.current_user_id = '550e8400-e29b-41d4-a716-446655440000'

-- Active role (set via JWT + X-User-Role header)
app.current_user_role = 'user' | 'staff' | 'superuser'
```

### Helper Functions

#### Role Checking Functions

```sql
-- Check if current role is 'user'
SELECT is_role_user();  -- Returns: true/false

-- Check if current role is 'staff'
SELECT is_role_staff();  -- Returns: true/false

-- Check if current role is 'superuser'
SELECT is_role_superuser();  -- Returns: true/false

-- Check if current role is 'staff' or 'superuser'
SELECT is_role_staff_or_superuser();  -- Returns: true/false

-- Get current role
SELECT get_current_user_role();  -- Returns: 'user', 'staff', or 'superuser'
```

#### Other Helper Functions

```sql
-- Get current user ID
SELECT get_current_user_id();  -- Returns: UUID

-- Check if user has access to a building (via user_buildings table)
SELECT has_building_access('building-uuid'::uuid);  -- Returns: true/false
```

**Important:** `has_building_access()` ONLY checks the `user_buildings` table. It does NOT bypass for staff/superuser. Role-based bypass is handled by the policies themselves.

## Policy Structure

Each table has **3 sets of policies** - one per role:

### Pattern

```sql
-- Superuser role - full access
CREATE POLICY table_role_superuser ON table_name
    FOR ALL
    USING (is_role_superuser())
    WITH CHECK (is_role_superuser());

-- Staff role - full access
CREATE POLICY table_role_staff ON table_name
    FOR ALL
    USING (is_role_staff())
    WITH CHECK (is_role_staff());

-- User role - restricted access
CREATE POLICY table_role_user_select ON table_name
    FOR SELECT
    USING (is_role_user() AND <access_conditions>);

CREATE POLICY table_role_user_insert ON table_name
    FOR INSERT
    WITH CHECK (is_role_user() AND <access_conditions>);

-- ... etc
```

## Table Policies

### Users Table

#### Superuser Role
```sql
users_role_superuser (ALL operations)
  USING: is_role_superuser()
  WITH CHECK: is_role_superuser()
```

#### Staff Role
```sql
users_role_staff (ALL operations)
  USING: is_role_staff()
  WITH CHECK: is_role_staff()
```

#### User Role
```sql
users_role_user_select (SELECT)
  USING: is_role_user() AND id = get_current_user_id()

users_role_user_update (UPDATE)
  USING: is_role_user() AND id = get_current_user_id()
  WITH CHECK: is_role_user() AND id = get_current_user_id()
```

**Access Summary:**
- **superuser:** Full access to all users
- **staff:** Full access to all users
- **user:** Can only view and update their own profile

---

### Buildings Table

#### Superuser Role
```sql
buildings_role_superuser (ALL operations)
  USING: is_role_superuser()
  WITH CHECK: is_role_superuser()
```

#### Staff Role
```sql
buildings_role_staff (ALL operations)
  USING: is_role_staff()
  WITH CHECK: is_role_staff()
```

#### User Role
```sql
buildings_role_user_select (SELECT)
  USING: is_role_user() AND EXISTS(
      SELECT 1 FROM user_buildings
      WHERE user_id = get_current_user_id()
      AND building_id = buildings.id
  )
```

**Access Summary:**
- **superuser:** Full access to all buildings
- **staff:** Full access to all buildings
- **user:** Can only view buildings they're associated with (via `user_buildings`)

---

### Devices Table

#### Superuser Role
```sql
devices_role_superuser (ALL operations)
  USING: is_role_superuser()
  WITH CHECK: is_role_superuser()
```

#### Staff Role
```sql
devices_role_staff (ALL operations)
  USING: is_role_staff()
  WITH CHECK: is_role_staff()
```

#### User Role
```sql
devices_role_user_select (SELECT)
  USING: is_role_user() AND has_building_access(building_id)

devices_role_user_insert (INSERT)
  WITH CHECK: is_role_user() AND has_building_access(building_id)

devices_role_user_update (UPDATE)
  USING: is_role_user() AND has_building_access(building_id)
  WITH CHECK: is_role_user() AND has_building_access(building_id)

devices_role_user_delete (DELETE)
  USING: is_role_user() AND has_building_access(building_id)
```

**Access Summary:**
- **superuser:** Full access to all devices
- **staff:** Full access to all devices
- **user:** Full CRUD access to devices in buildings they have access to

---

### UserBuildings Table

#### Superuser Role
```sql
user_buildings_role_superuser (ALL operations)
  USING: is_role_superuser()
  WITH CHECK: is_role_superuser()
```

#### Staff Role
```sql
user_buildings_role_staff (ALL operations)
  USING: is_role_staff()
  WITH CHECK: is_role_staff()
```

#### User Role
```sql
user_buildings_role_user_select (SELECT)
  USING: is_role_user() AND user_id = get_current_user_id()
```

**Access Summary:**
- **superuser:** Full access to all associations
- **staff:** Full access to all associations
- **user:** Can only view their own building associations (read-only)

---

## Access Matrix

| Table | Operation | user | staff | superuser |
|-------|-----------|------|-------|-----------|
| **users** | SELECT | Own only | All | All |
| **users** | INSERT | ❌ | ✅ | ✅ |
| **users** | UPDATE | Own only | All | All |
| **users** | DELETE | ❌ | ✅ | ✅ |
| **buildings** | SELECT | Associated | All | All |
| **buildings** | INSERT | ❌ | ✅ | ✅ |
| **buildings** | UPDATE | ❌ | ✅ | ✅ |
| **buildings** | DELETE | ❌ | ✅ | ✅ |
| **devices** | SELECT | In buildings | All | All |
| **devices** | INSERT | In buildings | All | All |
| **devices** | UPDATE | In buildings | All | All |
| **devices** | DELETE | In buildings | All | All |
| **user_buildings** | SELECT | Own only | All | All |
| **user_buildings** | INSERT | ❌ | ✅ | ✅ |
| **user_buildings** | UPDATE | ❌ | ✅ | ✅ |
| **user_buildings** | DELETE | ❌ | ✅ | ✅ |

## How It Works

### Example 1: User Accessing Buildings

```python
# User makes request with role='user'
GET /api/buildings/
Authorization: Bearer <token>
X-User-Role: user
```

**Flow:**
1. Middleware sets: `app.current_user_role = 'user'`
2. Django query: `Building.objects.all()`
3. PostgreSQL evaluates policies:
   - `buildings_role_superuser`: SKIP (is_role_superuser() = false)
   - `buildings_role_staff`: SKIP (is_role_staff() = false)
   - `buildings_role_user_select`: **APPLY** (is_role_user() = true)
4. Policy filters: Only buildings where user has `user_buildings` association
5. User receives filtered results

### Example 2: Staff Accessing Buildings

```python
# Same user, different role
GET /api/buildings/
Authorization: Bearer <token>
X-User-Role: staff
```

**Flow:**
1. Middleware sets: `app.current_user_role = 'staff'`
2. Django query: `Building.objects.all()`
3. PostgreSQL evaluates policies:
   - `buildings_role_superuser`: SKIP (is_role_superuser() = false)
   - `buildings_role_staff`: **APPLY** (is_role_staff() = true)
4. Policy allows ALL buildings (no WHERE clause)
5. User receives all buildings

### Example 3: User Creating Device

```python
# User tries to create device in building they have access to
POST /api/devices/
{
  "name": "Sensor 1",
  "building": "accessible-building-uuid"
}
```

**Flow:**
1. Middleware sets: `app.current_user_role = 'user'`
2. Django attempts INSERT
3. PostgreSQL evaluates INSERT policies:
   - `devices_role_superuser`: SKIP
   - `devices_role_staff`: SKIP
   - `devices_role_user_insert`: **APPLY**
4. Policy checks: `has_building_access(building_id)`
5. Function queries `user_buildings` table
6. If association exists → INSERT succeeds
7. If no association → INSERT fails (permission denied)

## Benefits of Role-Based Policies

### 1. Clear Separation of Concerns

Each role has explicit policies. No mixed logic like "if staff then bypass else check".

**Old approach:**
```sql
-- Mixed logic in one policy
CREATE POLICY devices_all ON devices
    USING (
        is_staff_or_superuser()  -- Bypass check
        OR has_building_access(building_id)  -- Regular check
    );
```

**New approach:**
```sql
-- Separate policies per role
CREATE POLICY devices_role_staff ON devices
    USING (is_role_staff());

CREATE POLICY devices_role_user_select ON devices
    USING (is_role_user() AND has_building_access(building_id));
```

### 2. Easier to Audit

You can see exactly what each role can do by looking at its policies:

```bash
# View all policies for a role
SELECT policyname, cmd, qual, with_check
FROM pg_policies
WHERE tablename = 'devices'
AND policyname LIKE '%_role_user_%';
```

### 3. Role-Based Testing

Test each role independently:

```sql
-- Test as user
SELECT set_config('app.current_user_role', 'user', true);
SELECT * FROM buildings;  -- Should see only associated

-- Test as staff
SELECT set_config('app.current_user_role', 'staff', true);
SELECT * FROM buildings;  -- Should see all
```

### 4. Granular Control

Easy to add role-specific restrictions:

```sql
-- Example: Add read-only 'viewer' role
CREATE POLICY buildings_role_viewer ON buildings
    FOR SELECT
    USING (get_current_user_role() = 'viewer');
```

### 5. No Database Queries for Role Checks

Old approach queried `users` table:
```sql
SELECT is_staff FROM users WHERE id = current_user_id;
```

New approach uses session variable (instant):
```sql
SELECT get_current_user_role();  -- Returns 'user' from session
```

## Performance Considerations

### Policy Evaluation Order

PostgreSQL evaluates policies with OR logic:
```
Policy1 OR Policy2 OR Policy3 OR ...
```

If ANY policy allows access, the row is visible.

**Optimization:**
- Superuser/staff policies evaluate first (simple boolean check)
- If role is staff → First policy matches, evaluation stops
- No need to evaluate user role policies

### Index Usage

User role policies rely on these indexes:

```sql
-- Created automatically by Django
CREATE INDEX user_buildings_user_id_idx ON user_buildings(user_id);
CREATE INDEX user_buildings_building_id_idx ON user_buildings(building_id);
CREATE INDEX devices_building_id_idx ON devices(building_id);
```

Ensure these exist for optimal performance.

## Migration Path

The role-based policies are implemented in migration `0004_rls_role_based_policies.py`:

### What It Does

1. **Drops old policies** (staff_all, user_select patterns)
2. **Creates role check functions** (is_role_user, is_role_staff, etc.)
3. **Creates new role-based policies** (table_role_user, table_role_staff, etc.)
4. **Updates has_building_access** to remove staff bypass

### Apply Migration

```bash
uv run python manage.py migrate buildings 0004_rls_role_based_policies
```

### Rollback

```bash
uv run python manage.py migrate buildings 0003_update_rls_for_roles
```

This restores the old policy structure where staff bypass was in each policy.

## Testing Role-Based Policies

### PostgreSQL Direct Testing

```sql
-- Setup test session
SELECT set_config('app.current_user_id', 'test-user-uuid', true);

-- Test 1: As user (should see limited data)
SELECT set_config('app.current_user_role', 'user', true);
SELECT COUNT(*) FROM buildings;  -- Returns count of associated buildings

-- Test 2: As staff (should see all data)
SELECT set_config('app.current_user_role', 'staff', true);
SELECT COUNT(*) FROM buildings;  -- Returns count of all buildings

-- Test 3: Verify policy application
SELECT * FROM pg_policies WHERE tablename = 'buildings';

-- Test 4: Check which policies are active
SELECT
    schemaname,
    tablename,
    policyname,
    CASE
        WHEN qual LIKE '%is_role_user()%' THEN 'user'
        WHEN qual LIKE '%is_role_staff()%' THEN 'staff'
        WHEN qual LIKE '%is_role_superuser()%' THEN 'superuser'
    END as role
FROM pg_policies
WHERE tablename = 'devices'
ORDER BY role, cmd;
```

### API Testing

```bash
# Login as staff
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"staff@test.com","password":"test"}' \
  | jq -r '.access')

# Test 1: Default role (staff)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.count'

# Test 2: Switch to user role
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user" \
  | jq '.count'

# Test 3: Try unauthorized operation as user
curl -X POST http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user" \
  -H "Content-Type: application/json" \
  -d '{"name":"Test Building"}' \
  # Should fail - no policy allows user role INSERT
```

## Troubleshooting

### Issue: Staff user seeing limited data

**Check role:**
```sql
SELECT current_setting('app.current_user_role', true);
```

**Expected:** `'staff'`
**If showing:** `'user'` - Check middleware logic or X-User-Role header

### Issue: User can't see any buildings

**Check associations:**
```sql
SELECT * FROM user_buildings
WHERE user_id = 'user-uuid-here';
```

**Expected:** At least one row
**If empty:** User has no building access (by design)

### Issue: Policies not applying

**Check RLS is enabled:**
```sql
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE tablename IN ('users', 'buildings', 'devices', 'user_buildings');
```

**Expected:** `rowsecurity = true` for all tables

### Issue: Getting permission denied errors

**Check policy existence:**
```sql
SELECT policyname, cmd
FROM pg_policies
WHERE tablename = 'buildings'
ORDER BY policyname;
```

**Expected:** Should see role-based policies (table_role_*)

## Best Practices

1. **Always Set Role in Middleware**
   - Never rely on default fallbacks
   - Explicitly set role from JWT

2. **Test Each Role**
   - Create test cases for user, staff, superuser
   - Verify isolation between roles

3. **Monitor Query Performance**
   - Use `EXPLAIN ANALYZE` for slow queries
   - Ensure indexes exist on FK relationships

4. **Document Role Permissions**
   - Keep access matrix updated
   - Document any custom role logic

5. **Use Role Functions**
   - Don't check role string directly
   - Use `is_role_user()`, `is_role_staff()`, etc.

## Summary

Role-based RLS policies provide:

✅ **Clear separation** - Each role has explicit policies
✅ **No user table queries** - Role checks use session variables
✅ **Easy auditing** - See exactly what each role can do
✅ **Better testing** - Test roles independently
✅ **Performance** - Simple boolean checks, no table lookups
✅ **Flexibility** - Easy to add new roles or modify permissions

The role is determined by:
1. JWT token (`allowed_roles`, `default_role`)
2. HTTP header (`X-User-Role`)
3. Middleware validation
4. PostgreSQL session variable (`app.current_user_role`)

All access control is **database-enforced** via role-specific policies.
