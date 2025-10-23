from rest_framework import serializers
from .models import Building, Device, UserBuilding


class BuildingSerializer(serializers.ModelSerializer):
    """
    Serializer for Building model.
    """
    devices_count = serializers.SerializerMethodField()

    class Meta:
        model = Building
        fields = ['id', 'name', 'address', 'created_at', 'updated_at', 'devices_count']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_devices_count(self, obj):
        return obj.devices.count()


class DeviceSerializer(serializers.ModelSerializer):
    """
    Serializer for Device model.
    """
    building_name = serializers.CharField(source='building.name', read_only=True)

    class Meta:
        model = Device
        fields = ['id', 'name', 'device_type', 'serial_number', 'building', 'building_name', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


class DeviceDetailSerializer(serializers.ModelSerializer):
    """
    Detailed serializer for Device model with nested building info.
    """
    building = BuildingSerializer(read_only=True)
    building_id = serializers.UUIDField(write_only=True)

    class Meta:
        model = Device
        fields = ['id', 'name', 'device_type', 'serial_number', 'building', 'building_id', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def create(self, validated_data):
        building_id = validated_data.pop('building_id')
        validated_data['building_id'] = building_id
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if 'building_id' in validated_data:
            building_id = validated_data.pop('building_id')
            validated_data['building_id'] = building_id
        return super().update(instance, validated_data)


class UserBuildingSerializer(serializers.ModelSerializer):
    """
    Serializer for UserBuilding model.
    """
    user_email = serializers.CharField(source='user.email', read_only=True)
    building_name = serializers.CharField(source='building.name', read_only=True)

    class Meta:
        model = UserBuilding
        fields = ['id', 'user', 'user_email', 'building', 'building_name', 'role', 'created_at']
        read_only_fields = ['id', 'created_at']


class BuildingDetailSerializer(serializers.ModelSerializer):
    """
    Detailed serializer for Building model with nested devices.
    """
    devices = DeviceSerializer(many=True, read_only=True)
    user_buildings = UserBuildingSerializer(many=True, read_only=True)

    class Meta:
        model = Building
        fields = ['id', 'name', 'address', 'created_at', 'updated_at', 'devices', 'user_buildings']
        read_only_fields = ['id', 'created_at', 'updated_at']
