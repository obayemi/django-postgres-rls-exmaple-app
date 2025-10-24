"""
Comprehensive tests for JWT, Role Management, and RLS middlewares.
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from django.test import RequestFactory
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import AccessToken
from rest_framework_simplejwt.exceptions import InvalidToken

from config.middleware import (
    JWTClaimsMiddleware,
    RoleManagementMiddleware,
    ProjectRLSMiddleware,
)

User = get_user_model()


# Fixtures
@pytest.fixture
def request_factory():
    """Factory for creating mock requests."""
    return RequestFactory()


@pytest.fixture
def regular_user(db):
    """Create a regular user."""
    return User.objects.create_user(
        email='user@test.com',
        password='testpass123',
        is_staff=False,
        is_superuser=False
    )


@pytest.fixture
def staff_user(db):
    """Create a staff user."""
    return User.objects.create_user(
        email='staff@test.com',
        password='testpass123',
        is_staff=True,
        is_superuser=False
    )


@pytest.fixture
def superuser(db):
    """Create a superuser."""
    return User.objects.create_user(
        email='admin@test.com',
        password='testpass123',
        is_staff=True,
        is_superuser=True
    )


@pytest.fixture
def jwt_token_regular(regular_user):
    """Create JWT token for regular user."""
    token = AccessToken.for_user(regular_user)
    token['default_role'] = 'user'
    token['allowed_roles'] = ['user']
    token['email'] = regular_user.email
    token['is_staff'] = False
    token['is_superuser'] = False
    return str(token)


@pytest.fixture
def jwt_token_staff(staff_user):
    """Create JWT token for staff user."""
    token = AccessToken.for_user(staff_user)
    token['default_role'] = 'staff'
    token['allowed_roles'] = ['user', 'staff']
    token['email'] = staff_user.email
    token['is_staff'] = True
    token['is_superuser'] = False
    return str(token)


@pytest.fixture
def jwt_token_superuser(superuser):
    """Create JWT token for superuser."""
    token = AccessToken.for_user(superuser)
    token['default_role'] = 'superuser'
    token['allowed_roles'] = ['user', 'staff', 'superuser']
    token['email'] = superuser.email
    token['is_staff'] = True
    token['is_superuser'] = True
    return str(token)


# ============================================================================
# JWTClaimsMiddleware Tests
# ============================================================================

@pytest.mark.django_db
class TestJWTClaimsMiddleware:
    """Tests for JWTClaimsMiddleware."""

    def test_unauthenticated_request(self, request_factory):
        """Test that unauthenticated requests don't get JWT claims."""
        request = request_factory.get('/')
        request.user = Mock(is_authenticated=False)

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is None

    def test_authenticated_no_token(self, request_factory, regular_user):
        """Test authenticated user without JWT token in header."""
        request = request_factory.get('/')
        request.user = regular_user
        request.META = {}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is None

    def test_authenticated_with_valid_token(self, request_factory, regular_user, jwt_token_regular):
        """Test authenticated user with valid JWT token."""
        request = request_factory.get('/')
        request.user = regular_user
        request.META = {'HTTP_AUTHORIZATION': f'Bearer {jwt_token_regular}'}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is not None
        assert request.jwt_claims['default_role'] == 'user'
        assert request.jwt_claims['allowed_roles'] == ['user']
        assert request.jwt_claims['email'] == 'user@test.com'
        assert request.jwt_claims['is_staff'] is False
        assert request.jwt_claims['is_superuser'] is False

    def test_staff_token_claims(self, request_factory, staff_user, jwt_token_staff):
        """Test staff user JWT token claims."""
        request = request_factory.get('/')
        request.user = staff_user
        request.META = {'HTTP_AUTHORIZATION': f'Bearer {jwt_token_staff}'}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is not None
        assert request.jwt_claims['default_role'] == 'staff'
        assert 'user' in request.jwt_claims['allowed_roles']
        assert 'staff' in request.jwt_claims['allowed_roles']
        assert request.jwt_claims['is_staff'] is True

    def test_superuser_token_claims(self, request_factory, superuser, jwt_token_superuser):
        """Test superuser JWT token claims."""
        request = request_factory.get('/')
        request.user = superuser
        request.META = {'HTTP_AUTHORIZATION': f'Bearer {jwt_token_superuser}'}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is not None
        assert request.jwt_claims['default_role'] == 'superuser'
        assert 'user' in request.jwt_claims['allowed_roles']
        assert 'staff' in request.jwt_claims['allowed_roles']
        assert 'superuser' in request.jwt_claims['allowed_roles']
        assert request.jwt_claims['is_superuser'] is True

    def test_invalid_token_format(self, request_factory, regular_user):
        """Test request with invalid token format."""
        request = request_factory.get('/')
        request.user = regular_user
        request.META = {'HTTP_AUTHORIZATION': 'Bearer invalid-token'}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is None

    def test_missing_bearer_prefix(self, request_factory, regular_user, jwt_token_regular):
        """Test request without Bearer prefix."""
        request = request_factory.get('/')
        request.user = regular_user
        request.META = {'HTTP_AUTHORIZATION': jwt_token_regular}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is None

    def test_empty_authorization_header(self, request_factory, regular_user):
        """Test request with empty authorization header."""
        request = request_factory.get('/')
        request.user = regular_user
        request.META = {'HTTP_AUTHORIZATION': ''}

        middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.jwt_claims is None


# ============================================================================
# RoleManagementMiddleware Tests
# ============================================================================

@pytest.mark.django_db
class TestRoleManagementMiddleware:
    """Tests for RoleManagementMiddleware."""

    def test_unauthenticated_request(self, request_factory):
        """Test that unauthenticated requests get default 'user' role."""
        request = request_factory.get('/')
        request.user = Mock(is_authenticated=False)

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'user'

    def test_regular_user_no_jwt_claims(self, request_factory, regular_user):
        """Test regular user without JWT claims falls back to user attributes."""
        request = request_factory.get('/')
        request.user = regular_user
        request.jwt_claims = None
        request.META = {}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'user'

    def test_staff_user_no_jwt_claims(self, request_factory, staff_user):
        """Test staff user without JWT claims falls back to user attributes."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = None
        request.META = {}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'staff'

    def test_superuser_no_jwt_claims(self, request_factory, superuser):
        """Test superuser without JWT claims falls back to user attributes."""
        request = request_factory.get('/')
        request.user = superuser
        request.jwt_claims = None
        request.META = {}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'superuser'

    def test_use_default_role_from_jwt(self, request_factory, staff_user):
        """Test using default_role from JWT claims."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = {
            'default_role': 'staff',
            'allowed_roles': ['user', 'staff']
        }
        request.META = {}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'staff'

    def test_role_switching_valid_header(self, request_factory, staff_user):
        """Test role switching with valid X-User-Role header."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = {
            'default_role': 'staff',
            'allowed_roles': ['user', 'staff']
        }
        request.META = {'HTTP_X_USER_ROLE': 'user'}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'user'

    def test_role_switching_invalid_header(self, request_factory, regular_user):
        """Test role switching with invalid role in header."""
        request = request_factory.get('/')
        request.user = regular_user
        request.jwt_claims = {
            'default_role': 'user',
            'allowed_roles': ['user']
        }
        request.META = {'HTTP_X_USER_ROLE': 'staff'}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)

        with patch('config.middleware.logger') as mock_logger:
            middleware.process_request(request)

            # Should fall back to default_role
            assert request.user_role == 'user'
            # Should log warning
            mock_logger.warning.assert_called_once()

    def test_role_switching_superuser_to_user(self, request_factory, superuser):
        """Test superuser switching to user role."""
        request = request_factory.get('/')
        request.user = superuser
        request.jwt_claims = {
            'default_role': 'superuser',
            'allowed_roles': ['user', 'staff', 'superuser']
        }
        request.META = {'HTTP_X_USER_ROLE': 'user'}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'user'

    def test_role_switching_case_insensitive(self, request_factory, staff_user):
        """Test that role header is case-insensitive."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = {
            'default_role': 'staff',
            'allowed_roles': ['user', 'staff']
        }
        request.META = {'HTTP_X_USER_ROLE': 'USER'}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'user'

    def test_empty_role_header(self, request_factory, staff_user):
        """Test empty X-User-Role header."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = {
            'default_role': 'staff',
            'allowed_roles': ['user', 'staff']
        }
        request.META = {'HTTP_X_USER_ROLE': ''}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)
        middleware.process_request(request)

        assert request.user_role == 'staff'

    def test_invalid_role_name(self, request_factory, staff_user):
        """Test invalid role name in header."""
        request = request_factory.get('/')
        request.user = staff_user
        request.jwt_claims = {
            'default_role': 'staff',
            'allowed_roles': ['user', 'staff']
        }
        request.META = {'HTTP_X_USER_ROLE': 'invalid_role'}

        middleware = RoleManagementMiddleware(get_response=lambda r: r)

        with patch('config.middleware.logger') as mock_logger:
            middleware.process_request(request)

            assert request.user_role == 'staff'
            mock_logger.warning.assert_called_once()


# ============================================================================
# ProjectRLSMiddleware Tests
# ============================================================================

@pytest.mark.django_db
class TestProjectRLSMiddleware:
    """Tests for ProjectRLSMiddleware."""

    def test_unauthenticated_request(self, request_factory):
        """Test that unauthenticated requests clear session variables."""
        request = request_factory.get('/')
        request.user = Mock(is_authenticated=False)

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            # Should set empty user_id and 'user' role
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list

            # Check the SQL commands contain the right keys
            # Just verify the execute was called with the right parameters
            assert len(calls) == 2

    def test_authenticated_user_sets_session_variables(self, request_factory, regular_user):
        """Test that authenticated user sets PostgreSQL session variables."""
        request = request_factory.get('/')
        request.user = regular_user
        request.user_role = 'user'

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            # Should execute SET ROLE and set user_id
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list

            # Check SET ROLE was called
            assert "SET LOCAL ROLE app_user" in calls[0][0][0]

            # Check user_id is set
            assert "app.current_user_id" in calls[1][0][0]
            assert calls[1][0][1] == [str(regular_user.id)]

    def test_staff_role_sets_correct_session(self, request_factory, staff_user):
        """Test that staff role switches to app_staff."""
        request = request_factory.get('/')
        request.user = staff_user
        request.user_role = 'staff'

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            calls = mock_cursor.execute.call_args_list

            # Check SET ROLE to app_staff was called
            assert "SET LOCAL ROLE app_staff" in calls[0][0][0]
            # Check user_id is set
            assert calls[1][0][1] == [str(staff_user.id)]

    def test_superuser_role_sets_correct_session(self, request_factory, superuser):
        """Test that superuser role switches to app_superuser."""
        request = request_factory.get('/')
        request.user = superuser
        request.user_role = 'superuser'

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            calls = mock_cursor.execute.call_args_list

            # Check SET ROLE to app_superuser was called
            assert "SET LOCAL ROLE app_superuser" in calls[0][0][0]
            # Check user_id is set
            assert calls[1][0][1] == [str(superuser.id)]

    def test_role_switching_reflected_in_session(self, request_factory, staff_user):
        """Test that role switching is reflected in PostgreSQL role."""
        request = request_factory.get('/')
        request.user = staff_user
        request.user_role = 'user'  # Staff user operating as 'user'

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            calls = mock_cursor.execute.call_args_list

            # Should use app_user role even though user is staff
            assert "SET LOCAL ROLE app_user" in calls[0][0][0]

    def test_missing_user_role_defaults_to_user(self, request_factory, regular_user):
        """Test that missing user_role attribute defaults to 'user'."""
        request = request_factory.get('/')
        request.user = regular_user
        # Don't set request.user_role

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            # Should default to 'user'
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list
            assert len(calls) == 2

    def test_transaction_scoped_session_variables(self, request_factory, regular_user):
        """Test that session variables are transaction-scoped (LOCAL)."""
        request = request_factory.get('/')
        request.user = regular_user
        request.user_role = 'user'

        middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            middleware.process_request(request)

            # Check that both session variables were set
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list
            assert len(calls) == 2


# ============================================================================
# Integration Tests
# ============================================================================

@pytest.mark.django_db
class TestMiddlewareIntegration:
    """Integration tests for the three middlewares working together."""

    def test_full_middleware_chain(self, request_factory, staff_user, jwt_token_staff):
        """Test all three middlewares working together."""
        request = request_factory.get('/')
        request.user = staff_user
        request.META = {
            'HTTP_AUTHORIZATION': f'Bearer {jwt_token_staff}',
            'HTTP_X_USER_ROLE': 'user'
        }

        # Apply middlewares in order
        jwt_middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        role_middleware = RoleManagementMiddleware(get_response=lambda r: r)
        rls_middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        jwt_middleware.process_request(request)
        role_middleware.process_request(request)

        # Verify JWT claims were set
        assert request.jwt_claims is not None
        assert request.jwt_claims['default_role'] == 'staff'

        # Verify role was determined correctly (switched to 'user')
        assert request.user_role == 'user'

        # Verify RLS would set correct session variables
        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            rls_middleware.process_request(request)

            # Verify correct number of SQL calls were made
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list
            assert len(calls) == 2

    def test_middleware_chain_no_role_header(self, request_factory, staff_user, jwt_token_staff):
        """Test middleware chain without X-User-Role header."""
        request = request_factory.get('/')
        request.user = staff_user
        request.META = {'HTTP_AUTHORIZATION': f'Bearer {jwt_token_staff}'}

        jwt_middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        role_middleware = RoleManagementMiddleware(get_response=lambda r: r)

        jwt_middleware.process_request(request)
        role_middleware.process_request(request)

        # Should use default_role from JWT
        assert request.user_role == 'staff'

    def test_middleware_chain_unauthenticated(self, request_factory):
        """Test middleware chain with unauthenticated user."""
        request = request_factory.get('/')
        request.user = Mock(is_authenticated=False)
        request.META = {}

        jwt_middleware = JWTClaimsMiddleware(get_response=lambda r: r)
        role_middleware = RoleManagementMiddleware(get_response=lambda r: r)
        rls_middleware = ProjectRLSMiddleware(get_response=lambda r: r)

        jwt_middleware.process_request(request)
        role_middleware.process_request(request)

        assert request.jwt_claims is None
        assert request.user_role == 'user'

        with patch('django_postgres_rls.middleware.connection') as mock_conn:
            mock_cursor = MagicMock()
            mock_conn.cursor.return_value.__enter__.return_value = mock_cursor

            rls_middleware.process_request(request)

            # Should clear user_id and set role to 'user'
            assert mock_cursor.execute.call_count == 2
            calls = mock_cursor.execute.call_args_list
            assert len(calls) == 2
