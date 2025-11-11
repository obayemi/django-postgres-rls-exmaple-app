# PostgreSQL Row-Level Security (RLS) Implementation

This document describes the PostgreSQL Row-Level Security implementation for this Django application using the **django-postgres-rls** library.

## Overview

Row-Level Security (RLS) is a PostgreSQL feature that restricts which rows can be accessed or modified by database users. This application uses the [django-postgres-rls](https://github.com/obayemi/django-postgres-rls) library to implement RLS with role-based access control.

## Architecture

### Components

1. **django-postgres-rls Library**
   - Provides `PostgresRLSMiddleware` for automatic role switching
   - Offers `RLSModel` mixin for declarative policy definition
   - Handles session variables and role management
   - Generates migration operations automatically

2. **Middleware** (`config/middleware.py`)
   - `JWTClaimsMiddleware` - Parses JWT token and extracts claims
   - `RoleManagementMiddleware` - Determines user role from claims and headers
   - `ProjectRLSMiddleware` - Switches PostgreSQL roles using django-postgres-rls

3. **Models** (`accounts/models.py` and `buildings/models.py`)
   - Inherit from `RLSModel` mixin
   - Define RLS policies declaratively using `rls_policies` Meta attribute
   - Use `CurrentUserId()` expression for type-safe session variable access

4. **Session Variables**
   - `app.current_user_id` - Stores authenticated user's UUID
   - Set automatically by the middleware
   - Used by RLS policies to determine access

5. **PostgreSQL Roles**
   - `app_user` - Regular users with limited access
   - `app_staff` - Staff users with elevated access
   - `app_superuser` - Superusers with full access
   - Automatically created on migrate (requires `django_postgres_rls` in `INSTALLED_APPS`)

## Access Rules

### Users Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All users | ✓ | All users | All users |
| **Regular User** | Own record only | ✗ | Own record only | ✗ |

**Policies (Declarative):**
```python
rls_policies = [
    RlsPolicy(
        role_name='app_superuser',
        command=PolicyCommand.ALL,
        using='true',
    ),
    RlsPolicy(
        role_name='app_staff',
        command=PolicyCommand.ALL,
        using='true',
    ),
    RlsPolicy(
        role_name='app_user',
        command=PolicyCommand.SELECT,
        using=Q(id=CurrentUserId()),
    ),
    RlsPolicy(
        role_name='app_user',
        command=PolicyCommand.UPDATE,
        using=Q(id=CurrentUserId()),
        with_check=Q(id=CurrentUserId()),
    ),
]
```

### Buildings Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All buildings | ✓ | All buildings | All buildings |
| **Regular User** | Associated buildings only | ✗ | ✗ | ✗ |

**Access Rule:**
User can see building IF EXISTS(
    SELECT 1 FROM user_buildings
    WHERE user_id = current_user_id
    AND building_id = buildings.id
)

### Devices Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All devices | ✓ | All devices | All devices |
| **Regular User** | Devices in accessible buildings | Devices in accessible buildings | Devices in accessible buildings | Devices in accessible buildings |

**Access Rule:**
User can access device IF building is in accessible buildings via user_buildings table.

### UserBuilding Table

| Role | SELECT | INSERT | UPDATE | DELETE |
|------|--------|--------|--------|--------|
| **Staff/Superuser** | All associations | ✓ | All associations | All associations |
| **Regular User** | Own associations only | ✗ | ✗ | ✗ |

**Note:** Only staff can create/modify building associations. Regular users have read-only access to their associations.

## How It Works

### Request Flow

1. **User makes API request** with JWT token
2. **Django authentication** validates token and sets `request.user`
3. **JWTClaimsMiddleware** extracts JWT claims (default_role, allowed_roles, etc.)
4. **RoleManagementMiddleware** determines active role from claims and X-User-Role header
5. **ProjectRLSMiddleware** (from django-postgres-rls):
   - Maps application role to PostgreSQL role
   - Executes `SET LOCAL ROLE <pg_role>`
   - Sets `app.current_user_id` session variable
6. **PostgreSQL applies RLS policies** automatically to all queries
7. **Response generated** with filtered data
8. **Middleware resets role** with `RESET ROLE`

### Example: User Accessing Buildings

```python
# User makes request: GET /api/buildings/

# Middleware flow:
# 1. JWTClaimsMiddleware extracts: default_role='user', allowed_roles=['user']
# 2. RoleManagementMiddleware sets: request.user_role = 'user'
# 3. ProjectRLSMiddleware maps 'user' -> 'app_user'
# 4. Executes: SET LOCAL ROLE app_user
# 5. Sets: app.current_user_id = 'user-uuid-here'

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

## Configuration

### Settings (config/settings.py)

```python
# REQUIRED: Add django_postgres_rls to INSTALLED_APPS
# This registers signal handlers for automatic role creation
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    # ...
    'django_postgres_rls',  # Required for automatic role creation
    # ... other apps
]

# Database with ATOMIC_REQUESTS
DATABASES = {
    'default': {
        **config('DATABASE_URL', ...),
        'ATOMIC_REQUESTS': True,  # Required for django-postgres-rls
    }
}

# Django PostgreSQL RLS Configuration
POSTGRES_RLS_VALID_ROLES = frozenset([
    'app_user',
    'app_staff',
    'app_superuser',
])

POSTGRES_RLS_ROLE_MAPPING = {
    'user': 'app_user',
    'staff': 'app_staff',
    'superuser': 'app_superuser',
}

# Auto-create roles on migrate (recommended for development)
# Requires django_postgres_rls in INSTALLED_APPS to work
POSTGRES_RLS_AUTO_CREATE_ROLES = True
```

### Middleware Order

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    # JWT and RLS middlewares - must be after AuthenticationMiddleware
    'config.middleware.JWTClaimsMiddleware',      # 1. Parse JWT claims
    'config.middleware.RoleManagementMiddleware',  # 2. Determine role
    'config.middleware.ProjectRLSMiddleware',      # 3. Switch PostgreSQL roles
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

## Defining RLS Policies

### Using RLSModel Mixin

All models inherit from `RLSModel` and define policies declaratively:

```python
from django.db import models
from django.db.models import Q
from django_postgres_rls import RLSModel, RlsPolicy, PolicyCommand, CurrentUserId

class Building(RLSModel, models.Model):
    name = models.CharField(max_length=255)
    # ... other fields ...

    class Meta:
        db_table = 'buildings'

        # Declarative RLS policies
        rls_policies = [
            # Superusers have full access
            RlsPolicy(
                role_name='app_superuser',
                command=PolicyCommand.ALL,
                using='true',
            ),
            # Regular users can only see buildings they have access to
            RlsPolicy(
                role_name='app_user',
                command=PolicyCommand.SELECT,
                using="""EXISTS(
                    SELECT 1 FROM user_buildings
                    WHERE user_id = current_setting('app.current_user_id', false)::uuid
                    AND building_id = buildings.id
                )""",
            ),
        ]
```

### Policy Components

- **role_name**: PostgreSQL role (e.g., 'app_user', 'app_staff', 'app_superuser')
- **command**: Operation type (`PolicyCommand.SELECT`, `INSERT`, `UPDATE`, `DELETE`, `ALL`)
- **using**: USING clause (can be Q object or raw SQL)
- **with_check**: WITH CHECK clause for INSERT/UPDATE (optional)

### Using CurrentUserId() Expression

For simple user ID checks, use the `CurrentUserId()` expression:

```python
RlsPolicy(
    role_name='app_user',
    command=PolicyCommand.SELECT,
    using=Q(owner_id=CurrentUserId()),
)
```

This is type-safe and generates: `current_setting('app.current_user_id', false)::uuid`

### Complex Policies with Raw SQL

For complex policies involving subqueries:

```python
RlsPolicy(
    role_name='app_user',
    command=PolicyCommand.SELECT,
    using="""EXISTS(
        SELECT 1 FROM user_buildings
        WHERE user_id = current_setting('app.current_user_id', false)::uuid
        AND building_id = buildings.id
    )""",
)
```

## Migration Management

### Applying RLS

The `0003_rls_django_postgres_rls.py` migration uses django-postgres-rls utilities:

```python
from django_postgres_rls import generate_rls_migration_operations

def get_operations():
    from accounts.models import User
    from buildings.models import Building, Device, UserBuilding

    operations = []
    operations.extend(generate_rls_migration_operations(User))
    operations.extend(generate_rls_migration_operations(Building))
    operations.extend(generate_rls_migration_operations(Device))
    operations.extend(generate_rls_migration_operations(UserBuilding))

    return operations

class Migration(migrations.Migration):
    dependencies = [
        ("buildings", "0002_rls_setup"),
        ("accounts", "0001_initial"),
    ]
    operations = get_operations()
```

### Run Migrations

```bash
# Apply RLS policies
uv run python manage.py migrate

# Roles are automatically created if POSTGRES_RLS_AUTO_CREATE_ROLES = True
```

### Rollback RLS

```bash
# Rollback to previous migration
uv run python manage.py migrate buildings 0002_rls_setup
```

## Security Considerations

### 1. Role-Based Access Control

The library uses PostgreSQL's `SET LOCAL ROLE` to switch roles per request:
- Roles are validated against `POSTGRES_RLS_VALID_ROLES` whitelist
- Role changes are transaction-scoped (automatically cleaned up)
- Prevents SQL injection through role name validation

### 2. Database-Level Enforcement

RLS policies are enforced at the **database level**, meaning:
- They apply to **all** database queries
- They work even if Django code has bugs
- They protect against SQL injection
- They apply to direct database access

### 3. Session Variable Scope

The session variable `app.current_user_id` is set with `LOCAL` scope:
- Only affects the current transaction
- Automatically cleared when transaction ends
- Doesn't leak between requests

### 4. Unauthenticated Requests

For unauthenticated requests:
- Middleware sets user ID to `00000000-0000-0000-0000-000000000000`
- RLS policies deny access (no user has this UUID)

### 5. Automatic Transaction Management

The middleware automatically creates transactions when needed:
- No strict requirement for `ATOMIC_REQUESTS=True` (but recommended)
- Ensures `SET LOCAL ROLE` works correctly

### 6. Role Validation on Startup

The library validates configured roles exist in PostgreSQL on first request:
- Provides clear error messages if roles are missing
- Can be disabled for CI/CD with `POSTGRES_RLS_SKIP_ROLE_VALIDATION`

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

### Test Role Switching

```bash
# Staff user switching to 'user' role
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer <staff-token>" \
  -H "X-User-Role: user"
```

### Verify RLS Directly in PostgreSQL

```sql
-- Set user context
SELECT set_config('app.current_user_id', 'user-uuid', true);

-- Switch to app_user role
SET LOCAL ROLE app_user;

-- Check what user can see
SELECT * FROM buildings;  -- Should only show accessible buildings

-- Reset role
RESET ROLE;
```

## Configuration Validation

Run Django's system checks to validate your configuration:

```bash
uv run python manage.py check
```

This validates:
- PostgreSQL database backend is configured
- `ATOMIC_REQUESTS = True` is set
- Middleware ordering is correct
- Valid roles are properly configured

## Troubleshooting

### Issue: "Role does not exist" errors

**Solution:** Ensure roles are created. If `POSTGRES_RLS_AUTO_CREATE_ROLES = True`:

1. Verify `django_postgres_rls` is in `INSTALLED_APPS` (required for signal handlers)
2. Run migrations:

```bash
uv run python manage.py migrate
```

**Note:** Automatic role creation only works if `django_postgres_rls` is in `INSTALLED_APPS`. Without it, signal handlers won't be registered and roles won't be created automatically.

If manual role creation is needed:

```sql
CREATE ROLE app_user NOLOGIN;
CREATE ROLE app_staff NOLOGIN;
CREATE ROLE app_superuser NOLOGIN;

GRANT app_user TO your_db_user;
GRANT app_staff TO your_db_user;
GRANT app_superuser TO your_db_user;
```

### Issue: "No rows returned" when there should be data

**Check:**
1. Is middleware enabled in settings?
2. Is user authenticated?
3. Does user have `user_buildings` associations?
4. Run `python manage.py check` to validate configuration

### Issue: Configuration validation errors

Run system checks for detailed error messages:

```bash
uv run python manage.py check
```

## Benefits of django-postgres-rls

### Compared to Homebrew Solution

**Before (Homebrew):**
- ❌ Manual SQL migrations for policies
- ❌ No validation or type safety
- ❌ Hard to maintain and update policies
- ❌ No automatic role creation
- ❌ Manual session variable management

**After (django-postgres-rls):**
- ✅ Declarative policy definition in models
- ✅ Type-safe with `CurrentUserId()` and Q objects
- ✅ Automatic migration generation
- ✅ Automatic role creation on migrate
- ✅ Built-in validation and system checks
- ✅ Automatic transaction management
- ✅ Clean separation of concerns
- ✅ Well-tested and maintained library

## Additional Resources

- [django-postgres-rls GitHub](https://github.com/obayemi/django-postgres-rls)
- [django-postgres-rls README](../django-postgres-rls/README.md)
- [PostgreSQL RLS Documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [Django Middleware Documentation](https://docs.djangoproject.com/en/stable/topics/http/middleware/)
