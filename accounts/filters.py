from django_filters import rest_framework as filters
from django.contrib.auth import get_user_model

User = get_user_model()


class UserFilter(filters.FilterSet):
    """
    Advanced filterset for User model.
    """
    email = filters.CharFilter(lookup_expr='icontains', help_text='Filter by email (case-insensitive contains)')
    first_name = filters.CharFilter(lookup_expr='icontains', help_text='Filter by first name (case-insensitive contains)')
    last_name = filters.CharFilter(lookup_expr='icontains', help_text='Filter by last name (case-insensitive contains)')
    is_active = filters.BooleanFilter(help_text='Filter by active status')
    is_staff = filters.BooleanFilter(help_text='Filter by staff status')
    is_superuser = filters.BooleanFilter(help_text='Filter by superuser status')

    # Date range filters
    date_joined_after = filters.DateTimeFilter(field_name='date_joined', lookup_expr='gte', help_text='Users joined after this date')
    date_joined_before = filters.DateTimeFilter(field_name='date_joined', lookup_expr='lte', help_text='Users joined before this date')

    # Search across multiple fields
    search = filters.CharFilter(method='filter_search', help_text='Search across email, first name, and last name')

    class Meta:
        model = User
        fields = ['email', 'first_name', 'last_name', 'is_active', 'is_staff', 'is_superuser']

    def filter_search(self, queryset, name, value):
        """
        Custom search method that searches across multiple fields.
        """
        return queryset.filter(
            models.Q(email__icontains=value) |
            models.Q(first_name__icontains=value) |
            models.Q(last_name__icontains=value)
        )


# Import models at the end to avoid circular imports
from django.db import models
