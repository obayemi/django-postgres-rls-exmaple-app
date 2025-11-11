"""
Middleware for JWT claims parsing, role management, and PostgreSQL RLS.

This module contains three middlewares:
1. JWTClaimsMiddleware - Parses JWT token and adds claims to request
2. RoleManagementMiddleware - Determines user role from claims and headers
3. ProjectRLSMiddleware - Sets PostgreSQL session variables for RLS
"""
from django.utils.deprecation import MiddlewareMixin
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken
from django_postgres_rls import PostgresRLSMiddleware
import logging

logger = logging.getLogger(__name__)


class JWTClaimsMiddleware(MiddlewareMixin):
    """
    Middleware to parse JWT token and add claims to request.

    Extracts JWT token from Authorization header, validates it,
    and adds the claims to request.jwt_claims for use by other middlewares.

    Attributes added to request:
        jwt_claims (dict): JWT token claims including:
            - default_role (str): User's default role
            - allowed_roles (list): List of roles user can switch to
            - user_id (str): User's UUID
            - email (str): User's email
            - is_staff (bool): Whether user is staff
            - is_superuser (bool): Whether user is superuser
    """

    def process_request(self, request):
        """
        Parse JWT token and add claims to request.
        """
        # Initialize jwt_claims as None
        request.jwt_claims = None

        # Only process if user is authenticated
        if not (request.user and request.user.is_authenticated):
            return None

        # Try to extract JWT token data
        jwt_data = self._extract_jwt_data(request)

        if jwt_data:
            request.jwt_claims = jwt_data
            logger.debug(f"JWT claims added to request: default_role={jwt_data.get('default_role')}, "
                        f"allowed_roles={jwt_data.get('allowed_roles')}")
        else:
            logger.debug("No JWT claims found in request")

        return None

    def _extract_jwt_data(self, request):
        """
        Extract JWT token data from the request.

        Returns:
            dict: JWT payload data or None if extraction fails
        """
        try:
            # Get the JWT token from Authorization header
            auth_header = request.headers.get('Authorization', '')

            if not auth_header.startswith('Bearer '):
                return None

            # Use DRF's JWT authentication to validate and decode token
            jwt_auth = JWTAuthentication()

            # Extract token
            token = auth_header.split(' ')[1]

            # Validate and decode token
            validated_token = jwt_auth.get_validated_token(token)

            # Return all relevant claims
            return {
                'default_role': validated_token.get('default_role', 'user'),
                'allowed_roles': validated_token.get('allowed_roles', ['user']),
                'user_id': validated_token.get('user_id'),
                'email': validated_token.get('email'),
                'is_staff': validated_token.get('is_staff', False),
                'is_superuser': validated_token.get('is_superuser', False),
            }

        except (InvalidToken, IndexError, AttributeError) as e:
            logger.debug(f"Could not extract JWT data: {e}")
            return None


class RoleManagementMiddleware(MiddlewareMixin):
    """
    Middleware to determine user role from JWT claims and HTTP headers.

    Reads JWT claims from request.jwt_claims (set by JWTClaimsMiddleware)
    and X-User-Role header to determine the active role.

    Role selection priority:
    1. X-User-Role header (if valid and in allowed_roles)
    2. JWT default_role
    3. Fallback based on user attributes
    4. 'anonymous' for unauthenticated users

    Attributes added to request:
        user_role (str): The active role ('anonymous', 'user', 'staff', or 'superuser')
    """

    def process_request(self, request):
        """
        Determine user role and add it to request.
        """
        if request.user and request.user.is_authenticated:
            role = self._get_user_role(request)
            request.user_role = role
            logger.debug(f"User role set: {role}")
        else:
            # For unauthenticated requests, use 'anonymous' role
            request.user_role = 'anonymous'

        return None

    def _get_user_role(self, request):
        """
        Determine the role to use for this request.

        Priority:
        1. X-User-Role header (if valid and allowed)
        2. JWT default_role
        3. Fallback based on user attributes
        """
        # Get requested role from header
        requested_role = request.headers.get('X-User-Role', '').lower()

        # Check if JWT claims are available
        jwt_claims = getattr(request, 'jwt_claims', None)

        if jwt_claims:
            default_role = jwt_claims.get('default_role', 'user')
            allowed_roles = jwt_claims.get('allowed_roles', ['user'])

            # If a role is requested via header, validate it
            if requested_role and requested_role in allowed_roles:
                logger.debug(f"Using requested role: {requested_role}")
                return requested_role
            elif requested_role and requested_role not in allowed_roles:
                # Log warning but continue with default role
                logger.warning(
                    f"User requested role '{requested_role}' but only has access to {allowed_roles}. "
                    f"Using default role '{default_role}'"
                )

            # Use default role from JWT
            return default_role

        # Fallback: determine role from user attributes
        if hasattr(request.user, 'is_superuser') and request.user.is_superuser:
            return 'superuser'
        elif hasattr(request.user, 'is_staff') and request.user.is_staff:
            return 'staff'
        else:
            return 'user'


class ProjectRLSMiddleware(PostgresRLSMiddleware):
    """
    Project-specific implementation of PostgreSQL RLS middleware.

    Reads user role from request.user_role (set by RoleManagementMiddleware)
    and uses django-postgres-rls package to switch PostgreSQL roles.

    Dependencies:
    - Must run after RoleManagementMiddleware
    """

    def extract_role(self, request):
        """
        Extract the user's role from the request.

        Returns the role set by RoleManagementMiddleware, or 'anonymous' as default.

        Args:
            request: The Django HttpRequest object

        Returns:
            str: The role name ('anonymous', 'user', 'staff', or 'superuser')
        """
        # Get role from request (set by RoleManagementMiddleware)
        return getattr(request, 'user_role', 'anonymous')

    def get_user_id(self, request):
        """
        Extract the user ID from the request.

        Returns a valid UUID string. For unauthenticated users, returns
        the zero UUID to avoid PostgreSQL casting errors.

        Args:
            request: The Django HttpRequest object

        Returns:
            str: The user ID as a UUID string
        """
        if request.user and request.user.is_authenticated:
            return str(request.user.id)
        # Return zero UUID for unauthenticated users instead of empty string
        return '00000000-0000-0000-0000-000000000000'
