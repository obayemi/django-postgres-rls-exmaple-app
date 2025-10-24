"""
PostgreSQL Row-Level Security (RLS) Middleware for Django.

This middleware switches PostgreSQL roles based on user authentication and
sets session variables for RLS policy enforcement.
"""

import logging
from django.db import connection
from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


class PostgresRLSMiddleware(MiddlewareMixin):
    """
    Middleware that switches PostgreSQL roles and sets session variables
    for Row-Level Security enforcement.

    This middleware should be placed after authentication middleware in your
    MIDDLEWARE settings, and after any middleware that sets user roles.

    The middleware performs the following actions:
    1. Calls extract_role() to get the user's role from the request
    2. Maps the role to a PostgreSQL role (app_user, app_staff, app_superuser)
    3. Executes SET ROLE to switch to the appropriate PostgreSQL role
    4. Sets the user ID in a session variable for policy filtering
    5. Resets the role after request processing

    Subclasses must implement the extract_role() method to define how to
    extract the user's role from the request object.

    Example usage:
        class MyRLSMiddleware(PostgresRLSMiddleware):
            def extract_role(self, request):
                if not request.user or not request.user.is_authenticated:
                    return 'user'

                # Check for role switching header
                if hasattr(request, 'user_role'):
                    return request.user_role

                # Default role based on user attributes
                if request.user.is_superuser:
                    return 'superuser'
                elif request.user.is_staff:
                    return 'staff'
                return 'user'

    Configuration:
        POSTGRES_RLS_ROLE_MAPPING (optional): Dict mapping role names to PostgreSQL roles
            Default: {'user': 'app_user', 'staff': 'app_staff', 'superuser': 'app_superuser'}
    """

    def extract_role(self, request):
        """
        Extract the user's role from the request.

        This method must be implemented by subclasses to define how the role
        is determined from the request object.

        Args:
            request: The Django HttpRequest object

        Returns:
            str: The role name (e.g., 'user', 'staff', 'superuser')

        Raises:
            NotImplementedError: This method must be overridden by subclasses
        """
        raise NotImplementedError(
            "Subclasses of PostgresRLSMiddleware must implement the extract_role() method. "
            "This method should return a role string (e.g., 'user', 'staff', 'superuser') "
            "based on the request object."
        )

    def get_role_mapping(self):
        """
        Get the mapping from application roles to PostgreSQL roles.

        Can be overridden to customize role mapping, or configured via
        Django settings POSTGRES_RLS_ROLE_MAPPING.

        Returns:
            dict: Mapping of role names to PostgreSQL role names
        """
        from django.conf import settings

        return getattr(settings, 'POSTGRES_RLS_ROLE_MAPPING', {
            'user': 'app_user',
            'staff': 'app_staff',
            'superuser': 'app_superuser'
        })

    def get_user_id(self, request):
        """
        Extract the user ID from the request.

        Can be overridden to customize user ID extraction.

        Args:
            request: The Django HttpRequest object

        Returns:
            str: The user ID as a string, or empty string if not authenticated
        """
        if request.user and request.user.is_authenticated:
            return str(request.user.id)
        return ''

    def process_request(self, request):
        """
        Switch PostgreSQL role and set user ID before processing the request.

        This method is called before Django processes the request.

        Args:
            request: The Django HttpRequest object

        Returns:
            None
        """
        # Get the role from the subclass implementation
        role = self.extract_role(request)

        # Get the PostgreSQL role mapping
        role_mapping = self.get_role_mapping()
        pg_role = role_mapping.get(role, 'app_user')  # Default to app_user

        # Get the user ID
        user_id = self.get_user_id(request)

        try:
            with connection.cursor() as cursor:
                # Switch to the appropriate PostgreSQL role
                # SET LOCAL ROLE ensures the role change is transaction-scoped
                cursor.execute(f"SET LOCAL ROLE {pg_role}")

                # Set user ID in session variable for policies that need it
                # The 'true' parameter makes it LOCAL (transaction-scoped)
                cursor.execute(
                    "SELECT set_config('app.current_user_id', %s, true)",
                    [user_id]
                )

                logger.debug(f"RLS: Set role={pg_role}, user_id={user_id}")
        except Exception as e:
            logger.error(f"Error setting PostgreSQL role: {e}")
            # Re-raise to ensure the request fails if RLS setup fails
            raise

        return None

    def process_response(self, request, response):
        """
        Reset the PostgreSQL role after request processing.

        This method is called after Django has processed the request.

        Args:
            request: The Django HttpRequest object
            response: The Django HttpResponse object

        Returns:
            HttpResponse: The response object
        """
        try:
            with connection.cursor() as cursor:
                # Reset to default role (usually postgres or the connecting user)
                cursor.execute("RESET ROLE")
        except Exception as e:
            logger.warning(f"Error resetting PostgreSQL role: {e}")
            # Don't fail the response if role reset fails

        return response
