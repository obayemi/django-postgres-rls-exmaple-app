# Tests for django-postgres-rls

This directory contains comprehensive tests for the django-postgres-rls library.

**Total Test Suite: 234 tests**
- **189 unit tests**: Fast, mocked tests with SQLite
- **45 integration tests**: Real PostgreSQL database tests

## Test Structure

### Unit Tests (Mocked, SQLite-based)
- `test_models.py` - RLSModel mixin, RlsPolicy dataclass, and SQL generation
- `test_management.py` - Migration generation and policy application utilities
- `test_signals.py` - post_migrate signal handlers and model registration
- `test_middleware.py` - Middleware role switching and security (mocked)
- `test_checks.py` - Django system checks for configuration validation

### Integration Tests (Real PostgreSQL)
- `test_integration_rls_enforcement.py` - RLS policy enforcement with real database (15 tests)
- `test_integration_middleware.py` - Middleware with actual database connections (12 tests)
- `test_integration_migrations.py` - Migration operations creating real policies (10 tests)
- `test_integration_context_manager.py` - Context manager with real PostgreSQL (8 tests)

### Test Infrastructure
- `conftest.py` - Pytest configuration and PostgreSQL fixtures
- `integration_utils.py` - Utility functions for integration tests
- `test_settings.py` - Django settings for tests

## Running Tests

### Quick Start

```bash
# Install test dependencies
pip install pytest pytest-django

# Run unit tests only (fast, no PostgreSQL required)
pytest -m "not integration" -v

# Run all tests (requires Docker or PostgreSQL)
pytest -v
```

### Unit Tests (No PostgreSQL Required)

Unit tests use SQLite and mock database operations. They run fast (<5 seconds) and don't require any database setup.

```bash
# Run all unit tests
pytest -m "not integration" -v

# Run specific unit test modules
pytest django_postgres_rls/tests/test_models.py -v
pytest django_postgres_rls/tests/test_management.py -v
pytest django_postgres_rls/tests/test_signals.py -v
pytest django_postgres_rls/tests/test_middleware.py -v
pytest django_postgres_rls/tests/test_checks.py -v

# With coverage
pytest -m "not integration" --cov=django_postgres_rls --cov-report=html
```

### Integration Tests (Require PostgreSQL)

Integration tests verify actual PostgreSQL RLS behavior with a real database.

#### Option 1: Using Docker (Recommended)

Testcontainers automatically manages PostgreSQL in Docker:

```bash
# Install integration test dependencies
pip install pytest pytest-django testcontainers[postgres]

# Run integration tests (automatically starts PostgreSQL in Docker)
pytest -m integration -v

# Test against specific PostgreSQL version
export POSTGRES_VERSION=16
pytest -m integration -v
```

**Requirements:**
- Docker installed and running
- Docker daemon accessible

#### Option 2: Using Existing PostgreSQL

Use your local or remote PostgreSQL instance:

```bash
# Set environment variables
export USE_EXISTING_POSTGRES=1
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
export POSTGRES_USER=postgres
export POSTGRES_PASSWORD=postgres
export POSTGRES_DB=test_rls

# Create test database
createdb test_rls

# Run integration tests
pytest -m integration -v
```

**Requirements:**
- PostgreSQL 12+ installed and running
- Database user with CREATE ROLE privileges
- Test database created

### Run All Tests

```bash
# Run both unit and integration tests
pytest -v

# With coverage for everything
pytest --cov=django_postgres_rls --cov-report=html --cov-report=term-missing
```

### Run Specific Tests

```bash
# Run specific test file
pytest django_postgres_rls/tests/test_integration_rls_enforcement.py -v

# Run specific test class
pytest django_postgres_rls/tests/test_models.py::TestRlsPolicy -v

# Run specific test method
pytest django_postgres_rls/tests/test_models.py::TestRlsPolicy::test_create_policy_with_defaults -v

# Run tests matching pattern
pytest -k "middleware" -v
pytest -k "rls_enforcement" -v
```

## Test Coverage

### Models (`test_models.py` - 484 lines, ~35 tests)
- ✅ PolicyCommand and PolicyMode constants
- ✅ RlsPolicy dataclass creation and validation
- ✅ Invalid policy command/mode handling
- ✅ RLSModel mixin functionality
- ✅ Policy retrieval from Meta class
- ✅ Table name retrieval
- ✅ SQL generation for policies
- ✅ Q object to SQL conversion
- ✅ Policy SQL with modes (RESTRICTIVE/PERMISSIVE)
- ✅ Policy SQL with WITH CHECK clause
- ✅ Multiple policies with different commands
- ✅ Edge cases (empty policies, many policies)

### Management (`test_management.py` - 498 lines, ~30 tests)
- ✅ Migration operation generation
- ✅ Migration code generation as string
- ✅ Custom migration operations (EnableRLSOperation, CreateRLSPoliciesOperation)
- ✅ Policy application with apply_rls_policies
- ✅ Policy dropping with drop_rls_policies
- ✅ Verbosity levels
- ✅ Error handling (existing policies, database errors)
- ✅ Edge cases (empty policies, no reverse SQL)

### Signals (`test_signals.py` - 546 lines, ~35 tests)
- ✅ Model registration and unregistration
- ✅ Using register_rls_model as decorator
- ✅ Registry management
- ✅ post_migrate signal handler (auto_apply_rls_policies)
- ✅ Filtering models by app label
- ✅ Skipping models without policies
- ✅ Multiple registered models
- ✅ Error handling in signal handlers
- ✅ setup_rls_for_app function
- ✅ setup_rls_for_model function

### Middleware (`test_middleware.py` - 977 lines, ~50 tests)
- ✅ Role extraction and mapping
- ✅ Role validation with whitelist
- ✅ User ID extraction and sanitization
- ✅ Request/response processing
- ✅ Exception handling and role reset
- ✅ Audit logging
- ✅ Context manager (rls_role)
- ✅ Security features (SQL injection prevention)
- ✅ Configurable session variables

### System Checks (`test_checks.py` - 464 lines, ~41 tests)
- ✅ Database backend validation
- ✅ ATOMIC_REQUESTS validation
- ✅ Middleware ordering checks
- ✅ Valid roles configuration
- ✅ Session variable configuration
- ✅ Role mapping validation
- ✅ Connection pooling compatibility
- ✅ Multiple database checks

### Integration: RLS Enforcement (`test_integration_rls_enforcement.py` - 15 tests)
- ✅ RLS enabled on tables
- ✅ Policies block unauthorized access
- ✅ Public documents visible to all
- ✅ Staff role sees all documents
- ✅ INSERT policy enforcement
- ✅ UPDATE policy enforcement
- ✅ DELETE policy enforcement
- ✅ RESTRICTIVE policy mode
- ✅ Session variable isolation
- ✅ Role switch isolation
- ✅ Active policies retrieval
- ✅ FORCE ROW LEVEL SECURITY
- ✅ Multiple PERMISSIVE policies (OR logic)
- ✅ Complex policies with subqueries

### Integration: Middleware (`test_integration_middleware.py` - 12 tests)
- ✅ Middleware switches PostgreSQL role
- ✅ Sets session variables
- ✅ Handles anonymous users
- ✅ Resets role on exception
- ✅ Superuser role handling
- ✅ Custom role extraction
- ✅ RLS policy enforcement with middleware
- ✅ Transaction isolation
- ✅ No user ID handling
- ✅ Custom role mapping
- ✅ Valid roles setting
- ✅ Invalid role handling

### Integration: Migrations (`test_integration_migrations.py` - 10 tests)
- ✅ apply_rls_policies creates actual policies
- ✅ drop_rls_policies removes policies
- ✅ Policy application is idempotent
- ✅ Complex policies with Q objects
- ✅ Multiple policies for different roles
- ✅ Policy with ALL commands
- ✅ Policy with WITH CHECK clause
- ✅ RESTRICTIVE policy mode
- ✅ FORCE RLS enabled by default
- ✅ Policy names unique per table

### Integration: Context Manager (`test_integration_context_manager.py` - 8 tests)
- ✅ Context manager switches role
- ✅ Sets user ID session variable
- ✅ Restores role on exception
- ✅ Nested context managers
- ✅ Context manager with queries
- ✅ Respects valid roles
- ✅ Custom session variable
- ✅ Multiple sequential context managers

## PostgreSQL Integration Test Infrastructure

### Fixtures (conftest.py)

- **`postgres_container`**: Session-scoped fixture that provides PostgreSQL
  - Uses testcontainers if available
  - Falls back to environment-configured PostgreSQL
  - Supports different PostgreSQL versions via `POSTGRES_VERSION`

- **`postgres_db_url`**: Database connection URL

- **`postgres_connection_params`**: Connection parameters dict

- **`postgres_db`**: Function-scoped fixture with clean database
  - Configures Django to use test PostgreSQL
  - Runs migrations
  - Provides clean database per test

- **`postgres_test_roles`**: Creates app_user, app_staff, app_superuser roles

- **`integration_test_models`**: Creates test models dynamically

### Integration Utilities (integration_utils.py)

Helper functions for integration tests:

**Role Management:**
- `create_test_roles()` - Create PostgreSQL roles
- `cleanup_test_roles()` - Remove test roles
- `switch_role()` - Switch to a role
- `reset_role()` - Reset to default role
- `get_current_role()` - Get current role

**RLS Management:**
- `enable_rls()` - Enable RLS on table
- `disable_rls()` - Disable RLS on table
- `apply_test_policies()` - Apply RLS policies
- `verify_rls_enforcement()` - Verify RLS is enabled
- `get_active_policies()` - Get policies for table
- `drop_all_policies()` - Drop all policies

**Session Variables:**
- `set_session_variable()` - Set PostgreSQL session variable
- `get_session_variable()` - Get session variable value

**Data Management:**
- `insert_test_data()` - Insert test data
- `truncate_table()` - Truncate table
- `count_visible_rows()` - Count visible rows (respects RLS)

**Permissions:**
- `grant_table_permissions()` - Grant table permissions to roles

### Environment Variables

Configure PostgreSQL connection for integration tests:

- `USE_EXISTING_POSTGRES`: Set to '1' to use existing PostgreSQL (skips testcontainers)
- `POSTGRES_HOST`: PostgreSQL host (default: localhost)
- `POSTGRES_PORT`: PostgreSQL port (default: 5432)
- `POSTGRES_USER`: PostgreSQL user (default: postgres)
- `POSTGRES_PASSWORD`: PostgreSQL password (default: postgres)
- `POSTGRES_DB`: PostgreSQL database (default: test_rls)
- `POSTGRES_VERSION`: PostgreSQL version for testcontainers (default: 16)

## Multi-Version Testing

### Tox (Django Versions)

Test against multiple Django versions:

```bash
# Install tox
pip install tox

# Test all Django versions (unit tests only)
tox

# Test specific version
tox -e py312-django42  # Django 4.2 with Python 3.12
tox -e py312-django52  # Django 5.2 with Python 3.12

# List available environments
tox -l
```

### CI/CD (PostgreSQL Versions)

GitHub Actions tests against:
- **PostgreSQL**: 12, 13, 14, 15, 16
- **Python**: 3.8-3.14
- **Django**: 3.2-5.2

Integration tests run in CI using PostgreSQL service containers.

## Writing New Tests

### Unit Tests

When adding new unit tests:

1. Use descriptive test names
2. Mock database operations
3. Follow Arrange-Act-Assert pattern
4. Group related tests in classes
5. Add docstrings

```python
from django.test import TestCase
from unittest.mock import Mock, patch

class TestNewFeature(TestCase):
    """Test new feature functionality."""

    def test_feature_works_correctly(self):
        """Test that feature produces expected output."""
        # Arrange
        model = MyModel()

        # Act
        result = model.my_feature()

        # Assert
        assert result == expected_value
```

### Integration Tests

When adding new integration tests:

1. Mark with `@pytest.mark.integration`
2. Use `@pytest.mark.django_db(transaction=True)`
3. Use fixtures: `postgres_db`, `postgres_test_roles`
4. Clean up resources (tables, policies)
5. Test actual PostgreSQL behavior

```python
import pytest
from django.db import connection
from .integration_utils import enable_rls, get_active_policies

pytestmark = pytest.mark.integration

@pytest.mark.django_db(transaction=True)
class TestNewIntegrationFeature:
    """Test new feature with real PostgreSQL."""

    def test_feature_with_real_database(self, postgres_db, postgres_test_roles):
        """Test feature with actual database."""
        # Arrange: Create table
        with connection.cursor() as cursor:
            cursor.execute("CREATE TABLE test_table (id SERIAL, data TEXT)")

        # Act: Enable RLS and create policy
        enable_rls('test_table')
        with connection.cursor() as cursor:
            cursor.execute("""
                CREATE POLICY test_policy ON test_table
                FOR SELECT USING (true)
            """)

        # Assert: Verify policy exists
        policies = get_active_policies('test_table')
        assert len(policies) > 0

        # Cleanup
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE test_table")
```

## Troubleshooting

### Django Not Configured Error

If you see "django.core.exceptions.ImproperlyConfigured":

- Ensure `conftest.py` is in the tests directory
- Try `pytest --verbose` to see configuration
- Check `DJANGO_SETTINGS_MODULE` in `pytest.ini`

### Import Errors

If you see import errors:

- Install in editable mode: `pip install -e .`
- Check `__init__.py` files exist in all package directories
- Verify you're running from the correct directory

### Docker/Testcontainers Errors

If testcontainers fails:

- Ensure Docker is running: `docker ps`
- Check Docker daemon is accessible
- Use existing PostgreSQL: `export USE_EXISTING_POSTGRES=1`

### PostgreSQL Connection Errors (Integration Tests)

If integration tests can't connect:

- Verify PostgreSQL is running: `pg_isready`
- Check environment variables are set correctly
- Ensure database exists: `createdb test_rls`
- Check user has CREATE ROLE privilege: `ALTER USER postgres CREATEDB CREATEROLE;`

### RLS Permission Errors

If you see "permission denied for table":

- Grant necessary permissions to roles
- Check roles exist: `SELECT rolname FROM pg_roles;`
- Verify role membership: `\du` in psql

### Slow Tests

If tests are slow:

- Run only unit tests: `pytest -m "not integration"`
- Use existing PostgreSQL instead of testcontainers
- Run specific test files instead of full suite

## Performance

**Unit Tests:** ~5 seconds for 189 tests
**Integration Tests:** ~30-60 seconds for 45 tests (depends on PostgreSQL startup)
**Total:** ~35-65 seconds for all 234 tests

## Best Practices

1. **Run unit tests frequently** during development (fast feedback)
2. **Run integration tests** before commits/PRs (verify actual behavior)
3. **Use testcontainers** for local development (isolation)
4. **Use CI services** for integration tests in CI/CD (no local Docker needed)
5. **Keep fixtures minimal** (only create what's needed)
6. **Clean up resources** (tables, policies, roles)
7. **Use descriptive names** (test names should explain what's tested)
8. **Test edge cases** (empty data, errors, boundary conditions)

## Continuous Integration

Tests are designed for CI/CD:

- ✅ Run in parallel (unit and integration tests separate)
- ✅ Clear error messages
- ✅ Appropriate exit codes
- ✅ No manual setup required
- ✅ PostgreSQL service containers in GitHub Actions
- ✅ Matrix testing (multiple Django and PostgreSQL versions)

See `.github/workflows/tests.yml` for CI configuration.
