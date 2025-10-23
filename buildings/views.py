from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from .models import Building, Device, UserBuilding
from .serializers import (
    BuildingSerializer,
    BuildingDetailSerializer,
    DeviceSerializer,
    DeviceDetailSerializer,
    UserBuildingSerializer
)
from .filters import BuildingFilter, DeviceFilter, UserBuildingFilter


class BuildingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Building model.
    Provides CRUD operations for buildings.
    """
    queryset = Building.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = BuildingFilter
    search_fields = ['name', 'address']
    ordering_fields = ['name', 'created_at', 'updated_at']
    ordering = ['name']

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return BuildingDetailSerializer
        return BuildingSerializer


class DeviceViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Device model.
    Provides CRUD operations for devices.
    """
    queryset = Device.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = DeviceFilter
    search_fields = ['name', 'device_type', 'serial_number']
    ordering_fields = ['name', 'created_at', 'updated_at', 'building__name']
    ordering = ['building', 'name']

    def get_serializer_class(self):
        if self.action in ['retrieve', 'create', 'update', 'partial_update']:
            return DeviceDetailSerializer
        return DeviceSerializer

    def get_queryset(self):
        """
        Optionally filter devices by building.
        """
        queryset = Device.objects.select_related('building')
        building_id = self.request.query_params.get('building', None)
        if building_id is not None:
            queryset = queryset.filter(building_id=building_id)
        return queryset


class UserBuildingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for UserBuilding model.
    Provides CRUD operations for user-building associations.
    """
    queryset = UserBuilding.objects.all()
    serializer_class = UserBuildingSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = UserBuildingFilter
    search_fields = ['user__email', 'building__name', 'role']
    ordering_fields = ['created_at', 'user__email', 'building__name', 'role']
    ordering = ['user', 'building']

    def get_queryset(self):
        """
        Filter queryset to only allow users to see their own associations
        unless they are staff.
        """
        queryset = UserBuilding.objects.select_related('user', 'building')
        if not self.request.user.is_staff:
            queryset = queryset.filter(user=self.request.user)
        return queryset
