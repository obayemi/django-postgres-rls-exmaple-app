"""
PostgreSQL Row-Level Security (RLS) Middleware for Django.

This middleware switches PostgreSQL roles based on user authentication and
sets session variables for RLS policy enforcement.
"""

import logging
import re
from contextlib import contextmanager
from django.db import connection
from django.utils.deprecation import MiddlewareMixin
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)
audit_logger = logging.getLogger('django_postgres_rls.audit')


def _execute_set_role(cursor, pg_role, user_id=None, session_uid_variable='app.current_user_id'):
    """
    Execute SQL to set PostgreSQL role and optionally user ID.

    This is shared core logic used by both the middleware and context manager.

    Args:
        cursor: Database cursor
        pg_role: PostgreSQL role name (must be already validated)
        user_id: Optional user ID to set in session variable
        session_uid_variable: Session variable name for user ID

    Raises:
        Exception: If SQL execution fails
    """
    from psycopg2 import sql

    # Switch to the appropriate PostgreSQL role using safe identifier quoting
    # SET LOCAL ROLE ensures the role change is transaction-scoped
    cursor.execute(
        sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(pg_role))
    )

    # Set user ID in session variable if provided
    if user_id is not None and user_id != '':
        cursor.execute(
            sql.SQL("SELECT set_config({}, %s, true)").format(
                sql.Literal(session_uid_variable)
            ),
            [user_id]
        )

    logger.debug(f"RLS: Set role={pg_role}, user_id={user_id if user_id else 'none'}")


def _execute_reset_role(cursor):
    """
    Execute SQL to reset PostgreSQL role.

    This is shared core logic used by both the middleware and context manager.

    Args:
        cursor: Database cursor

    Raises:
        Exception: If SQL execution fails
    """
    cursor.execute("RESET ROLE")
    logger.debug("RLS: Role reset")


def _validate_role_name(role_name, valid_roles):
    """
    Validate that a PostgreSQL role is in the whitelist.

    This is shared validation logic used by both the middleware and context manager.

    Args:
        role_name: PostgreSQL role name to validate
        valid_roles: Set/frozenset of valid role names

    Raises:
        ValueError: If role is not in whitelist or is invalid

    Returns:
        str: The validated role name
    """
    if not role_name:
        raise ValueError("PostgreSQL role cannot be empty")

    if role_name not in valid_roles:
        logger.error(
            f"Invalid PostgreSQL role attempted: '{role_name}'. "
            f"Valid roles: {', '.join(sorted(valid_roles))}"
        )
        raise ValueError(
            f"Invalid PostgreSQL role: '{role_name}'. "
            f"Role must be one of: {', '.join(sorted(valid_roles))}"
        )

    return role_name


def _sanitize_user_id(user_id):
    """
    Sanitize user ID to prevent SQL injection.

    This is shared sanitization logic used by both the middleware and context manager.

    Args:
        user_id: Raw user ID value

    Returns:
        str: Sanitized user ID as string, or empty string if invalid
    """
    if user_id is None or user_id == '':
        return ''

    # Convert to string and validate it's a reasonable value
    user_id_str = str(user_id)

    # Check for reasonable length (prevent extremely long values)
    if len(user_id_str) > 255:
        logger.warning(f"User ID too long (>{255} chars), truncating")
        user_id_str = user_id_str[:255]

    # For security, only allow alphanumeric, hyphens, and underscores
    # This covers UUIDs, integers, and most common ID formats
    if not re.match(r'^[a-zA-Z0-9_-]+$', user_id_str):
        logger.warning(
            f"User ID contains invalid characters: '{user_id_str}'. "
            f"Only alphanumeric, hyphens, and underscores are allowed."
        )
        # Remove invalid characters
        user_id_str = re.sub(r'[^a-zA-Z0-9_-]', '', user_id_str)

    return user_id_str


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

        POSTGRES_RLS_VALID_ROLES (optional): Frozenset or list of valid PostgreSQL roles
            If not provided, roles from POSTGRES_RLS_ROLE_MAPPING are used
            Example: frozenset(['app_user', 'app_staff', 'app_superuser'])

        POSTGRES_RLS_SESSION_UID_VARIABLE (optional): Session variable name for user ID
            Default: 'app.current_user_id'

        POSTGRES_RLS_ENABLE_AUDIT_LOG (optional): Enable audit logging of role switches
            Default: False
    """

    def __init__(self, get_response):
        """
        Initialize the middleware and validate configuration.

        Args:
            get_response: The next middleware or view in the chain

        Raises:
            ImproperlyConfigured: If configuration is invalid
        """
        super().__init__(get_response)
        self._load_configuration()
        self._validate_configuration()

    def _load_configuration(self):
        """Load configuration from Django settings."""
        from django.conf import settings

        # Load role mapping
        self.role_mapping = getattr(settings, 'POSTGRES_RLS_ROLE_MAPPING', {
            'user': 'app_user',
            'staff': 'app_staff',
            'superuser': 'app_superuser'
        })

        # Load valid roles (whitelist)
        # Use hasattr to distinguish between "not set" and "set to empty"
        if hasattr(settings, 'POSTGRES_RLS_VALID_ROLES'):
            valid_roles_setting = settings.POSTGRES_RLS_VALID_ROLES
            self.valid_roles = frozenset(valid_roles_setting) if valid_roles_setting else frozenset()
        else:
            # Use roles from mapping as valid roles if not explicitly set
            self.valid_roles = frozenset(self.role_mapping.values())

        # Load session variable name
        self.session_uid_variable = getattr(
            settings,
            'POSTGRES_RLS_SESSION_UID_VARIABLE',
            'app.current_user_id'
        )

        # Load audit logging flag
        self.enable_audit_log = getattr(
            settings,
            'POSTGRES_RLS_ENABLE_AUDIT_LOG',
            False
        )

    def _validate_configuration(self):
        """
        Validate the loaded configuration.

        Raises:
            ImproperlyConfigured: If configuration is invalid
        """
        if not self.valid_roles:
            raise ImproperlyConfigured(
                "POSTGRES_RLS_VALID_ROLES cannot be empty. "
                "Define valid PostgreSQL roles in settings."
            )

        # Validate that all role names are non-empty strings
        for role in self.valid_roles:
            if not role or not isinstance(role, str):
                raise ImproperlyConfigured(
                    f"Invalid role in POSTGRES_RLS_VALID_ROLES: {role!r}. "
                    f"All roles must be non-empty strings."
                )

        # Validate session variable name format (schema.variable)
        if not self.session_uid_variable or '.' not in self.session_uid_variable:
            raise ImproperlyConfigured(
                f"Invalid session variable name: '{self.session_uid_variable}'. "
                f"Must be in format 'schema.variable' (e.g., 'app.current_user_id')"
            )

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

    def _validate_role(self, pg_role):
        """
        Validate that a PostgreSQL role is in the whitelist.

        Delegates to the module-level function for consistency.

        Args:
            pg_role: PostgreSQL role name to validate

        Raises:
            ValueError: If role is not in whitelist or is invalid

        Returns:
            str: The validated role name
        """
        return _validate_role_name(pg_role, self.valid_roles)

    def _sanitize_user_id(self, user_id):
        """
        Sanitize user ID to prevent SQL injection.

        Delegates to the module-level function for consistency.

        Args:
            user_id: Raw user ID value

        Returns:
            str: Sanitized user ID as string, or empty string if invalid
        """
        return _sanitize_user_id(user_id)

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
            user_id = getattr(request.user, 'id', None)
            return self._sanitize_user_id(user_id)
        return ''

    def _audit_log(self, action, pg_role, user_id, request=None, error=None):
        """
        Log role switching actions for audit trail.

        Args:
            action: Action being performed (e.g., 'role_switch', 'role_reset')
            pg_role: PostgreSQL role name
            user_id: User ID
            request: Optional Django request object
            error: Optional error message
        """
        if not self.enable_audit_log:
            return

        log_data = {
            'action': action,
            'pg_role': pg_role,
            'user_id': user_id,
        }

        if request:
            log_data.update({
                'path': request.path,
                'method': request.method,
                'remote_addr': request.META.get('REMOTE_ADDR'),
                'user_agent': request.META.get('HTTP_USER_AGENT'),
            })

        if error:
            log_data['error'] = str(error)
            audit_logger.error(f"RLS Audit: {log_data}")
        else:
            audit_logger.info(f"RLS Audit: {log_data}")

    def _set_role_sql(self, cursor, pg_role, user_id=None):
        """
        Execute SQL to set PostgreSQL role and optionally user ID.

        Delegates to the module-level function with the configured session variable.

        Args:
            cursor: Database cursor
            pg_role: PostgreSQL role name (must be already validated)
            user_id: Optional user ID to set in session variable

        Raises:
            Exception: If SQL execution fails
        """
        _execute_set_role(cursor, pg_role, user_id, self.session_uid_variable)

    def _reset_role_sql(self, cursor):
        """
        Execute SQL to reset PostgreSQL role.

        Delegates to the module-level function.

        Args:
            cursor: Database cursor

        Raises:
            Exception: If SQL execution fails
        """
        _execute_reset_role(cursor)

    def process_request(self, request):
        """
        Switch PostgreSQL role and set user ID before processing the request.

        This method is called before Django processes the request.

        Args:
            request: The Django HttpRequest object

        Returns:
            None

        Raises:
            ValueError: If role validation fails
            ImproperlyConfigured: If configuration is invalid
        """
        # Get the role from the subclass implementation
        role = self.extract_role(request)

        # Map to PostgreSQL role
        pg_role = self.role_mapping.get(role, 'app_user')  # Default to app_user

        # Validate the role is in whitelist
        try:
            pg_role = self._validate_role(pg_role)
        except ValueError as e:
            self._audit_log('role_validation_failed', pg_role, '', request, error=e)
            raise

        # Get and sanitize user ID
        user_id = self.get_user_id(request)

        try:
            with connection.cursor() as cursor:
                # Use shared SQL execution logic
                self._set_role_sql(cursor, pg_role, user_id)
                self._audit_log('role_switch', pg_role, user_id, request)

        except Exception as e:
            logger.error(f"Error setting PostgreSQL role: {e}")
            self._audit_log('role_switch_failed', pg_role, user_id, request, error=e)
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
        self._reset_role(request)
        return response

    def process_exception(self, request, exception):
        """
        Reset the PostgreSQL role when an exception occurs.

        This ensures the role is reset even if the view raises an exception,
        preventing role leakage in connection pools.

        Args:
            request: The Django HttpRequest object
            exception: The exception that was raised

        Returns:
            None (doesn't suppress the exception)
        """
        self._reset_role(request)
        return None  # Don't suppress the exception

    def _reset_role(self, request=None):
        """
        Helper method to reset the PostgreSQL role.

        Args:
            request: Optional Django request object for audit logging
        """
        try:
            with connection.cursor() as cursor:
                # Use shared SQL execution logic
                self._reset_role_sql(cursor)
                if self.enable_audit_log:
                    self._audit_log('role_reset', '', '', request)
        except Exception as e:
            logger.warning(f"Error resetting PostgreSQL role: {e}")
            if self.enable_audit_log:
                self._audit_log('role_reset_failed', '', '', request, error=e)
            # Don't fail the response if role reset fails


@contextmanager
def rls_role(role_name, user_id=None, session_uid_variable='app.current_user_id', valid_roles=None):
    """
    Context manager for explicit PostgreSQL role switching with RLS.

    This allows you to temporarily switch to a specific PostgreSQL role
    and optionally set a user ID for the duration of a code block.

    Uses the same core SQL execution logic as the middleware for consistency.

    Args:
        role_name: PostgreSQL role name to switch to
        user_id: Optional user ID to set in session variable
        session_uid_variable: Session variable name for user ID (default: 'app.current_user_id')
        valid_roles: Optional set/list of valid roles for validation
                     If None, no validation is performed

    Yields:
        None

    Raises:
        ValueError: If role_name is not in valid_roles (when provided)
        ImproperlyConfigured: If configuration is invalid

    Example:
        # Basic usage
        with rls_role('app_user'):
            # All queries here execute as app_user
            MyModel.objects.all()

        # With user ID
        with rls_role('app_user', user_id=123):
            # Queries execute as app_user with user_id=123 in session
            MyModel.objects.filter(owner_id=123)

        # With validation
        valid_roles = {'app_user', 'app_staff', 'app_superuser'}
        with rls_role('app_user', valid_roles=valid_roles):
            MyModel.objects.all()
    """
    # Validate role if valid_roles provided - use shared validation logic
    if valid_roles is not None:
        role_name = _validate_role_name(role_name, valid_roles)

    # Sanitize user_id - use shared sanitization logic
    user_id_str = _sanitize_user_id(user_id)

    cursor = None
    try:
        cursor = connection.cursor()

        # Use shared SQL execution logic for consistency with middleware
        _execute_set_role(cursor, role_name, user_id_str, session_uid_variable)
        logger.debug(f"RLS Context: Role set via shared logic")

        yield

    finally:
        # Always reset role when exiting context
        if cursor:
            try:
                # Use shared SQL execution logic
                _execute_reset_role(cursor)
                logger.debug("RLS Context: Role reset via shared logic")
            except Exception as e:
                logger.warning(f"Error resetting role in context manager: {e}")
            finally:
                cursor.close()
