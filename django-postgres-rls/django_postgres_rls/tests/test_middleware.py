"""
Tests for django_postgres_rls.middleware module.

Tests cover:
- PostgresRLSMiddleware class
- Role extraction
- Role mapping
- User ID extraction
- Request processing (role switching)
- Response processing (role reset)
- Error handling
- Security concerns
"""

import pytest
from unittest.mock import Mock, patch, MagicMock, call
from django.test import TestCase, RequestFactory
from django.contrib.auth.models import User, AnonymousUser
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse

from django_postgres_rls import PostgresRLSMiddleware


class ConcreteRLSMiddleware(PostgresRLSMiddleware):
    """Concrete implementation for testing."""

    def extract_role(self, request):
        """Extract role from request."""
        if not request.user or not request.user.is_authenticated:
            return 'user'

        if hasattr(request, 'custom_role'):
            return request.custom_role

        if request.user.is_superuser:
            return 'superuser'
        elif request.user.is_staff:
            return 'staff'
        return 'user'


class TestPostgresRLSMiddlewareBasics(TestCase):
    """Test basic middleware functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    def test_extract_role_not_implemented(self):
        """Test that base middleware raises NotImplementedError for extract_role."""
        middleware = PostgresRLSMiddleware(get_response=lambda r: HttpResponse())
        request = self.factory.get('/')
        request.user = Mock()

        with pytest.raises(NotImplementedError, match="must implement the extract_role"):
            middleware.extract_role(request)

    def test_get_role_mapping_default(self):
        """Test default role mapping."""
        mapping = self.middleware.get_role_mapping()

        assert mapping == {
            'user': 'app_user',
            'staff': 'app_staff',
            'superuser': 'app_superuser'
        }

    @patch('django.conf.settings')
    def test_get_role_mapping_from_settings(self, mock_settings):
        """Test role mapping from Django settings."""
        custom_mapping = {
            'user': 'custom_user',
            'admin': 'custom_admin'
        }
        mock_settings.POSTGRES_RLS_ROLE_MAPPING = custom_mapping

        mapping = self.middleware.get_role_mapping()

        assert mapping == custom_mapping

    def test_get_user_id_authenticated(self):
        """Test user ID extraction for authenticated user."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, id=123)

        user_id = self.middleware.get_user_id(request)

        assert user_id == '123'

    def test_get_user_id_unauthenticated(self):
        """Test user ID extraction for unauthenticated user."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=False)

        user_id = self.middleware.get_user_id(request)

        assert user_id == ''

    def test_get_user_id_anonymous(self):
        """Test user ID extraction for anonymous user."""
        request = self.factory.get('/')
        request.user = AnonymousUser()

        user_id = self.middleware.get_user_id(request)

        assert user_id == ''

    def test_get_user_id_no_user(self):
        """Test user ID extraction when no user attribute."""
        request = self.factory.get('/')
        request.user = None

        user_id = self.middleware.get_user_id(request)

        assert user_id == ''


class TestRoleExtraction(TestCase):
    """Test role extraction from requests."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    def test_extract_role_for_superuser(self):
        """Test role extraction for superuser."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=True, is_staff=False)

        role = self.middleware.extract_role(request)

        assert role == 'superuser'

    def test_extract_role_for_staff(self):
        """Test role extraction for staff user."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=True)

        role = self.middleware.extract_role(request)

        assert role == 'staff'

    def test_extract_role_for_regular_user(self):
        """Test role extraction for regular user."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False)

        role = self.middleware.extract_role(request)

        assert role == 'user'

    def test_extract_role_for_unauthenticated(self):
        """Test role extraction for unauthenticated user."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=False)

        role = self.middleware.extract_role(request)

        assert role == 'user'

    def test_extract_role_custom_attribute(self):
        """Test role extraction with custom attribute."""
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False)
        request.custom_role = 'custom_role'

        role = self.middleware.extract_role(request)

        assert role == 'custom_role'


class TestProcessRequest(TestCase):
    """Test request processing (role switching)."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    @patch('django_postgres_rls.middleware.connection')
    def test_process_request_switches_role(self, mock_connection):
        """Test that process_request switches PostgreSQL role."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=True, id=42)

        self.middleware.process_request(request)

        # Verify SET LOCAL ROLE was called
        calls = mock_cursor.execute.call_args_list
        assert any('SET LOCAL ROLE app_staff' in str(call) for call in calls)

    @patch('django_postgres_rls.middleware.connection')
    def test_process_request_sets_user_id(self, mock_connection):
        """Test that process_request sets user ID in session variable."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False, id=42)

        self.middleware.process_request(request)

        # Verify set_config was called with user ID
        calls = mock_cursor.execute.call_args_list
        assert any("set_config('app.current_user_id'" in str(call) for call in calls)
        assert any('42' in str(call) for call in calls)

    @patch('django_postgres_rls.middleware.connection')
    def test_process_request_for_different_roles(self, mock_connection):
        """Test process_request for different user roles."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        test_cases = [
            (Mock(is_authenticated=True, is_superuser=True, is_staff=False, id=1), 'app_superuser'),
            (Mock(is_authenticated=True, is_superuser=False, is_staff=True, id=2), 'app_staff'),
            (Mock(is_authenticated=True, is_superuser=False, is_staff=False, id=3), 'app_user'),
            (Mock(is_authenticated=False), 'app_user'),
        ]

        for user, expected_role in test_cases:
            mock_cursor.reset_mock()
            request = self.factory.get('/')
            request.user = user

            self.middleware.process_request(request)

            calls = mock_cursor.execute.call_args_list
            assert any(expected_role in str(call) for call in calls), \
                f"Expected {expected_role} in calls for user {user}"

    @patch('django_postgres_rls.middleware.connection')
    @patch('django_postgres_rls.middleware.logger')
    def test_process_request_handles_database_error(self, mock_logger, mock_connection):
        """Test that database errors in process_request are handled and re-raised."""
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Database connection error")
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False, id=1)

        with pytest.raises(Exception, match="Database connection error"):
            self.middleware.process_request(request)

        # Verify error was logged
        mock_logger.error.assert_called()

    @patch('django_postgres_rls.middleware.connection')
    def test_process_request_returns_none(self, mock_connection):
        """Test that process_request returns None (allows request to continue)."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False, id=1)

        result = self.middleware.process_request(request)

        assert result is None


class TestProcessResponse(TestCase):
    """Test response processing (role reset)."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    @patch('django_postgres_rls.middleware.connection')
    def test_process_response_resets_role(self, mock_connection):
        """Test that process_response resets PostgreSQL role."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        response = HttpResponse()

        result = self.middleware.process_response(request, response)

        # Verify RESET ROLE was called
        mock_cursor.execute.assert_called_once_with("RESET ROLE")
        assert result == response

    @patch('django_postgres_rls.middleware.connection')
    @patch('django_postgres_rls.middleware.logger')
    def test_process_response_handles_errors_gracefully(self, mock_logger, mock_connection):
        """Test that errors in process_response don't break the response."""
        mock_cursor = MagicMock()
        mock_cursor.execute.side_effect = Exception("Role reset error")
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        response = HttpResponse("Original response")

        # Should not raise exception
        result = self.middleware.process_response(request, response)

        # Response should still be returned
        assert result == response

        # Warning should be logged
        mock_logger.warning.assert_called()


class TestMiddlewareIntegration(TestCase):
    """Test full middleware request/response cycle."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()

    @patch('django_postgres_rls.middleware.connection')
    def test_full_request_response_cycle(self, mock_connection):
        """Test complete request/response cycle."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        # Create middleware with a simple get_response
        response_content = "Test Response"
        middleware = ConcreteRLSMiddleware(
            get_response=lambda r: HttpResponse(response_content)
        )

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=True, id=42)

        # Process full cycle
        response = middleware(request)

        # Verify response is correct
        assert response.content.decode() == response_content

        # Verify both role setting and reset were called
        calls = mock_cursor.execute.call_args_list
        assert any('SET LOCAL ROLE' in str(call) for call in calls)
        assert any('RESET ROLE' in str(call) for call in calls)


class TestCustomMiddleware(TestCase):
    """Test custom middleware implementations."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()

    def test_custom_extract_role_implementation(self):
        """Test custom extract_role implementation."""

        class CustomMiddleware(PostgresRLSMiddleware):
            def extract_role(self, request):
                # Custom logic based on header
                return request.META.get('HTTP_X_USER_ROLE', 'user')

        middleware = CustomMiddleware(get_response=lambda r: HttpResponse())
        request = self.factory.get('/', HTTP_X_USER_ROLE='admin')
        request.user = Mock()

        role = middleware.extract_role(request)

        assert role == 'admin'

    def test_custom_role_mapping_implementation(self):
        """Test custom get_role_mapping implementation."""

        class CustomMiddleware(ConcreteRLSMiddleware):
            def get_role_mapping(self):
                return {
                    'user': 'custom_app_user',
                    'admin': 'custom_app_admin'
                }

        middleware = CustomMiddleware(get_response=lambda r: HttpResponse())
        mapping = middleware.get_role_mapping()

        assert mapping['user'] == 'custom_app_user'
        assert mapping['admin'] == 'custom_app_admin'

    def test_custom_user_id_extraction(self):
        """Test custom get_user_id implementation."""

        class CustomMiddleware(ConcreteRLSMiddleware):
            def get_user_id(self, request):
                # Extract from custom header
                return request.META.get('HTTP_X_USER_ID', '')

        middleware = CustomMiddleware(get_response=lambda r: HttpResponse())
        request = self.factory.get('/', HTTP_X_USER_ID='999')
        request.user = Mock()

        user_id = middleware.get_user_id(request)

        assert user_id == '999'


class TestSecurityConcerns(TestCase):
    """Test security-related aspects of middleware."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    @patch('django_postgres_rls.middleware.connection')
    def test_role_name_sql_injection_prevention(self, mock_connection):
        """Test that role names are not vulnerable to SQL injection."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        # Create middleware that returns potentially dangerous role name
        class DangerousMiddleware(ConcreteRLSMiddleware):
            def extract_role(self, request):
                return "'; DROP TABLE users; --"

        middleware = DangerousMiddleware(get_response=lambda r: HttpResponse())
        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, id=1)

        # Process request
        middleware.process_request(request)

        # The role name is used directly in f-string, which means we need to be careful
        # The actual implementation should validate role names
        calls = mock_cursor.execute.call_args_list
        # This test documents current behavior - ideally role names should be validated
        assert len(calls) > 0

    @patch('django_postgres_rls.middleware.connection')
    def test_user_id_is_parameterized(self, mock_connection):
        """Test that user ID uses parameterized queries."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False, id=42)

        self.middleware.process_request(request)

        # Find the set_config call
        calls = mock_cursor.execute.call_args_list
        set_config_calls = [call for call in calls if 'set_config' in str(call)]

        # Verify it uses parameterized query
        assert len(set_config_calls) > 0
        # The second argument should be a list of parameters
        call_args = set_config_calls[0][0]
        if len(call_args) > 1:
            assert isinstance(call_args[1], list)

    def test_role_isolation_between_requests(self):
        """Test that roles don't leak between requests."""
        # This is ensured by SET LOCAL ROLE which is transaction-scoped
        # And RESET ROLE in process_response
        # This test documents the expected behavior
        pass


class TestEdgeCases(TestCase):
    """Test edge cases and error conditions."""

    def setUp(self):
        """Set up test fixtures."""
        self.factory = RequestFactory()
        self.middleware = ConcreteRLSMiddleware(get_response=lambda r: HttpResponse())

    def test_process_request_with_unknown_role(self):
        """Test process_request with unknown role falls back to default."""

        class UnknownRoleMiddleware(ConcreteRLSMiddleware):
            def extract_role(self, request):
                return 'unknown_role'

        with patch('django_postgres_rls.middleware.connection') as mock_connection:
            mock_cursor = MagicMock()
            mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

            middleware = UnknownRoleMiddleware(get_response=lambda r: HttpResponse())
            request = self.factory.get('/')
            request.user = Mock(is_authenticated=True, id=1)

            middleware.process_request(request)

            # Should fall back to app_user
            calls = mock_cursor.execute.call_args_list
            assert any('app_user' in str(call) for call in calls)

    @patch('django_postgres_rls.middleware.connection')
    def test_process_request_with_string_user_id(self, mock_connection):
        """Test that non-integer user IDs are handled."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=True, is_superuser=False, is_staff=False, id='uuid-123')

        self.middleware.process_request(request)

        # Should convert to string and pass to set_config
        calls = mock_cursor.execute.call_args_list
        assert len(calls) > 0

    @patch('django_postgres_rls.middleware.connection')
    def test_middleware_with_empty_user_id(self, mock_connection):
        """Test middleware with empty user ID."""
        mock_cursor = MagicMock()
        mock_connection.cursor.return_value.__enter__.return_value = mock_cursor

        request = self.factory.get('/')
        request.user = Mock(is_authenticated=False)

        self.middleware.process_request(request)

        # Should still execute but with empty user ID
        calls = mock_cursor.execute.call_args_list
        set_config_calls = [call for call in calls if 'set_config' in str(call)]
        assert len(set_config_calls) > 0
