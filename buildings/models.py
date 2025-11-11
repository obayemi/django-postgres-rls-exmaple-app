from django.db import models
from django.conf import settings
from django.db.models import Q
from django_postgres_rls import RLSModel, RlsPolicy, PolicyCommand, CurrentUserId
import uuid


class Building(RLSModel, models.Model):
    """
    Building model to represent physical buildings.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # RLS Policies using django-postgres-rls (defined as class attribute)
    rls_policies = [
        # Superusers have full access to all buildings
        RlsPolicy(
            role_name='app_superuser',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Staff have full access to all buildings
        RlsPolicy(
            role_name='app_staff',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Regular users can only see buildings they have access to via user_buildings
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.SELECT,
            using="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = buildings.id
            )""",
        ),
    ]

    class Meta:
        db_table = 'buildings'
        verbose_name = 'Building'
        verbose_name_plural = 'Buildings'
        ordering = ['name']

    def __str__(self):
        return self.name


class Device(RLSModel, models.Model):
    """
    Device model to represent devices within buildings.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    device_type = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, unique=True, blank=True, null=True)
    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name='devices'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # RLS Policies using django-postgres-rls (defined as class attribute)
    rls_policies = [
        # Superusers have full access to all devices
        RlsPolicy(
            role_name='app_superuser',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Staff have full access to all devices
        RlsPolicy(
            role_name='app_staff',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Regular users can SELECT devices in buildings they have access to
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.SELECT,
            using="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = devices.building_id
            )""",
        ),
        # Regular users can INSERT devices in buildings they have access to
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.INSERT,
            with_check="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = devices.building_id
            )""",
        ),
        # Regular users can UPDATE devices in buildings they have access to
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.UPDATE,
            using="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = devices.building_id
            )""",
            with_check="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = devices.building_id
            )""",
        ),
        # Regular users can DELETE devices in buildings they have access to
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.DELETE,
            using="""EXISTS(
                SELECT 1 FROM user_buildings
                WHERE user_id = current_setting('app.current_user_id', false)::uuid
                AND building_id = devices.building_id
            )""",
        ),
    ]

    class Meta:
        db_table = 'devices'
        verbose_name = 'Device'
        verbose_name_plural = 'Devices'
        ordering = ['building', 'name']

    def __str__(self):
        return f"{self.name} ({self.building.name})"


class UserBuilding(RLSModel, models.Model):
    """
    Association model to link Users to Buildings.
    Allows tracking which users have access to which buildings.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='user_buildings'
    )
    building = models.ForeignKey(
        Building,
        on_delete=models.CASCADE,
        related_name='user_buildings'
    )
    role = models.CharField(
        max_length=50,
        blank=True,
        help_text="User's role in this building (e.g., admin, manager, viewer)"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # RLS Policies using django-postgres-rls (defined as class attribute)
    rls_policies = [
        # Superusers have full access to all user-building associations
        RlsPolicy(
            role_name='app_superuser',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Staff have full access to all user-building associations
        RlsPolicy(
            role_name='app_staff',
            command=PolicyCommand.ALL,
            using='true',
        ),
        # Regular users can only see their own building associations
        RlsPolicy(
            role_name='app_user',
            command=PolicyCommand.SELECT,
            using=Q(user_id=CurrentUserId(output_field=models.UUIDField())),
        ),
    ]

    class Meta:
        db_table = 'user_buildings'
        verbose_name = 'User Building'
        verbose_name_plural = 'User Buildings'
        unique_together = ['user', 'building']
        ordering = ['user', 'building']

    def __str__(self):
        return f"{self.user.email} - {self.building.name}"
