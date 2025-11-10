# Tests for django-postgres-rls

This directory contains comprehensive tests for the django-postgres-rls library.

## Test Structure

- `test_models.py` - Tests for RLSModel mixin, RlsPolicy dataclass, and SQL generation
- `test_management.py` - Tests for migration generation and policy application utilities
- `test_signals.py` - Tests for post_migrate signal handlers and model registration
- `conftest.py` - Pytest configuration for Django setup

## Running Tests

### Install Test Dependencies

```bash
pip install pytest pytest-django
```

Or with uv:

```bash
uv pip install pytest pytest-django
```

### Run All Tests

```bash
# From the project root
pytest

# Or with more verbose output
pytest -v

# Or with coverage
pytest --cov=django_postgres_rls --cov-report=html
```

### Run Specific Test Files

```bash
# Test only models
pytest tests/test_models.py

# Test only management utilities
pytest tests/test_management.py

# Test only signal handlers
pytest tests/test_signals.py
```

### Run Specific Test Classes or Methods

```bash
# Run specific test class
pytest tests/test_models.py::TestRlsPolicy

# Run specific test method
pytest tests/test_models.py::TestRlsPolicy::test_create_policy_with_defaults
```

## Test Coverage

The test suite covers:

### Models (`test_models.py`)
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

### Management (`test_management.py`)
- ✅ Migration operation generation
- ✅ Migration code generation as string
- ✅ Custom migration operations (EnableRLSOperation, CreateRLSPoliciesOperation)
- ✅ Policy application with apply_rls_policies
- ✅ Policy dropping with drop_rls_policies
- ✅ Verbosity levels
- ✅ Error handling (existing policies, database errors)
- ✅ Edge cases (empty policies, no reverse SQL)

### Signals (`test_signals.py`)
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
- ✅ Integration tests

## Test Database

The tests use a mock PostgreSQL database configuration. You don't need an actual PostgreSQL database to run most tests, as they use mocking for database operations.

However, for integration tests that require a real database:

1. Create a test PostgreSQL database:
```bash
createdb test_django_rls
```

2. Set environment variables:
```bash
export POSTGRES_DB=test_django_rls
export POSTGRES_USER=your_user
export POSTGRES_PASSWORD=your_password
export POSTGRES_HOST=localhost
export POSTGRES_PORT=5432
```

3. Run tests:
```bash
pytest --reuse-db
```

## Writing New Tests

When adding new tests:

1. Use descriptive test names that explain what is being tested
2. Follow the Arrange-Act-Assert pattern
3. Use mocking for database operations where appropriate
4. Add docstrings to test functions
5. Group related tests in test classes
6. Use fixtures for common setup

Example:

```python
class TestNewFeature(TestCase):
    """Test new feature functionality."""

    def setUp(self):
        """Set up test fixtures."""
        # Arrange: Set up test data
        self.model = MyModel()

    def test_feature_works_correctly(self):
        """Test that feature produces expected output."""
        # Act: Execute the feature
        result = self.model.my_feature()

        # Assert: Verify the result
        assert result == expected_value
```

## Continuous Integration

These tests are designed to run in CI/CD pipelines. They:

- Don't require manual database setup (use mocking)
- Run quickly (< 5 seconds for full suite)
- Have no external dependencies
- Provide clear error messages
- Return appropriate exit codes

## Troubleshooting

### Django Not Configured Error

If you see "django.core.exceptions.ImproperlyConfigured: Requested setting ..., but settings are not configured":

- Make sure `conftest.py` is in the tests directory
- Make sure pytest is discovering the conftest.py file
- Try running with `pytest --verbose` to see configuration

### Import Errors

If you see import errors:

- Make sure django-postgres-rls is installed: `pip install -e .`
- Make sure you're running from the correct directory
- Check that `__init__.py` files are present in all package directories

### Mock Object Errors

If you see "MagicMock object has no attribute...":

- Check that you're patching at the correct path
- Ensure mock objects are configured with proper return values
- Use `spec=` parameter when creating mocks for better error messages
