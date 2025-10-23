# RLS Quick Reference Guide

## What is RLS?

Row-Level Security (RLS) automatically filters database rows based on the current user's permissions. Users only see data they're allowed to access.

## Access Summary

### Regular Users Can:
- ✅ View their own user profile
- ✅ Update their own user profile
- ✅ View buildings they're associated with (via `user_buildings`)
- ✅ View devices in accessible buildings
- ✅ Create/update/delete devices in accessible buildings
- ✅ View their building associations

### Regular Users Cannot:
- ❌ View other users
- ❌ Create/delete users
- ❌ Create/update/delete buildings
- ❌ View buildings they're not associated with
- ❌ View/modify devices in inaccessible buildings
- ❌ Create/modify their building associations

### Staff/Superusers Can:
- ✅ Do everything (RLS bypassed)

## Key Files

```
buildings/migrations/0002_setup_rls.py  # RLS policies definition
config/middleware.py                     # Sets current user in DB session
config/settings.py                       # Middleware configuration
```

## How to Check Access

### In Python/Django Shell

```python
from django.contrib.auth import get_user_model
from buildings.models import Building

User = get_user_model()

# Get a regular user
user = User.objects.get(email='user@example.com')

# Simulate request (RLS middleware sets user in session)
# In view: buildings = Building.objects.all()
# User will only see buildings they have access to
```

### In PostgreSQL

```sql
-- Set the current user context
SELECT set_config('app.current_user_id', 'user-uuid-here', true);

-- Now queries are filtered by RLS
SELECT * FROM buildings;  -- Only accessible buildings

-- Check if user has access to a building
SELECT has_building_access('building-uuid-here'::uuid);

-- Check if current user is staff
SELECT is_staff_or_superuser();
```

## Common Scenarios

### Scenario 1: User Tries to Access All Buildings

**Request:**
```bash
GET /api/buildings/
Authorization: Bearer <user-jwt-token>
```

**What Happens:**
1. Middleware sets `app.current_user_id = user's UUID`
2. Django query: `Building.objects.all()`
3. PostgreSQL adds RLS filter:
   ```sql
   WHERE EXISTS(
       SELECT 1 FROM user_buildings
       WHERE user_id = current_user_id
       AND building_id = buildings.id
   )
   ```
4. User receives only their buildings

### Scenario 2: Staff User Accesses All Buildings

**Request:**
```bash
GET /api/buildings/
Authorization: Bearer <staff-jwt-token>
```

**What Happens:**
1. Middleware sets `app.current_user_id = staff UUID`
2. Django query: `Building.objects.all()`
3. PostgreSQL checks: `is_staff_or_superuser() = true`
4. RLS policy allows all rows
5. Staff receives all buildings

### Scenario 3: User Tries to Create Device in Inaccessible Building

**Request:**
```bash
POST /api/devices/
{
    "name": "Sensor 1",
    "building": "inaccessible-building-uuid"
}
```

**What Happens:**
1. Middleware sets user context
2. Django tries to create device
3. RLS policy checks: `has_building_access(building_uuid)`
4. Returns `false` (user not in `user_buildings`)
5. **PostgreSQL rejects the INSERT**
6. User receives error

## Granting Access to Buildings

Only staff can grant building access:

```python
from buildings.models import UserBuilding

# Staff user creates association
UserBuilding.objects.create(
    user=regular_user,
    building=building,
    role='viewer'  # or 'admin', 'manager', etc.
)

# Now regular_user can see this building and its devices
```

## Testing RLS

### Test Regular User Access

```bash
# 1. Create test user and building
# 2. Login as regular user
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"test123"}' \
  | jq -r '.access')

# 3. Try to access buildings
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN"

# Expected: Empty list or only associated buildings
```

### Test Staff Access

```bash
# 1. Login as staff user
STAFF_TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@test.com","password":"admin123"}' \
  | jq -r '.access')

# 2. Access buildings
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $STAFF_TOKEN"

# Expected: All buildings
```

## Troubleshooting

### "I can't see any buildings!"

**Checks:**
1. Do you have `user_buildings` associations?
   ```sql
   SELECT * FROM user_buildings WHERE user_id = 'your-uuid';
   ```
2. Is RLS middleware enabled in settings?
3. Are you authenticated?

### "Staff user can't see all buildings!"

**Checks:**
1. Is `is_staff` or `is_superuser` set to `true`?
   ```sql
   SELECT is_staff, is_superuser FROM users WHERE id = 'staff-uuid';
   ```
2. Is session variable being set correctly?

### "Getting permission errors"

**Possible causes:**
1. RLS functions not created properly
2. Database user lacks EXECUTE permission on functions
3. Migration not fully applied

**Fix:**
```bash
# Rerun migration
uv run python manage.py migrate buildings 0001_initial
uv run python manage.py migrate buildings 0002_setup_rls
```

## Performance Tips

1. **Keep user_buildings table indexed** (Django does this automatically)
2. **Use select_related()** for devices:
   ```python
   Device.objects.select_related('building').all()
   ```
3. **Monitor slow queries** in PostgreSQL logs
4. **Limit associations per user** (don't give users access to thousands of buildings)

## Security Notes

- RLS is enforced **at the database level** - even raw SQL queries are filtered
- Session variables are **transaction-scoped** - no leakage between requests
- Staff accounts **bypass RLS** - be careful who gets staff access
- RLS works with **Django admin** interface too
- Direct database connections **require manually setting session variables**

## Cheat Sheet

| Action | Regular User | Staff |
|--------|-------------|-------|
| View own profile | ✅ | ✅ |
| View other users | ❌ | ✅ |
| Update own profile | ✅ | ✅ |
| Create buildings | ❌ | ✅ |
| View accessible buildings | ✅ | ✅ (all) |
| Create devices in accessible buildings | ✅ | ✅ (all) |
| View building associations | ✅ (own) | ✅ (all) |
| Create building associations | ❌ | ✅ |
