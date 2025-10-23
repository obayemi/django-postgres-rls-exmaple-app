from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import BuildingViewSet, DeviceViewSet, UserBuildingViewSet

router = DefaultRouter()
router.register(r'buildings', BuildingViewSet, basename='building')
router.register(r'devices', DeviceViewSet, basename='device')
router.register(r'user-buildings', UserBuildingViewSet, basename='user-building')

urlpatterns = [
    path('', include(router.urls)),
]
