# Role Switching Quick Reference

## Basic Concept

Users can have multiple roles and switch between them using the `X-User-Role` HTTP header.

## Three Roles

| Role | Privilege Level | Typical Use |
|------|----------------|-------------|
| `user` | Low | Regular user operations |
| `staff` | Medium | Administrative tasks |
| `superuser` | High | System configuration |

## JWT Token Contains

```json
{
  "default_role": "staff",
  "allowed_roles": ["user", "staff"]
}
```

## How to Switch Roles

### Default (no header)
```bash
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN"
# Uses default_role from JWT
```

### Specific Role
```bash
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"
# Uses 'user' role if in allowed_roles
```

## Common Scenarios

### 1. Staff Testing as User
```bash
# Staff member wants to see what users see
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -d '{"email":"staff@example.com","password":"pass"}' | jq -r '.access')

curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"
```

### 2. Least Privilege Access
```bash
# Superuser operates with minimal privileges
curl http://localhost:8000/api/devices/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user"

# Escalate only when needed
curl http://localhost:8000/api/users/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: superuser"
```

## Role Selection Logic

```
1. Check X-User-Role header
   ↓
2. Is it in allowed_roles?
   ↓ Yes              ↓ No
Use it          Use default_role
```

## Access by Role

| Resource | user | staff | superuser |
|----------|------|-------|-----------|
| Own profile | ✅ R/W | ✅ R/W | ✅ R/W |
| Other users | ❌ | ✅ Full | ✅ Full |
| Buildings | ✅ Read (associated) | ✅ Full | ✅ Full |
| Devices | ✅ Full (in buildings) | ✅ Full | ✅ Full |
| Associations | ✅ Read (own) | ✅ Full | ✅ Full |

## Testing

```bash
# Get token
TOKEN=$(curl -X POST http://localhost:8000/api/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@test.com","password":"test123"}' \
  | jq -r '.access')

# Test default role
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.count'

# Test with specific role
curl http://localhost:8000/api/buildings/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-User-Role: user" \
  | jq '.count'
```

## Validation

✅ **Valid:** Role is in `allowed_roles` → Role is used
❌ **Invalid:** Role not in `allowed_roles` → Falls back to `default_role` (warning logged)

## Security

- Roles are **validated** against JWT claims
- **Database enforces** permissions via RLS
- Session variables are **transaction-scoped**
- Changes are **logged** for audit

## Troubleshooting

| Issue | Check |
|-------|-------|
| Role not switching | Is role in `allowed_roles`? |
| Still seeing all data | Is RLS migration applied? |
| Permission denied | Do you have building associations? |

## Key Files

- `accounts/jwt.py` - JWT with role claims
- `config/middleware.py` - Role switching logic
- `buildings/migrations/0003_update_rls_for_roles.py` - RLS role support

## Quick Commands

```bash
# View JWT claims
echo $TOKEN | cut -d'.' -f2 | base64 -d 2>/dev/null | jq '.'

# Check migrations
uv run python manage.py showmigrations buildings

# Test in PostgreSQL
SELECT get_current_user_role();
SELECT is_staff_or_superuser();
```

For detailed documentation, see `ROLE_SWITCHING.md`.
