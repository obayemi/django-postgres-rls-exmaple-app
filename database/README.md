# Database Setup for RLS Testing

This directory contains the PostgreSQL database configuration with custom roles for testing Row-Level Security (RLS) policies.

## PostgreSQL Roles

The initialization script creates three application roles:

- **app_user** - Regular user role, subject to all RLS policies
- **app_staff** - Staff user role, bypasses some RLS restrictions
- **app_superuser** - Superuser role, bypasses most RLS restrictions

## Why Custom Roles?

PostgreSQL RLS policies do NOT apply to:
1. Table owners
2. Superusers

Since Django migrations run as the `postgres` superuser (who owns the tables), RLS policies would be bypassed during normal operation.

To properly test and enforce RLS:
1. The `postgres` user creates tables and RLS policies
2. The application connects as `app_user`/`app_staff`/`app_superuser`
3. `FORCE ROW LEVEL SECURITY` is enabled to enforce RLS even for table owners (in case app connects as owner)

## Files

- `Dockerfile` - Custom PostgreSQL image
- `init-db.sql` - Initialization script that creates roles and grants permissions
- `README.md` - This file

## Usage

The custom database is automatically built by docker-compose:

```bash
# Build and start the database
docker-compose up -d db

# Connect as different roles for testing
psql "postgresql://app_user:app_user_password@localhost:54320/django_db"
psql "postgresql://app_staff:app_staff_password@localhost:54320/django_db"
psql "postgresql://app_superuser:app_superuser_password@localhost:54320/django_db"
```

## Testing RLS

To verify RLS is working:

```sql
-- Connect as app_user
\c "postgresql://app_user:app_user_password@localhost:54320/django_db"

-- Set session variables (simulating middleware)
SELECT set_config('app.current_user_id', 'some-uuid', false);
SELECT set_config('app.current_user_role', 'user', false);

-- Query tables - should only see rows allowed by RLS policies
SELECT * FROM buildings;
```

## Permissions

The roles have these default permissions:
- `SELECT`, `INSERT`, `UPDATE`, `DELETE` on all tables
- `USAGE`, `SELECT` on all sequences

RLS policies then restrict which rows each role can access based on session variables.
