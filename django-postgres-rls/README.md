# Django PostgreSQL Row-Level Security (RLS)

A Django middleware package for implementing PostgreSQL Row-Level Security using role switching to enforce access control at the database level.

## Features

- **Automatic Role Switching**: Uses PostgreSQL `SET ROLE` to switch between roles based on user permissions
- **Transaction-Scoped**: Role changes are scoped to the current transaction
- **Customizable**: Override `extract_role()` to implement your own role extraction logic
- **Session Variables**: Sets user ID in PostgreSQL session for use in RLS policies
- **Django Integration**: Works seamlessly with Django's authentication system

## Installation

```bash
pip install django-postgres-rls
```

Or with uv:
```bash
uv add django-postgres-rls
```

## Quick Start

### 1. Create PostgreSQL Roles

First, create the PostgreSQL roles your application will use:

```sql
-- Create roles
CREATE ROLE app_user;
CREATE ROLE app_staff;
CREATE ROLE app_superuser;

-- Grant roles to your database user
GRANT app_user TO your_db_user;
GRANT app_staff TO your_db_user;
GRANT app_superuser TO your_db_user;

-- Grant necessary permissions
GRANT USAGE ON SCHEMA public TO app_user, app_staff, app_superuser;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user, app_staff, app_superuser;
```

### 2. Implement the Middleware

Create a middleware class that inherits from `PostgresRLSMiddleware` and implements the `extract_role()` method:

```python
# myapp/middleware.py
from django_postgres_rls import PostgresRLSMiddleware


class MyRLSMiddleware(PostgresRLSMiddleware):
    def extract_role(self, request):
        """
        Extract the user's role from the request.

        Returns one of: 'user', 'staff', 'superuser'
        """
        if not request.user or not request.user.is_authenticated:
            return 'user'

        # Check for role switching (e.g., from a header or request attribute)
        if hasattr(request, 'user_role'):
            return request.user_role

        # Default role based on user attributes
        if request.user.is_superuser:
            return 'superuser'
        elif request.user.is_staff:
            return 'staff'

        return 'user'
```

### 3. Add to Django Settings

Add your middleware to `MIDDLEWARE` in your Django settings, **after** authentication middleware:

```python
# settings.py
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',

    # Add your RLS middleware after authentication
    'myapp.middleware.MyRLSMiddleware',

    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
```

### 4. Create RLS Policies

Create PostgreSQL RLS policies that use the roles:

```sql
-- Enable RLS on your table
ALTER TABLE my_table ENABLE ROW LEVEL SECURITY;
ALTER TABLE my_table FORCE ROW LEVEL SECURITY;

-- Create policies for each role
CREATE POLICY my_table_user_select ON my_table
    FOR SELECT
    TO app_user
    USING (user_id = get_current_user_id());

CREATE POLICY my_table_staff_all ON my_table
    TO app_staff
    USING (true);

CREATE POLICY my_table_superuser_all ON my_table
    TO app_superuser
    USING (true);

-- Helper function to get current user ID from session
CREATE FUNCTION get_current_user_id() RETURNS UUID AS $$
BEGIN
    RETURN COALESCE(
        current_setting('app.current_user_id', true)::uuid,
        '00000000-0000-0000-0000-000000000000'::uuid
    );
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;
```

## Configuration

### Custom Role Mapping

You can customize the mapping between application roles and PostgreSQL roles:

```python
# settings.py
POSTGRES_RLS_ROLE_MAPPING = {
    'user': 'app_user',
    'staff': 'app_staff',
    'superuser': 'app_superuser',
    'custom_role': 'app_custom',
}
```

Or override the `get_role_mapping()` method:

```python
class MyRLSMiddleware(PostgresRLSMiddleware):
    def get_role_mapping(self):
        return {
            'user': 'app_user',
            'admin': 'app_admin',
        }

    def extract_role(self, request):
        # Your role extraction logic
        pass
```

### Custom User ID Extraction

Override `get_user_id()` to customize how the user ID is extracted:

```python
class MyRLSMiddleware(PostgresRLSMiddleware):
    def get_user_id(self, request):
        if hasattr(request, 'custom_user_id'):
            return str(request.custom_user_id)
        return super().get_user_id(request)

    def extract_role(self, request):
        # Your role extraction logic
        pass
```

## Advanced Usage

### Role Switching

Implement role switching to allow users to operate with reduced privileges:

```python
class MyRLSMiddleware(PostgresRLSMiddleware):
    def extract_role(self, request):
        if not request.user or not request.user.is_authenticated:
            return 'user'

        # Allow role switching via X-User-Role header
        requested_role = request.META.get('HTTP_X_USER_ROLE', '').lower()

        # Determine allowed roles
        allowed_roles = ['user']
        if request.user.is_staff:
            allowed_roles.append('staff')
        if request.user.is_superuser:
            allowed_roles.append('superuser')

        # Validate and use requested role
        if requested_role in allowed_roles:
            return requested_role

        # Default role
        if request.user.is_superuser:
            return 'superuser'
        elif request.user.is_staff:
            return 'staff'

        return 'user'
```

### Django Migration Example

Here's a Django migration that sets up RLS:

```python
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ('myapp', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Create roles if they don't exist
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                    CREATE ROLE app_user;
                END IF;
            END $$;

            -- Grant to current user
            GRANT app_user TO CURRENT_USER;

            -- Enable RLS
            ALTER TABLE myapp_mymodel ENABLE ROW LEVEL SECURITY;
            ALTER TABLE myapp_mymodel FORCE ROW LEVEL SECURITY;

            -- Create helper function
            CREATE FUNCTION get_current_user_id() RETURNS UUID AS $$
            BEGIN
                RETURN current_setting('app.current_user_id', true)::uuid;
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Create policies
            CREATE POLICY mymodel_user_select ON myapp_mymodel
                FOR SELECT
                TO app_user
                USING (user_id = get_current_user_id());
            """,
            reverse_sql="""
            DROP POLICY mymodel_user_select ON myapp_mymodel;
            DROP FUNCTION get_current_user_id();
            ALTER TABLE myapp_mymodel DISABLE ROW LEVEL SECURITY;
            DROP ROLE IF EXISTS app_user;
            """
        ),
    ]
```

## How It Works

1. **Request Processing**: When a request comes in, the middleware calls `extract_role()` to determine the user's role
2. **Role Mapping**: The role is mapped to a PostgreSQL role using `get_role_mapping()`
3. **Role Switch**: The middleware executes `SET LOCAL ROLE <pg_role>` to switch to the appropriate PostgreSQL role
4. **Session Variable**: Sets `app.current_user_id` session variable with the user's ID
5. **Policy Enforcement**: PostgreSQL applies RLS policies assigned to the active role
6. **Role Reset**: After the response, the middleware executes `RESET ROLE` to restore the default role

## Requirements

- Python >= 3.8
- Django >= 4.0
- PostgreSQL >= 12
- psycopg2-binary >= 2.9

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Credits

Created for use with Django applications requiring multi-tenant security at the database level.
