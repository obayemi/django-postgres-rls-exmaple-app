# Middleware Architecture

## Overview

The application uses a three-middleware architecture for JWT parsing, role management, and PostgreSQL Row-Level Security (RLS). This separation of concerns provides a clean, maintainable approach to authentication and authorization.

## Middleware Chain

```
Request
  ↓
Django AuthenticationMiddleware (authenticates user)
  ↓
JWTClaimsMiddleware (parses JWT, adds claims to request)
  ↓
RoleManagementMiddleware (determines role, adds to request)
  ↓
PostgresRLSMiddleware (sets PostgreSQL session variables)
  ↓
View Processing
  ↓
Response
```

## The Three Middlewares

### 1. JWTClaimsMiddleware

**Purpose:** Parse JWT token and add claims to request object.

**Location:** `config.middleware.JWTClaimsMiddleware`

**When it runs:** After `AuthenticationMiddleware`

**What it does:**
1. Checks if user is authenticated
2. Extracts JWT token from `Authorization: Bearer <token>` header
3. Validates and decodes the token
4. Adds claims to `request.jwt_claims`

**Attributes added to request:**
```python
request.jwt_claims = {
    'default_role': 'staff',           # User's default role
    'allowed_roles': ['user', 'staff'], # Roles user can switch to
    'user_id': 'uuid-here',            # User's UUID
    'email': 'user@example.com',       # User's email
    'is_staff': True,                  # Staff status
    'is_superuser': False,             # Superuser status
}
```

**Example usage in views:**
```python
def my_view(request):
    jwt_claims = request.jwt_claims
    if jwt_claims:
        print(f"Allowed roles: {jwt_claims['allowed_roles']}")
        print(f"Default role: {jwt_claims['default_role']}")
```

---

### 2. RoleManagementMiddleware

**Purpose:** Determine active user role from JWT claims and HTTP headers.

**Location:** `config.middleware.RoleManagementMiddleware`

**When it runs:** After `JWTClaimsMiddleware`

**What it does:**
1. Reads `request.jwt_claims` (set by JWTClaimsMiddleware)
2. Reads `X-User-Role` header (if present)
3. Validates requested role against `allowed_roles`
4. Determines final role using priority logic
5. Adds role to `request.user_role`

**Role selection priority:**
1. **X-User-Role header** (if valid and in allowed_roles)
2. **JWT default_role**
3. **Fallback** based on user attributes (is_staff, is_superuser)

**Attributes added to request:**
```python
request.user_role = 'user'  # or 'staff' or 'superuser'
```

**Example usage in views:**
```python
def my_view(request):
    role = request.user_role
    if role == 'staff':
        # Show admin features
        pass
    elif role == 'user':
        # Show regular features
        pass
```

**Validation example:**
```python
# User has allowed_roles = ['user', 'staff']
# Header: X-User-Role: staff
# Result: request.user_role = 'staff' ✅

# User has allowed_roles = ['user']
# Header: X-User-Role: staff
# Result: request.user_role = 'user' (falls back to default_role)
# Warning logged ⚠️
```

---

### 3. PostgresRLSMiddleware

**Purpose:** Set PostgreSQL session variables for Row-Level Security policies.

**Location:** `config.middleware.PostgresRLSMiddleware`

**When it runs:** After `RoleManagementMiddleware`

**What it does:**
1. Reads `request.user_role` (set by RoleManagementMiddleware)
2. Sets PostgreSQL session variables:
   - `app.current_user_id` = User's UUID
   - `app.current_user_role` = Active role
3. These variables are used by RLS policies to filter data

**PostgreSQL session variables:**
```sql
-- Set by middleware
SELECT current_setting('app.current_user_id');    -- '550e8400-...'
SELECT current_setting('app.current_user_role');  -- 'user' | 'staff' | 'superuser'
```

**Example RLS policy usage:**
```sql
-- Policy uses session variables
CREATE POLICY buildings_role_user_select ON buildings
    FOR SELECT
    USING (
        get_current_user_role() = 'user' AND
        EXISTS(
            SELECT 1 FROM user_buildings
            WHERE user_id = get_current_user_id()
            AND building_id = buildings.id
        )
    );
```

---

## Request Flow Example

### Example 1: Staff user accessing as 'user' role

```http
GET /api/buildings/
Authorization: Bearer eyJ0eXAiOiJKV1Qi...
X-User-Role: user
```

**Flow:**

1. **AuthenticationMiddleware**
   - Authenticates user via JWT
   - Sets `request.user`

2. **JWTClaimsMiddleware**
   - Parses JWT token
   - Adds to request:
     ```python
     request.jwt_claims = {
         'default_role': 'staff',
         'allowed_roles': ['user', 'staff'],
         ...
     }
     ```

3. **RoleManagementMiddleware**
   - Reads `request.jwt_claims`
   - Reads header: `X-User-Role: user`
   - Validates: `'user' in ['user', 'staff']` ✅
   - Adds to request: `request.user_role = 'user'`

4. **PostgresRLSMiddleware**
   - Reads `request.user_role = 'user'`
   - Executes:
     ```sql
     SELECT set_config('app.current_user_id', 'user-uuid', true);
     SELECT set_config('app.current_user_role', 'user', true);
     ```

5. **View / Database Query**
   - Django ORM: `Building.objects.all()`
   - PostgreSQL applies RLS policies
   - Only returns buildings where user has associations
   - Returns filtered results

### Example 2: Regular user (no header)

```http
GET /api/buildings/
Authorization: Bearer eyJ0eXAiOiJKV1Qi...
```

**Flow:**

1. **AuthenticationMiddleware**
   - Sets `request.user`

2. **JWTClaimsMiddleware**
   - Adds:
     ```python
     request.jwt_claims = {
         'default_role': 'user',
         'allowed_roles': ['user'],
         ...
     }
     ```

3. **RoleManagementMiddleware**
   - No `X-User-Role` header
   - Uses default_role
   - Adds: `request.user_role = 'user'`

4. **PostgresRLSMiddleware**
   - Sets: `app.current_user_role = 'user'`

5. **View / Database Query**
   - RLS filters based on 'user' role
   - Returns limited results

---

## Middleware Configuration

### Settings (config/settings.py)

```python
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',

    # JWT and RLS middlewares - MUST be in this order
    'config.middleware.JWTClaimsMiddleware',      # 1. Parse JWT
    'config.middleware.RoleManagementMiddleware',  # 2. Determine role
    'config.middleware.PostgresRLSMiddleware',     # 3. Set DB session

    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

### Order is Critical

The middlewares MUST run in this order:

1. `JWTClaimsMiddleware` - Must run first to parse JWT
2. `RoleManagementMiddleware` - Depends on `request.jwt_claims`
3. `PostgresRLSMiddleware` - Depends on `request.user_role`

**Wrong order will cause:**
- AttributeError if RoleManagementMiddleware runs before JWTClaimsMiddleware
- Incorrect RLS if PostgresRLSMiddleware runs before role is determined

---

## Benefits of This Architecture

### 1. Separation of Concerns

Each middleware has a single responsibility:
- JWT parsing is separate from role logic
- Role management is separate from database operations
- Clear boundaries make code easier to understand

### 2. Reusability

Each middleware can be used independently:

```python
# Views can access JWT claims
def my_view(request):
    if request.jwt_claims:
        email = request.jwt_claims['email']

# Views can access user role
def another_view(request):
    if request.user_role == 'staff':
        # Staff-only logic
        pass
```

### 3. Testability

Test each middleware independently:

```python
# Test JWT parsing
def test_jwt_claims_middleware():
    request = MockRequest(headers={'Authorization': 'Bearer token'})
    middleware = JWTClaimsMiddleware()
    middleware.process_request(request)
    assert request.jwt_claims is not None

# Test role management
def test_role_management_middleware():
    request = MockRequest()
    request.jwt_claims = {'default_role': 'staff', 'allowed_roles': ['user', 'staff']}
    request.headers = {'X-User-Role': 'user'}
    middleware = RoleManagementMiddleware()
    middleware.process_request(request)
    assert request.user_role == 'user'
```

### 4. Flexibility

Easy to extend:

```python
# Add custom middleware that uses jwt_claims
class CustomMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if request.jwt_claims:
            # Do something with claims
            log_user_activity(request.jwt_claims['email'])
```

### 5. Debugging

Clear logging at each step:

```
DEBUG:config.middleware:JWT claims added to request: default_role=staff, allowed_roles=['user', 'staff']
DEBUG:config.middleware:User role set: user
DEBUG:config.middleware:RLS set: user_id=550e8400-..., role=user
```

---

## Debugging

### Check Request Attributes

```python
# In a view or middleware
def my_view(request):
    print(f"jwt_claims: {getattr(request, 'jwt_claims', None)}")
    print(f"user_role: {getattr(request, 'user_role', None)}")
```

### Check PostgreSQL Session

```sql
-- In psql or Django shell
SELECT current_setting('app.current_user_id', true);
SELECT current_setting('app.current_user_role', true);
```

### Enable Debug Logging

```python
# settings.py
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'config.middleware': {
            'handlers': ['console'],
            'level': 'DEBUG',
        },
    },
}
```

---

## Common Issues

### Issue: request.jwt_claims is None

**Cause:** JWT token not provided or invalid

**Check:**
1. Is `Authorization: Bearer <token>` header present?
2. Is token valid (not expired)?
3. Is JWTClaimsMiddleware enabled?

### Issue: request.user_role is wrong

**Cause:** Role management logic issue

**Check:**
1. Is RoleManagementMiddleware enabled?
2. Is it running after JWTClaimsMiddleware?
3. Check X-User-Role header value
4. Check allowed_roles in JWT

### Issue: RLS not filtering correctly

**Cause:** PostgreSQL session variables not set

**Check:**
1. Is PostgresRLSMiddleware enabled?
2. Is it running after RoleManagementMiddleware?
3. Query PostgreSQL session:
   ```sql
   SELECT current_setting('app.current_user_role', true);
   ```

---

## API Examples

### Get User's Current Role

```python
@api_view(['GET'])
def get_my_role(request):
    """Return current user's role and available roles."""
    return Response({
        'current_role': request.user_role,
        'jwt_claims': request.jwt_claims,
    })
```

### Require Specific Role

```python
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

def require_role(required_role):
    """Decorator to require specific role."""
    def decorator(view_func):
        def wrapper(request, *args, **kwargs):
            if request.user_role != required_role:
                return Response(
                    {'error': f'This endpoint requires {required_role} role'},
                    status=status.HTTP_403_FORBIDDEN
                )
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator

@api_view(['POST'])
@require_role('staff')
def create_building(request):
    """Only staff can create buildings."""
    # ... create building logic
    pass
```

### Switch Role Programmatically

```python
# Client-side example (JavaScript)
const token = localStorage.getItem('access_token');

// Request with default role
fetch('/api/buildings/', {
    headers: {
        'Authorization': `Bearer ${token}`
    }
});

// Request with specific role
fetch('/api/buildings/', {
    headers: {
        'Authorization': `Bearer ${token}`,
        'X-User-Role': 'user'
    }
});
```

---

## Summary

The three-middleware architecture provides:

✅ **Clean separation** - Each middleware has single responsibility
✅ **Reusable** - Views can access jwt_claims and user_role
✅ **Testable** - Each middleware can be tested independently
✅ **Flexible** - Easy to extend with custom middlewares
✅ **Debuggable** - Clear logging at each step
✅ **Maintainable** - Changes to one middleware don't affect others

**Execution order:**
1. **JWTClaimsMiddleware** → Adds `request.jwt_claims`
2. **RoleManagementMiddleware** → Adds `request.user_role`
3. **PostgresRLSMiddleware** → Sets PostgreSQL session variables

All three work together to provide secure, flexible role-based access control with database-level enforcement via PostgreSQL RLS.
