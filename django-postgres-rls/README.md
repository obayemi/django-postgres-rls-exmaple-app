# Django PostgreSQL Row-Level Security (RLS)

A Django middleware package for implementing PostgreSQL Row-Level Security using role switching to enforce access control at the database level.

## Features

- **Automatic Role Switching**: Uses PostgreSQL `SET ROLE` to switch between roles based on user permissions
- **Transaction-Scoped**: Role changes are scoped to the current transaction
- **Declarative Policy Definition**: Define RLS policies in your Django models using the `RLSModel` mixin
- **Migration Generation**: Automatically generate migration code for RLS policies
- **Auto-Apply on Migrate**: Optionally apply RLS policies automatically after migrations
- **Customizable**: Override `extract_role()` to implement your own role extraction logic
- **Session Variables**: Sets user ID in PostgreSQL session for use in RLS policies
- **Django Integration**: Works seamlessly with Django's authentication system
- **Configuration Validation**: Django system checks automatically validate your RLS configuration at startup
- **Security Features**:
  - Role validation with whitelist to prevent SQL injection
  - Input sanitization for user IDs
  - Audit logging for compliance and security monitoring
  - Process exception handling to prevent role leakage
- **Explicit Role Switching**: Context manager for programmatic role switching in views and commands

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

# IMPORTANT: Enable ATOMIC_REQUESTS for proper RLS operation
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'your_db',
        'USER': 'your_db_user',
        'PASSWORD': 'your_password',
        'HOST': 'localhost',
        'PORT': '5432',
        'ATOMIC_REQUESTS': True,  # REQUIRED for RLS security
    }
}

# Configure valid PostgreSQL roles (required for security)
POSTGRES_RLS_VALID_ROLES = frozenset([
    'app_user',
    'app_staff',
    'app_superuser',
])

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

**Important Configuration Notes:**
- `ATOMIC_REQUESTS = True` is **required** to ensure role changes are transaction-scoped
- `POSTGRES_RLS_VALID_ROLES` is **required** for security - it prevents SQL injection by whitelisting valid roles
- The middleware must come **after** `AuthenticationMiddleware` in the `MIDDLEWARE` list

### 4. Define RLS Policies in Your Models

Use the `RLSModel` mixin to define RLS policies declaratively:

```python
# myapp/models.py
from django.db import models
from django.db.models import Q, F
from django_postgres_rls import RLSModel, RlsPolicy, PolicyCommand, PolicyMode


class Document(RLSModel, models.Model):
    title = models.CharField(max_length=200)
    owner_id = models.IntegerField()
    is_public = models.BooleanField(default=False)

    class Meta:
        rls_policies = [
            # Users can see public documents or their own documents
            RlsPolicy(
                to='app_user',
                for_=PolicyCommand.SELECT,
                using=Q(is_public=True) | Q(owner_id=F('current_user_id'))
            ),
            # Users can only insert documents with themselves as owner
            RlsPolicy(
                to='app_user',
                for_=PolicyCommand.INSERT,
                using='true',
                with_check="owner_id = current_setting('app.current_user_id')::int"
            ),
            # Staff can see all documents
            RlsPolicy(
                to='app_staff',
                for_=PolicyCommand.ALL,
                using='true'
            ),
        ]
```

### 5. Apply Policies via Migrations or Auto-Apply

You have two options for applying RLS policies:

**Option A: Generate Migration Code**

```python
# Generate migration operations
from django_postgres_rls import generate_rls_migration_operations
from myapp.models import Document

class Migration(migrations.Migration):
    dependencies = [
        ('myapp', '0001_initial'),
    ]

    operations = [
        *generate_rls_migration_operations(Document),
    ]
```

**Option B: Auto-Apply on Post-Migrate**

Register your models for automatic policy application:

```python
# myapp/models.py
from django_postgres_rls import RLSModel, register_rls_model

@register_rls_model
class Document(RLSModel, models.Model):
    # ... model fields ...

    class Meta:
        rls_policies = [...]
```

Then ensure the signal handler is loaded by importing it in your app's `apps.py`:

```python
# myapp/apps.py
from django.apps import AppConfig


class MyAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'myapp'

    def ready(self):
        # Import to register signal handlers
        from django_postgres_rls import signals  # noqa
```

### 6. Validate Your Configuration

Run Django's system checks to ensure everything is configured correctly:

```bash
python manage.py check
```

This will validate:
- PostgreSQL database backend is configured
- `ATOMIC_REQUESTS = True` is set
- Middleware ordering is correct
- Valid roles are properly configured
- And more...

If there are any configuration issues, you'll get clear error messages with hints on how to fix them.

## RLS Policy Configuration

### RlsPolicy Dataclass

The `RlsPolicy` dataclass defines a PostgreSQL RLS policy with the following parameters:

- **`using`**: (Required) USING clause expression
  - Can be a Django `Q` object or raw SQL string
  - Defines which rows are visible/accessible

- **`to`**: (Optional) PostgreSQL role name
  - Defaults to `PUBLIC` if not specified
  - Example: `'app_user'`, `'app_staff'`

- **`for_`**: (Optional) Policy command
  - Defaults to `PolicyCommand.ALL`
  - Options: `ALL`, `SELECT`, `INSERT`, `UPDATE`, `DELETE`

- **`mode`**: (Optional) Policy mode
  - Options: `PolicyMode.RESTRICTIVE`, `PolicyMode.PERMISSIVE`
  - RESTRICTIVE: Row must pass ALL restrictive policies (AND logic)
  - PERMISSIVE: Row must pass AT LEAST ONE permissive policy (OR logic)

- **`with_check`**: (Optional) WITH CHECK clause expression
  - Can be a Django `Q` object or raw SQL string
  - Defines which rows can be inserted/updated
  - If not specified, `using` expression is used

### Policy Examples

```python
from django_postgres_rls import RlsPolicy, PolicyCommand, PolicyMode
from django.db.models import Q, F

# Simple owner-based policy
RlsPolicy(
    to='app_user',
    for_=PolicyCommand.SELECT,
    using="owner_id = current_setting('app.current_user_id')::int"
)

# Using Django Q objects
RlsPolicy(
    to='app_user',
    for_=PolicyCommand.SELECT,
    using=Q(is_public=True) | Q(owner_id=F('current_user_id'))
)

# Different USING and WITH CHECK
RlsPolicy(
    to='app_user',
    for_=PolicyCommand.UPDATE,
    using=Q(owner_id=F('current_user_id')),  # Can only update own rows
    with_check=Q(owner_id=F('current_user_id')) & Q(status='draft')  # Can only set to draft
)

# Restrictive policy (must pass)
RlsPolicy(
    to='app_user',
    for_=PolicyCommand.SELECT,
    using=Q(is_active=True),
    mode=PolicyMode.RESTRICTIVE  # Must be active
)

# Permissive policy (OR alternative)
RlsPolicy(
    to='app_user',
    for_=PolicyCommand.SELECT,
    using=Q(owner_id=F('current_user_id')),
    mode=PolicyMode.PERMISSIVE  # OR can be owner
)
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

### Security Configuration

#### Role Validation (Whitelist)

For security, define a whitelist of valid PostgreSQL roles. The middleware will reject any role not in this list:

```python
# settings.py
POSTGRES_RLS_VALID_ROLES = frozenset([
    'app_user',
    'app_staff',
    'app_superuser',
])
```

If not specified, roles from `POSTGRES_RLS_ROLE_MAPPING` are used as the whitelist. This prevents SQL injection and unauthorized role usage.

#### Audit Logging

Enable audit logging to track all role switches:

```python
# settings.py
POSTGRES_RLS_ENABLE_AUDIT_LOG = True

# Configure logging
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'file': {
            'class': 'logging.FileHandler',
            'filename': 'rls_audit.log',
        },
    },
    'loggers': {
        'django_postgres_rls.audit': {
            'handlers': ['file'],
            'level': 'INFO',
        },
    },
}
```

Audit logs include:
- Role switches (success/failure)
- Role resets
- User ID, request path, method, IP address
- Timestamp and any errors

#### Custom Session Variable Name

Customize the session variable name used to store the user ID:

```python
# settings.py
POSTGRES_RLS_SESSION_UID_VARIABLE = 'myapp.user_id'  # Default: 'app.current_user_id'
```

Then update your RLS policies to reference the new variable:

```python
RlsPolicy(
    to='app_user',
    using="owner_id = current_setting('myapp.user_id')::int"
)
```

### Configuration Validation with Django System Checks

The library includes comprehensive Django system checks that automatically validate your configuration when you run:

```bash
python manage.py check
```

#### What Gets Checked

**Security Checks (Errors)**:
- ✅ PostgreSQL database backend is configured
- ✅ `ATOMIC_REQUESTS = True` is set (critical for preventing role leakage)
- ✅ Middleware ordering is correct (RLS middleware after AuthenticationMiddleware)
- ✅ `POSTGRES_RLS_VALID_ROLES` is configured and valid
- ✅ `POSTGRES_RLS_ROLE_MAPPING` contains only whitelisted roles

**Warnings**:
- ⚠️ AuthenticationMiddleware is missing
- ⚠️ Invalid PostgreSQL role name formats detected

**Info Messages**:
- ℹ️ Session variable naming suggestions
- ℹ️ Persistent connection pooling compatibility notes
- ℹ️ Multiple database configuration detected

#### Example Output

With proper configuration:
```bash
$ python manage.py check
System check identified no issues (0 silenced).
```

With configuration issues:
```bash
$ python manage.py check
System check identified some issues:

ERRORS:
postgres_rls.E003: PostgreSQL RLS requires ATOMIC_REQUESTS=True
    HINT: Set ATOMIC_REQUESTS=True in DATABASES["default"]. Without transactions,
          SET LOCAL ROLE becomes SET ROLE and persists across requests, causing
          serious security issues.

postgres_rls.E005: POSTGRES_RLS_VALID_ROLES not configured
    HINT: Define POSTGRES_RLS_VALID_ROLES in settings.py as a set or frozenset
          of valid PostgreSQL role names.
```

#### Benefits

- **Early Detection**: Catch configuration errors during development, not in production
- **Security Enforcement**: Ensures critical security settings are properly configured
- **Clear Guidance**: Actionable error messages with specific hints for resolution
- **Automatic Validation**: Runs during Django startup, migrations, and deployments

## Advanced Usage

### Explicit Role Switching with Context Manager

Use the `rls_role` context manager for explicit role switching in views, management commands, or other code:

```python
from django_postgres_rls import rls_role

def my_view(request):
    # Temporarily switch to a specific role
    with rls_role('app_user', user_id=request.user.id):
        # All queries in this block execute as app_user
        documents = Document.objects.all()  # RLS applied

    # Role automatically reset after block

def batch_process():
    # Process data as different users
    for user_id in user_ids:
        with rls_role('app_user', user_id=user_id):
            # Process this user's data
            process_user_data(user_id)
```

Advanced context manager options:

```python
# With role validation
valid_roles = {'app_user', 'app_staff'}
with rls_role('app_user', user_id=123, valid_roles=valid_roles):
    Document.objects.all()

# Custom session variable
with rls_role('app_user', user_id=123, session_uid_variable='myapp.uid'):
    Document.objects.all()

# In management commands
from django.core.management.base import BaseCommand
from django_postgres_rls import rls_role

class Command(BaseCommand):
    def handle(self, *args, **options):
        with rls_role('app_staff'):
            # Run with staff privileges
            self.process_data()
```

### Architecture: Shared Core Logic

The middleware and context manager share the same underlying implementation through module-level functions, ensuring consistency and eliminating code duplication:

**Shared Functions:**
- `_execute_set_role()` - Core SQL execution for role switching
- `_execute_reset_role()` - Core SQL execution for role reset
- `_validate_role_name()` - Role validation against whitelist
- `_sanitize_user_id()` - User ID sanitization

**Benefits:**
- **DRY Principle**: Single source of truth for security-critical operations
- **Consistency**: Identical behavior in middleware and context manager
- **Maintainability**: Bug fixes in one place apply everywhere
- **Security**: All SQL uses `psycopg2.sql.SQL` with proper identifier quoting
- **Performance**: Optimized to skip unnecessary operations (e.g., empty user IDs)

Both the middleware's `process_request()` and the `rls_role()` context manager delegate to these shared functions, guaranteeing identical role switching behavior across all code paths.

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

### Policy Management

#### Generating Migration Code

You can generate migration code as a string for quick copy-paste:

```python
from django_postgres_rls import generate_rls_migration_code
from myapp.models import Document

# Print migration code
print(generate_rls_migration_code(Document))
```

#### Using Custom Migration Operations

Use the provided migration operation classes:

```python
from django.db import migrations
from django_postgres_rls import EnableRLSOperation, CreateRLSPoliciesOperation


class Migration(migrations.Migration):
    dependencies = [
        ('myapp', '0001_initial'),
    ]

    operations = [
        EnableRLSOperation(
            model_name='Document',
            app_label='myapp',
            force=True,
        ),
        CreateRLSPoliciesOperation(
            model_name='Document',
            app_label='myapp',
        ),
    ]
```

#### Manual Policy Application

Apply policies programmatically in management commands or scripts:

```python
from django_postgres_rls import apply_rls_policies, setup_rls_for_app
from myapp.models import Document

# Apply policies for a specific model
apply_rls_policies(Document, verbosity=2)

# Apply policies for all models in an app
setup_rls_for_app('myapp', verbosity=2)
```

#### Drop RLS Policies

Remove RLS policies from a model:

```python
from django_postgres_rls import drop_rls_policies
from myapp.models import Document

drop_rls_policies(Document, verbosity=2)
```

## How It Works

1. **Request Processing**: When a request comes in, the middleware calls `extract_role()` to determine the user's role
2. **Role Mapping**: The role is mapped to a PostgreSQL role using `get_role_mapping()`
3. **Role Switch**: The middleware executes `SET LOCAL ROLE <pg_role>` to switch to the appropriate PostgreSQL role
4. **Session Variable**: Sets `app.current_user_id` session variable with the user's ID
5. **Policy Enforcement**: PostgreSQL applies RLS policies assigned to the active role
6. **Role Reset**: After the response, the middleware executes `RESET ROLE` to restore the default role

## Testing

The package includes a comprehensive test suite with **234 tests** covering all functionality:
- **189 unit tests**: Fast, mocked tests with SQLite
- **45 integration tests**: Real PostgreSQL database tests

### Run Unit Tests

```bash
# Install test dependencies
pip install pytest pytest-django

# Run unit tests only (fast, no PostgreSQL required)
pytest django_postgres_rls/tests/ -v -m "not integration"

# Run specific test modules
pytest django_postgres_rls/tests/test_models.py -v
pytest django_postgres_rls/tests/test_management.py -v
pytest django_postgres_rls/tests/test_signals.py -v
pytest django_postgres_rls/tests/test_middleware.py -v

# With coverage
pytest --cov=django_postgres_rls --cov-report=html
```

### Run Integration Tests

Integration tests verify actual PostgreSQL RLS behavior with a real database.

**Option 1: Using Docker (testcontainers)**

```bash
# Install integration test dependencies
pip install pytest pytest-django testcontainers[postgres]

# Run integration tests (automatically starts PostgreSQL in Docker)
pytest django_postgres_rls/tests/ -v -m integration
```

**Option 2: Using Existing PostgreSQL**

```bash
# Set environment variables
export USE_EXISTING_POSTGRES=1
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export POSTGRES_DB=test_rls

# Run integration tests
pytest django_postgres_rls/tests/ -v -m integration
```

**Run All Tests**

```bash
# Run both unit and integration tests
pytest django_postgres_rls/tests/ -v
```

### Multi-Version Testing

The package is tested against multiple Django and PostgreSQL versions:

```bash
# Install tox
pip install tox

# Test all Django versions (unit tests)
tox

# Test specific versions
tox -e py312-django42  # Django 4.2 with Python 3.12
tox -e py312-django52  # Django 5.2 with Python 3.12
```

**Supported Versions:**
- **Django**: 4.0, 4.1, 4.2 (LTS), 5.0, 5.1, 5.2
- **Python**: 3.8+ (Python 3.10+ for Django 5.x)
- **PostgreSQL**: 12, 13, 14, 15, 16

### Test Organization

- **Unit Tests** (`test_*.py`): Fast tests with mocked database interactions
- **Integration Tests** (`test_integration_*.py`): Tests with real PostgreSQL
  - `test_integration_rls_enforcement.py`: RLS policy enforcement tests
  - `test_integration_middleware.py`: Middleware with real database
  - `test_integration_migrations.py`: Migration operations
  - `test_integration_context_manager.py`: Context manager tests

See `django_postgres_rls/tests/README.md` for detailed testing documentation.

## Architecture

### How It Works

The library provides three main components:

1. **PostgresRLSMiddleware**: Automatically switches PostgreSQL roles based on user permissions
   - Executes `SET LOCAL ROLE` to switch to the appropriate role
   - Sets session variables (e.g., `app.current_user_id`) for use in policies
   - Resets role after each request with `RESET ROLE`

2. **RLSModel**: Abstract model mixin for declarative RLS policy definition
   - Define policies as class attributes using `rls_policies`
   - Convert Django Q objects to SQL automatically
   - Generate CREATE POLICY statements for migrations

3. **Management Utilities**: Tools for applying and managing RLS policies
   - `generate_rls_migration_operations()` - Generate migration operations
   - `apply_rls_policies()` - Apply policies programmatically
   - `@register_rls_model` - Auto-apply policies on migrate signal

### Request Flow

```
1. Request arrives → Django Authentication
2. Middleware extracts role from user
3. Maps role to PostgreSQL role (e.g., 'user' → 'app_user')
4. Executes: SET LOCAL ROLE app_user
5. Sets: app.current_user_id = '123'
6. View/ORM queries execute with RLS enforced
7. Response generated
8. Middleware executes: RESET ROLE
9. Response returned
```

### Policy SQL Generation

Django Q objects are automatically converted to PostgreSQL SQL:

```python
# Django Q object
Q(is_public=True) | Q(owner_id=F('current_user_id'))

# Generated SQL
(is_public = true OR owner_id = current_user_id)
```

## Requirements

- Python >= 3.8
- Django >= 4.0
- PostgreSQL >= 12
- psycopg2-binary >= 2.9

## License

MIT License - see LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

For development:
1. Fork the repository
2. Install development dependencies: `pip install -e ".[dev]"`
3. Run tests: `pytest`
4. Ensure all tests pass before submitting PR
5. Add tests for new functionality

## Credits

Created for use with Django applications requiring multi-tenant security at the database level.
