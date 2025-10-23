# Role Switching Guide

## Overview

This application implements role-based access control with the ability to switch between roles. Users can have multiple roles (user, staff, superuser) and switch between them during their session using HTTP headers.

## Role Hierarchy

The system has three roles in order of privilege:

1. **user** (lowest privilege)
   - Default role for all authenticated users
   - Limited to viewing and managing resources they have access to

2. **staff** (medium privilege)
   - Can view and manage all resources
   - Has administrative capabilities
   - Bypasses RLS restrictions

3. **superuser** (highest privilege)
   - Full system access
   - All staff capabilities plus system configuration
   - Complete RLS bypass

## JWT Token Structure

When you authenticate, the JWT token includes role information:

```json
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "email": "user@example.com",
  "default_role": "staff",
  "allowed_roles": ["user", "staff"],
  "is_staff": true,
  "is_superuser": false,
  "exp": 1735920000,
  "iat": 1735916400
}
```

### Token Claims

| Claim | Type | Description |
|-------|------|-------------|
| `default_role` | string | The role used by default ('user', 'staff', or 'superuser') |
| `allowed_roles` | array | List of roles the user can switch to |
| `is_staff` | boolean | Whether user has staff privileges |
| `is_superuser` | boolean | Whether user has superuser privileges |

### Role Assignment Logic

```python
# Determine allowed_roles based on user permissions
allowed_roles = ['user']  # Everyone gets 'user'

if user.is_staff:
    allowed_roles.append('staff')

if user.is_superuser:
    allowed_roles.append('superuser')

# Determine default_role (highest privilege)
if user.is_superuser:
    default_role = 'superuser'
elif user.is_staff:
    default_role = 'staff'
else:
    default_role = 'user'
```

## How to Switch Roles

### Using HTTP Header

To use a different role for a request, include the `X-User-Role` header:

```bash
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer <your-jwt-token>" \
  -H "X-User-Role: user"
```

### Role Selection Priority

The middleware selects the role in this order:

1. **X-User-Role header** (if provided and valid)
2. **JWT default_role** (from token)
3. **Fallback** (derived from user attributes)

### Validation Rules

- The requested role MUST be in the JWT's `allowed_roles` list
- Invalid roles are rejected with a warning (falls back to default_role)
- Role switching only affects the current request (stateless)

## Use Cases

### Use Case 1: Staff Testing User Experience

A staff member wants to test the application as a regular user:

```bash
# Get token (staff user)
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"staff@example.com","password":"password"}' \
  | jq -r '.access')

# Make request as staff (default - sees all buildings)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN"

# Make request as user (limited view - only associated buildings)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"
```

### Use Case 2: Temporary Privilege Escalation

A user with multiple roles can temporarily escalate privileges:

```bash
# User normally operates with 'user' role
# But has staff privileges for administrative tasks

# Regular operation (default_role = user)
curl http://localhost:8000/api/devices/ \
  -H "Authorization: Bearer $TOKEN"

# Administrative operation (switch to staff)
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: staff"
```

### Use Case 3: Principle of Least Privilege

A superuser can voluntarily limit their permissions:

```bash
# Superuser operates with minimal privileges by default
# Only escalates when needed

# Work as regular user
curl http://localhost:8000/api/devices/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"

# Escalate to staff for management
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: staff"

# Full superuser access when required
curl http://localhost:8000/api/users/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: superuser"
```

## API Examples

### 1. Login and View Token Claims

```bash
# Login
curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@example.com",
    "password": "password"
  }'

# Response includes role information
{
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}

# Decode token to see claims (use jwt.io or):
echo "eyJ0eXAiOiJKV1QiLCJhbGc..." | \
  cut -d'.' -f2 | \
  base64 -d 2>/dev/null | \
  jq '.'
```

### 2. Make Request with Default Role

```bash
# No X-User-Role header - uses default_role from JWT
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN"
```

### 3. Make Request with Custom Role

```bash
# Specify role via header
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"
```

### 4. Attempt Invalid Role

```bash
# User with allowed_roles = ['user'] tries to use 'staff'
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: staff"

# Warning logged, request proceeds with default_role
# No error returned to client (security through obscurity)
```

## Implementation Details

### Middleware Flow

```
Request → JWT Authentication → RLS Middleware
                                      ↓
                            Extract JWT Claims
                                      ↓
                            Get X-User-Role Header
                                      ↓
                            Validate Role
                                      ↓
                Set PostgreSQL Session Variables
                (app.current_user_id, app.current_user_role)
                                      ↓
                            Database Queries
                                      ↓
                            RLS Policies Check Role
                                      ↓
                            Return Filtered Data
```

### PostgreSQL Session Variables

The middleware sets two session variables:

```sql
-- User ID (UUID as string)
SELECT set_config('app.current_user_id', '550e8400-...', true);

-- Role (user, staff, or superuser)
SELECT set_config('app.current_user_role', 'user', true);
```

### RLS Helper Functions

```sql
-- Check if current role is staff or superuser
SELECT is_staff_or_superuser();
-- Returns: true/false

-- Get current role
SELECT get_current_user_role();
-- Returns: 'user', 'staff', or 'superuser'

-- Get current user ID
SELECT get_current_user_id();
-- Returns: UUID
```

## Security Considerations

### 1. Token Claims are Trusted

Once a JWT token is validated:
- `allowed_roles` claim is trusted
- No additional database lookup required
- Role changes require new token (re-authentication)

### 2. Role Validation

```python
# Middleware validates requested role
if requested_role in jwt_data['allowed_roles']:
    # Use requested role
    role = requested_role
else:
    # Reject silently, use default
    role = jwt_data['default_role']
    # Warning logged for security monitoring
```

### 3. Database-Level Enforcement

RLS policies use the session role variable:
- Enforced at database level
- Works even if application has bugs
- No way to bypass once session is set

### 4. Transaction Scoping

Session variables are LOCAL (transaction-scoped):
- Automatically cleared after transaction
- No leakage between requests
- Safe for connection pooling

### 5. Audit Logging

Role switching is logged:
```python
logger.debug(f"RLS set: user_id={user_id}, role={role}")
logger.warning(f"User requested invalid role: {requested_role}")
```

## Testing Role Switching

### Test Script

```bash
#!/bin/bash

# Configuration
BASE_URL="http://localhost:8000"
STAFF_EMAIL="staff@example.com"
STAFF_PASS="password"

# Login as staff
TOKEN=$(curl -s -X POST "$BASE_URL/api/auth/token/" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$STAFF_EMAIL\",\"password\":\"$STAFF_PASS\"}" \
  | jq -r '.access')

echo "Token obtained: ${TOKEN:0:20}..."

# Test 1: Default role (staff)
echo -e "\n=== Test 1: Default role (staff) ==="
curl -s "$BASE_URL/api/buildings/" \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.count'

# Test 2: Switch to user role
echo -e "\n=== Test 2: Switch to user role ==="
curl -s "$BASE_URL/api/buildings/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user" \
  | jq '.count'

# Test 3: Invalid role (should use default)
echo -e "\n=== Test 3: Invalid role (should use default) ==="
curl -s "$BASE_URL/api/buildings/" \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: invalid" \
  | jq '.count'
```

### Expected Results

| Test | Role Used | Buildings Visible |
|------|-----------|-------------------|
| Default | staff | All buildings |
| X-User-Role: user | user | Associated buildings only |
| X-User-Role: invalid | staff (default) | All buildings |

### PostgreSQL Testing

```sql
-- Simulate role switching in PostgreSQL
-- Test as staff
SELECT set_config('app.current_user_id', 'staff-uuid-here', true);
SELECT set_config('app.current_user_role', 'staff', true);
SELECT * FROM buildings;  -- Should see all

-- Test as user
SELECT set_config('app.current_user_role', 'user', true);
SELECT * FROM buildings;  -- Should see only associated

-- Check functions
SELECT is_staff_or_superuser();  -- false (now user role)
SELECT get_current_user_role();  -- 'user'
```

## Troubleshooting

### Issue: Role switching not working

**Symptoms:**
- X-User-Role header ignored
- Always uses default role

**Checks:**
1. Verify JWT token includes role claims:
   ```bash
   echo "$TOKEN" | cut -d'.' -f2 | base64 -d 2>/dev/null | jq '.'
   ```

2. Check middleware is installed:
   ```python
   # settings.py
   MIDDLEWARE = [
       ...
       'config.middleware.PostgresRLSMiddleware',
       ...
   ]
   ```

3. Verify requested role is in allowed_roles:
   ```bash
   # If token has allowed_roles = ['user', 'staff']
   # X-User-Role: superuser will be rejected
   ```

### Issue: Permission denied with valid role

**Symptoms:**
- Role switching works but still can't access data

**Checks:**
1. Verify RLS policies are applied:
   ```sql
   SELECT * FROM pg_policies
   WHERE tablename = 'buildings';
   ```

2. Check user has building associations:
   ```sql
   SELECT * FROM user_buildings
   WHERE user_id = 'user-uuid-here';
   ```

3. Verify migration 0003 is applied:
   ```bash
   uv run python manage.py showmigrations buildings
   ```

### Issue: Logs show warnings about invalid roles

**Symptoms:**
- Warning: "User requested role X but only has access to [Y, Z]"

**Resolution:**
- This is expected behavior when requesting unauthorized roles
- Request continues with default_role
- Update JWT (re-authenticate) if user permissions changed

## Best Practices

### 1. Use Appropriate Default Role

Set the default role to the most commonly used privilege level:
- Most users → `default_role = 'user'`
- Admin interface → `default_role = 'staff'`

### 2. Explicit Role Switching

When performing administrative tasks, explicitly set the role:
```python
headers = {
    'Authorization': f'Bearer {token}',
    'X-User-Role': 'staff'  # Explicit escalation
}
```

### 3. Audit Role Usage

Monitor which roles are being used:
```python
# Enable DEBUG logging
LOGGING = {
    'loggers': {
        'config.middleware': {
            'level': 'DEBUG',
        }
    }
}
```

### 4. Minimize Privilege

Encourage users to work with minimal privileges:
- Staff users can default to 'user' role
- Only escalate when needed
- Reduces risk of accidental changes

### 5. Token Refresh

Remember that role changes require new tokens:
```bash
# If user.is_staff changes to True
# User must re-authenticate to get new allowed_roles
POST /api/auth/token/
```

## Integration Examples

### JavaScript/Fetch

```javascript
// Get token
const response = await fetch('/api/auth/token/', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ email, password })
});
const { access } = await response.json();

// Regular request (default role)
fetch('/api/buildings/', {
  headers: { 'Authorization': `Bearer ${access}` }
});

// Request with specific role
fetch('/api/buildings/', {
  headers: {
    'Authorization': `Bearer ${access}`,
    'X-User-Role': 'user'
  }
});
```

### Python/Requests

```python
import requests

# Login
response = requests.post('http://localhost:8000/api/auth/token/', json={
    'email': 'user@example.com',
    'password': 'password'
})
token = response.json()['access']

# Default role
response = requests.get(
    'http://localhost:8000/api/buildings/',
    headers={'Authorization': f'Bearer {token}'}
)

# Specific role
response = requests.get(
    'http://localhost:8000/api/buildings/',
    headers={
        'Authorization': f'Bearer {token}',
        'X-User-Role': 'user'
    }
)
```

### cURL

```bash
# Store token
TOKEN="your-jwt-token-here"

# Function to make requests with role
api_request() {
    local endpoint=$1
    local role=$2

    if [ -z "$role" ]; then
        # No role specified, use default
        curl -s "$BASE_URL$endpoint" \
            -H "Authorization: Bearer $TOKEN"
    else
        # Use specified role
        curl -s "$BASE_URL$endpoint" \
            -H "Authorization: Bearer $TOKEN" \
            -H "X-User-Role: $role"
    fi
}

# Usage
api_request "/api/buildings/"        # Default role
api_request "/api/buildings/" "user"  # User role
api_request "/api/buildings/" "staff" # Staff role
```

## Summary

Role switching provides flexible access control while maintaining security:

✅ **Multiple roles per user** - Staff can operate as regular users
✅ **Stateless switching** - Via HTTP header, no session state
✅ **Security validated** - Roles checked against JWT claims
✅ **Database enforced** - RLS uses session role variable
✅ **Audit friendly** - All role changes logged
✅ **Developer friendly** - Simple HTTP header

This enables powerful workflows like testing, principle of least privilege, and flexible administrative access while maintaining database-level security through PostgreSQL RLS.
