from django.db import models
from django.conf import settings
import uuid


class Building(models.Model):
    """
    Building model to represent physical buildings.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'buildings'
        verbose_name = 'Building'
        verbose_name_plural = 'Buildings'
        ordering = ['name']

    def __str__(self):
        return self.name


class Device(models.Model):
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

    class Meta:
        db_table = 'devices'
        verbose_name = 'Device'
        verbose_name_plural = 'Devices'
        ordering = ['building', 'name']

    def __str__(self):
        return f"{self.name} ({self.building.name})"


class UserBuilding(models.Model):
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

    class Meta:
        db_table = 'user_buildings'
        verbose_name = 'User Building'
        verbose_name_plural = 'User Buildings'
        unique_together = ['user', 'building']
        ordering = ['user', 'building']

    def __str__(self):
        return f"{self.user.email} - {self.building.name}"
