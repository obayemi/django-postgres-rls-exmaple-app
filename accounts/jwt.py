"""
Custom JWT token serializers and claims.
Adds role information to JWT tokens.
"""
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Custom JWT serializer that adds role information to the token.

    Adds:
    - default_role: The user's default role ('user', 'staff', or 'superuser')
    - allowed_roles: List of roles the user can switch to
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Determine available roles based on user permissions
        allowed_roles = ['user']  # All users have 'user' role

        if user.is_staff:
            allowed_roles.append('staff')

        if user.is_superuser:
            allowed_roles.append('superuser')

        # Set default role based on highest privilege
        if user.is_superuser:
            default_role = 'superuser'
        elif user.is_staff:
            default_role = 'staff'
        else:
            default_role = 'user'

        # Add custom claims
        token['default_role'] = default_role
        token['allowed_roles'] = allowed_roles
        token['email'] = user.email
        token['is_staff'] = user.is_staff
        token['is_superuser'] = user.is_superuser

        return token


class CustomTokenObtainPairView(TokenObtainPairView):
    """
    Custom token view that uses our custom serializer.
    """
    serializer_class = CustomTokenObtainPairSerializer
