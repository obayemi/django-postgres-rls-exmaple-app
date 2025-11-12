from django.contrib import admin
from .models import Building, Device, UserBuilding


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    """
    Admin configuration for the Building model.
    """
    list_display = ('name', 'address', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('name', 'address')
    readonly_fields = ('id', 'created_at', 'updated_at')
    ordering = ('name',)

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'address')
        }),
        ('Metadata', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    """
    Admin configuration for the Device model.
    """
    list_display = ('name', 'device_type', 'serial_number', 'building', 'created_at', 'updated_at')
    list_filter = ('device_type', 'building', 'created_at', 'updated_at')
    search_fields = ('name', 'serial_number', 'device_type', 'building__name')
    readonly_fields = ('id', 'created_at', 'updated_at')
    ordering = ('building', 'name')

    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'device_type', 'serial_number', 'building')
        }),
        ('Metadata', {
            'fields': ('id', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    autocomplete_fields = ['building']


@admin.register(UserBuilding)
class UserBuildingAdmin(admin.ModelAdmin):
    """
    Admin configuration for the UserBuilding model.
    """
    list_display = ('user', 'building', 'role', 'created_at')
    list_filter = ('role', 'created_at')
    search_fields = ('user__email', 'building__name', 'role')
    readonly_fields = ('id', 'created_at')
    ordering = ('user', 'building')

    fieldsets = (
        ('Association', {
            'fields': ('user', 'building', 'role')
        }),
        ('Metadata', {
            'fields': ('id', 'created_at'),
            'classes': ('collapse',)
        }),
    )

    autocomplete_fields = ['user', 'building']
