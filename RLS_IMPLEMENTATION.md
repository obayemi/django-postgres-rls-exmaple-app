# PostgreSQL Row-Level Security (RLS) Implementation

This document describes the PostgreSQL Row-Level Security implementation for this Django application.

## Overview

Row-Level Security (RLS) is a PostgreSQL feature that restricts which rows can be accessed or modified by database users. In this application, RLS ensures that regular users can only access resources associated with buildings they have permissions for.

## Architecture

### Components

1. **Migration** (`buildings/migrations/0002_setup_rls.py`)
   - Enables RLS on all tables
   - Creates helper functions
   - Defines security policies

2. **Middleware** (`config/middleware.py`)
   - Sets the current user ID in PostgreSQL session
   - Executes before each request

3. **Session Variable** (`app.current_user_id`)
   - Stores the authenticated user's UUID
   - Used by RLS policies to determine access

## Access Rules

### Users Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All users | ✓ | All users | All users |
| **Regular User** | Own record only | ✗ | Own record only | ✗ |

**Policies:**
- `users_staff_all`: Staff/superusers have full access
- `users_see_self`: Users can view their own record
- `users_update_self`: Users can update their own record

### Buildings Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All buildings | ✓ | All buildings | All buildings |
| **Regular User** | Associated buildings only | ✗ | ✗ | ✗ |

**Policies:**
- `buildings_staff_all`: Staff/superusers have full access
- `buildings_user_select`: Users see only buildings linked via `user_buildings` table

**Access Rule:**
```sql
User can see building IF EXISTS(
    SELECT 1 FROM user_buildings
    WHERE user_id = current_user_id
    AND building_id = buildings.id
)
```

### Devices Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All devices | ✓ | All devices | All devices |
| **Regular User** | Devices in accessible buildings | Devices in accessible buildings | Devices in accessible buildings | Devices in accessible buildings |

**Policies:**
- `devices_staff_all`: Staff/superusers have full access
- `devices_user_select`: Users see devices in accessible buildings
- `devices_user_insert`: Users can add devices to accessible buildings
- `devices_user_update`: Users can update devices in accessible buildings
- `devices_user_delete`: Users can delete devices from accessible buildings

**Access Rule:**
```sql
User can access device IF has_building_access(device.building_id)
```

### UserBuilding Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All associations | ✓ | All associations | All associations |
| **Regular User** | Own associations only | ✗ | ✗ | ✗ |

**Policies:**
- `user_buildings_staff_all`: Staff/superusers have full access
- `user_buildings_user_select`: Users see only their own building associations

**Note:** Only staff can create/modify building associations. Regular users have read-only access to their associations.

## Helper Functions

### `is_staff_or_superuser()`
Returns `TRUE` if the current user (from session) is staff or superuser.

```sql
SELECT is_staff_or_superuser();
```

### `get_current_user_id()`
Returns the current user's UUID from the session variable.

```sql
SELECT get_current_user_id();
```

### `has_building_access(building_uuid)`
Returns `TRUE` if the current user has access to the specified building.

```sql
SELECT has_building_access('550e8400-e29b-41d4-a716-446655440000'::uuid);
```

## How It Works

### Request Flow

1. **User makes API request** with JWT token
2. **Django authentication** validates token and sets `request.user`
3. **RLS Middleware** executes:
   ```python
   cursor.execute(
       "SELECT set_config('app.current_user_id', %s, true)",
       [user_id]
   )
   ```
4. **PostgreSQL session** now has `app.current_user_id` set
5. **Database queries** are automatically filtered by RLS policies
6. **User receives** only data they have permission to see

### Example: User Accessing Buildings

```python
# User makes request: GET /api/buildings/

# Middleware sets session variable:
# app.current_user_id = 'user-uuid-here'

# Django ORM query:
buildings = Building.objects.all()

# PostgreSQL applies RLS policy:
# SELECT * FROM buildings
# WHERE EXISTS(
#     SELECT 1 FROM user_buildings
#     WHERE user_id = 'user-uuid-here'::uuid
#     AND building_id = buildings.id
# )

# User only receives buildings they have access to
```

## Security Considerations

### 1. Staff/Superuser Bypass
Staff and superuser accounts bypass RLS for regular users. This is by design to allow administrative functions.

### 2. Database-Level Enforcement
RLS policies are enforced at the **database level**, meaning:
- They apply to **all** database queries
- They work even if Django code has bugs
- They protect against SQL injection
- They apply to direct database access

### 3. Session Variable Scope
The session variable `app.current_user_id` is set with `LOCAL` scope (third parameter `true` in `set_config`), meaning:
- It only affects the current transaction
- It's automatically cleared when the transaction ends
- It doesn't leak between requests

### 4. Unauthenticated Requests
For unauthenticated requests:
- Middleware sets `app.current_user_id` to empty string
- `get_current_user_id()` returns `00000000-0000-0000-0000-000000000000`
- RLS policies deny access (no user has this UUID)

## Testing RLS

### Test as Staff User

```bash
# Login as staff
curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@example.com","password":"password"}'

# Access all buildings (should work)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer <token>"
```

### Test as Regular User

```bash
# Login as regular user
curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}'

# Access buildings (should only see associated buildings)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer <token>"
```

### Verify RLS Directly in PostgreSQL

```sql
-- Set user context
SELECT set_config('app.current_user_id', 'user-uuid', true);

-- Check what user can see
SELECT * FROM buildings;  -- Should only show accessible buildings

-- Check if user has access to specific building
SELECT has_building_access('building-uuid'::uuid);
```

## Migration Management

### Apply RLS

```bash
uv run python manage.py migrate
```

### Rollback RLS

```bash
uv run python manage.py migrate buildings 0001_initial
```

This will:
- Drop all RLS policies
- Drop helper functions
- Disable RLS on all tables

## Performance Considerations

### Index Requirements

The RLS policies rely on foreign key relationships. Ensure these indexes exist:

```sql
-- Automatically created by Django:
CREATE INDEX user_buildings_user_id_idx ON user_buildings(user_id);
CREATE INDEX user_buildings_building_id_idx ON user_buildings(building_id);
CREATE INDEX devices_building_id_idx ON devices(building_id);
```

### Query Performance

RLS policies add WHERE clauses to queries. For optimal performance:

1. **Use select_related/prefetch_related** in Django ORM
2. **Keep user_buildings table small** per user
3. **Monitor slow queries** with PostgreSQL's slow query log

### SECURITY DEFINER Functions

Helper functions use `SECURITY DEFINER` to ensure:
- They run with privileges of the function owner
- They can access all tables regardless of RLS
- They safely check permissions without exposing data

## Troubleshooting

### Issue: "No rows returned" when there should be data

**Check:**
1. Is middleware enabled in `settings.MIDDLEWARE`?
2. Is user authenticated?
3. Does user have `user_buildings` associations?
4. Is RLS migration applied?

```sql
-- Verify RLS is enabled
SELECT schemaname, tablename, rowsecurity
FROM pg_tables
WHERE tablename IN ('users', 'buildings', 'devices', 'user_buildings');

-- Verify policies exist
SELECT * FROM pg_policies
WHERE tablename IN ('users', 'buildings', 'devices', 'user_buildings');
```

### Issue: "Permission denied" errors

**Check:**
1. Are functions created with `SECURITY DEFINER`?
2. Does database user have EXECUTE permission on functions?

```sql
-- Grant execute permissions if needed
GRANT EXECUTE ON FUNCTION is_staff_or_superuser() TO PUBLIC;
GRANT EXECUTE ON FUNCTION get_current_user_id() TO PUBLIC;
GRANT EXECUTE ON FUNCTION has_building_access(UUID) TO PUBLIC;
```

### Issue: Staff users seeing limited data

**Check:**
1. Verify user's `is_staff` or `is_superuser` flag in database
2. Check if session variable is being set correctly

```python
# In Django shell
from django.contrib.auth import get_user_model
User = get_user_model()

user = User.objects.get(email='admin@example.com')
print(f"is_staff: {user.is_staff}")
print(f"is_superuser: {user.is_superuser}")
```

## Best Practices

1. **Always test RLS policies** after deployment
2. **Monitor query performance** to ensure policies are efficient
3. **Keep helper functions simple** to avoid performance overhead
4. **Document any policy changes** in migration files
5. **Use transactions** to ensure session variables are properly scoped
6. **Test with multiple user roles** to verify access restrictions

## Additional Resources

- [PostgreSQL RLS Documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [Django Database Functions](https://docs.djangoproject.com/en/stable/ref/models/database-functions/)
- [PostgreSQL set_config](https://www.postgresql.org/docs/current/functions-admin.html#FUNCTIONS-ADMIN-SET)
