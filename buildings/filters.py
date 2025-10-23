from django_filters import rest_framework as filters
from django.db import models
from .models import Building, Device, UserBuilding


class BuildingFilter(filters.FilterSet):
    """
    Advanced filterset for Building model.
    """
    name = filters.CharFilter(lookup_expr='icontains', help_text='Filter by name (case-insensitive contains)')
    address = filters.CharFilter(lookup_expr='icontains', help_text='Filter by address (case-insensitive contains)')

    # Date range filters
    created_after = filters.DateTimeFilter(field_name='created_at', lookup_expr='gte', help_text='Buildings created after this date')
    created_before = filters.DateTimeFilter(field_name='created_at', lookup_expr='lte', help_text='Buildings created before this date')
    updated_after = filters.DateTimeFilter(field_name='updated_at', lookup_expr='gte', help_text='Buildings updated after this date')
    updated_before = filters.DateTimeFilter(field_name='updated_at', lookup_expr='lte', help_text='Buildings updated before this date')

    # Device count filters
    has_devices = filters.BooleanFilter(method='filter_has_devices', help_text='Filter buildings that have devices')
    min_devices = filters.NumberFilter(method='filter_min_devices', help_text='Minimum number of devices')
    max_devices = filters.NumberFilter(method='filter_max_devices', help_text='Maximum number of devices')

    # Search across multiple fields
    search = filters.CharFilter(method='filter_search', help_text='Search across name and address')

    class Meta:
        model = Building
        fields = ['name', 'address']

    def filter_has_devices(self, queryset, name, value):
        """Filter buildings that have or don't have devices."""
        if value:
            return queryset.annotate(device_count=models.Count('devices')).filter(device_count__gt=0)
        else:
            return queryset.annotate(device_count=models.Count('devices')).filter(device_count=0)

    def filter_min_devices(self, queryset, name, value):
        """Filter buildings with at least N devices."""
        return queryset.annotate(device_count=models.Count('devices')).filter(device_count__gte=value)

    def filter_max_devices(self, queryset, name, value):
        """Filter buildings with at most N devices."""
        return queryset.annotate(device_count=models.Count('devices')).filter(device_count__lte=value)

    def filter_search(self, queryset, name, value):
        """Search across name and address fields."""
        return queryset.filter(
            models.Q(name__icontains=value) |
            models.Q(address__icontains=value)
        )


class DeviceFilter(filters.FilterSet):
    """
    Advanced filterset for Device model.
    """
    name = filters.CharFilter(lookup_expr='icontains', help_text='Filter by name (case-insensitive contains)')
    device_type = filters.CharFilter(lookup_expr='icontains', help_text='Filter by device type (case-insensitive contains)')
    serial_number = filters.CharFilter(lookup_expr='icontains', help_text='Filter by serial number (case-insensitive contains)')

    # Building filters
    building = filters.UUIDFilter(field_name='building__id', help_text='Filter by building ID')
    building_name = filters.CharFilter(field_name='building__name', lookup_expr='icontains', help_text='Filter by building name')

    # Date range filters
    created_after = filters.DateTimeFilter(field_name='created_at', lookup_expr='gte', help_text='Devices created after this date')
    created_before = filters.DateTimeFilter(field_name='created_at', lookup_expr='lte', help_text='Devices created before this date')
    updated_after = filters.DateTimeFilter(field_name='updated_at', lookup_expr='gte', help_text='Devices updated after this date')
    updated_before = filters.DateTimeFilter(field_name='updated_at', lookup_expr='lte', help_text='Devices updated before this date')

    # Serial number presence
    has_serial_number = filters.BooleanFilter(method='filter_has_serial_number', help_text='Filter devices with or without serial numbers')

    # Search across multiple fields
    search = filters.CharFilter(method='filter_search', help_text='Search across name, device type, and serial number')

    class Meta:
        model = Device
        fields = ['name', 'device_type', 'serial_number', 'building']

    def filter_has_serial_number(self, queryset, name, value):
        """Filter devices that have or don't have serial numbers."""
        if value:
            return queryset.filter(serial_number__isnull=False).exclude(serial_number='')
        else:
            return queryset.filter(models.Q(serial_number__isnull=True) | models.Q(serial_number=''))

    def filter_search(self, queryset, name, value):
        """Search across name, device type, and serial number fields."""
        return queryset.filter(
            models.Q(name__icontains=value) |
            models.Q(device_type__icontains=value) |
            models.Q(serial_number__icontains=value)
        )


class UserBuildingFilter(filters.FilterSet):
    """
    Advanced filterset for UserBuilding model.
    """
    user = filters.UUIDFilter(field_name='user__id', help_text='Filter by user ID')
    user_email = filters.CharFilter(field_name='user__email', lookup_expr='icontains', help_text='Filter by user email')
    building = filters.UUIDFilter(field_name='building__id', help_text='Filter by building ID')
    building_name = filters.CharFilter(field_name='building__name', lookup_expr='icontains', help_text='Filter by building name')
    role = filters.CharFilter(lookup_expr='icontains', help_text='Filter by role (case-insensitive contains)')

    # Date range filters
    created_after = filters.DateTimeFilter(field_name='created_at', lookup_expr='gte', help_text='Associations created after this date')
    created_before = filters.DateTimeFilter(field_name='created_at', lookup_expr='lte', help_text='Associations created before this date')

    # Role presence
    has_role = filters.BooleanFilter(method='filter_has_role', help_text='Filter associations with or without roles')

    # Search across multiple fields
    search = filters.CharFilter(method='filter_search', help_text='Search across user email, building name, and role')

    class Meta:
        model = UserBuilding
        fields = ['user', 'building', 'role']

    def filter_has_role(self, queryset, name, value):
        """Filter associations that have or don't have roles assigned."""
        if value:
            return queryset.exclude(role='')
        else:
            return queryset.filter(role='')

    def filter_search(self, queryset, name, value):
        """Search across user email, building name, and role fields."""
        return queryset.filter(
            models.Q(user__email__icontains=value) |
            models.Q(building__name__icontains=value) |
            models.Q(role__icontains=value)
        )
