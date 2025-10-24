"""
API Integration Tests for Row-Level Security (RLS) enforcement.

These tests verify that RLS policies correctly restrict data access
at the API level based on user roles and building associations.

Requirements:
- PostgreSQL database (RLS is PostgreSQL-specific)
- Run with: pytest -c pytest-integration.ini buildings/test_api_rls.py
"""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken
from buildings.models import Building, Device, UserBuilding

User = get_user_model()


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def api_client():
    """Return a REST framework API client."""
    return APIClient()


@pytest.fixture
def regular_user(db):
    """Create a regular user (no staff/superuser privileges)."""
    return User.objects.create_user(
        email='user@example.com',
        password='password123',
        is_staff=False,
        is_superuser=False
    )


@pytest.fixture
def another_user(db):
    """Create another regular user for testing isolation."""
    return User.objects.create_user(
        email='another@example.com',
        password='password123',
        is_staff=False,
        is_superuser=False
    )


@pytest.fixture
def staff_user(db):
    """Create a staff user."""
    return User.objects.create_user(
        email='staff@example.com',
        password='password123',
        is_staff=True,
        is_superuser=False
    )


@pytest.fixture
def superuser(db):
    """Create a superuser."""
    return User.objects.create_user(
        email='admin@example.com',
        password='password123',
        is_staff=True,
        is_superuser=True
    )


@pytest.fixture
def building_accessible(db):
    """Create a building that will be accessible to regular_user."""
    return Building.objects.create(
        name='Accessible Building',
        address='123 Main St'
    )


@pytest.fixture
def building_not_accessible(db):
    """Create a building that will NOT be accessible to regular_user."""
    return Building.objects.create(
        name='Restricted Building',
        address='456 Private St'
    )


@pytest.fixture
def device_accessible(db, building_accessible):
    """Create a device in the accessible building."""
    return Device.objects.create(
        name='Accessible Device',
        device_type='sensor',
        serial_number='ACC-001',
        building=building_accessible
    )


@pytest.fixture
def device_not_accessible(db, building_not_accessible):
    """Create a device in the restricted building."""
    return Device.objects.create(
        name='Restricted Device',
        device_type='sensor',
        serial_number='RES-001',
        building=building_not_accessible
    )


@pytest.fixture
def user_building_association(db, regular_user, building_accessible):
    """Create association between regular_user and accessible building."""
    return UserBuilding.objects.create(
        user=regular_user,
        building=building_accessible,
        role='member'
    )


@pytest.fixture
def another_user_building_association(db, another_user, building_not_accessible):
    """Create association between another_user and restricted building."""
    return UserBuilding.objects.create(
        user=another_user,
        building=building_not_accessible,
        role='member'
    )


def get_jwt_token(user):
    """Generate JWT token with custom claims for a user."""
    token = AccessToken.for_user(user)

    # Add custom claims
    allowed_roles = ['user']
    if user.is_staff:
        allowed_roles.append('staff')
    if user.is_superuser:
        allowed_roles.append('superuser')

    token['default_role'] = 'superuser' if user.is_superuser else ('staff' if user.is_staff else 'user')
    token['allowed_roles'] = allowed_roles
    token['email'] = user.email
    token['is_staff'] = user.is_staff
    token['is_superuser'] = user.is_superuser

    return str(token)


def authenticate_client(client, user, role=None):
    """
    Authenticate API client with user's JWT token.

    Args:
        client: APIClient instance
        user: User to authenticate as
        role: Optional role to switch to via X-User-Role header
    """
    token = get_jwt_token(user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    if role:
        client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {token}',
            HTTP_X_USER_ROLE=role
        )


# ============================================================================
# Building API Tests - User Role
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestBuildingAPIUserRole:
    """Test Building API with regular user role."""

    def test_rls_is_enabled_on_tables(self):
        """Test that RLS is actually enabled on all tables."""
        from django.db import connection

        with connection.cursor() as cursor:
            # Check if RLS and FORCE RLS are enabled on each table
            cursor.execute("""
                SELECT tablename, rowsecurity, relforcerowsecurity
                FROM pg_tables
                JOIN pg_class ON pg_tables.tablename = pg_class.relname
                WHERE schemaname = 'public'
                AND tablename IN ('buildings', 'devices', 'user_buildings', 'users')
            """)
            results = {row[0]: {'rls': row[1], 'force_rls': row[2]} for row in cursor.fetchall()}

            for table in ['buildings', 'devices', 'user_buildings', 'users']:
                assert results.get(table, {}).get('rls'), f"RLS not enabled on {table} table"
                assert results.get(table, {}).get('force_rls'), f"FORCE RLS not enabled on {table} table"

    def test_rls_policies_exist(self):
        """Test that RLS policies exist for user role."""
        from django.db import connection

        with connection.cursor() as cursor:
            # Check for user role policies on buildings
            cursor.execute("""
                SELECT policyname
                FROM pg_policies
                WHERE tablename = 'buildings'
                AND policyname LIKE '%user%'
            """)
            policies = [row[0] for row in cursor.fetchall()]

            assert len(policies) > 0, "No user role policies found on buildings table"
            # Check for policies assigned to app_user, app_staff, or app_superuser roles
            assert any('user' in p for p in policies), f"No user policy found. Found: {policies}"

    def test_database_user_permissions(self):
        """Test database user role and whether it bypasses RLS."""
        from django.db import connection

        with connection.cursor() as cursor:
            # Check current database user
            cursor.execute("SELECT current_user, usesuper FROM pg_user WHERE usename = current_user")
            username, is_super = cursor.fetchone()

            # Check if user is table owner (which also bypasses RLS)
            cursor.execute("""
                SELECT tableowner
                FROM pg_tables
                WHERE tablename = 'buildings'
            """)
            table_owner = cursor.fetchone()[0]

            print(f"\nDatabase user: {username}")
            print(f"Is superuser: {is_super}")
            print(f"Table owner: {table_owner}")
            print(f"User is table owner: {username == table_owner}")

            # PostgreSQL bypasses RLS for superusers and table owners
            if is_super or username == table_owner:
                pytest.skip(f"Database user '{username}' bypasses RLS (superuser={is_super}, owner={username == table_owner}). RLS cannot be tested with this database configuration.")

    def test_rls_filters_buildings_at_database_level(self, regular_user, building_accessible, building_not_accessible, user_building_association, another_user_building_association):
        """Test that RLS filters buildings at the database level."""
        from django.db import connection

        # Switch to app_user role and set user ID (like middleware does)
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL ROLE app_user")
            cursor.execute("SELECT set_config('app.current_user_id', %s, false)", [str(regular_user.id)])

            # Query buildings - should only see accessible one
            cursor.execute("SELECT COUNT(*) FROM buildings")
            count = cursor.fetchone()[0]

            # Should only see 1 building (the accessible one)
            assert count == 1, f"Expected 1 building, but RLS allowed {count} buildings"

            cursor.execute("SELECT name FROM buildings")
            buildings = [row[0] for row in cursor.fetchall()]
            assert 'Accessible Building' in buildings
            assert 'Restricted Building' not in buildings

            # Reset role
            cursor.execute("RESET ROLE")

    def test_user_can_see_accessible_building(
        self, api_client, regular_user, building_accessible, user_building_association
    ):
        """Regular user can see buildings they have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Building'

    def test_user_cannot_see_restricted_building(
        self, api_client, regular_user, building_accessible, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """Regular user cannot see buildings they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Building'
        # Should NOT see "Restricted Building"

    def test_user_cannot_retrieve_restricted_building_by_id(
        self, api_client, regular_user, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot retrieve a specific building they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get(f'/api/buildings/{building_not_accessible.id}/')

        # RLS should prevent this - returns 404 instead of 403
        assert response.status_code == 404

    def test_user_can_retrieve_accessible_building_by_id(
        self, api_client, regular_user, building_accessible, user_building_association
    ):
        """User can retrieve a specific building they have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get(f'/api/buildings/{building_accessible.id}/')

        assert response.status_code == 200
        assert response.data['name'] == 'Accessible Building'

    def test_user_cannot_update_restricted_building(
        self, api_client, regular_user, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot update a building they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.patch(
            f'/api/buildings/{building_not_accessible.id}/',
            {'name': 'Hacked Building'}
        )

        # RLS prevents update - returns 404
        assert response.status_code == 404

        # Verify building was not modified
        building_not_accessible.refresh_from_db()
        assert building_not_accessible.name == 'Restricted Building'

    def test_user_can_update_accessible_building(
        self, api_client, regular_user, building_accessible, user_building_association
    ):
        """User can update a building they have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.patch(
            f'/api/buildings/{building_accessible.id}/',
            {'name': 'Updated Building'}
        )

        assert response.status_code == 200
        assert response.data['name'] == 'Updated Building'

        # Verify database was updated
        building_accessible.refresh_from_db()
        assert building_accessible.name == 'Updated Building'

    def test_user_cannot_delete_restricted_building(
        self, api_client, regular_user, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot delete a building they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.delete(f'/api/buildings/{building_not_accessible.id}/')

        # RLS prevents delete - returns 404
        assert response.status_code == 404

        # Verify building still exists
        assert Building.objects.filter(id=building_not_accessible.id).exists()


# ============================================================================
# Device API Tests - User Role
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestDeviceAPIUserRole:
    """Test Device API with regular user role."""

    def test_user_can_see_devices_in_accessible_building(
        self, api_client, regular_user, device_accessible, user_building_association
    ):
        """User can see devices in buildings they have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/devices/')

        assert response.status_code == 200
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Device'

    def test_user_cannot_see_devices_in_restricted_building(
        self, api_client, regular_user, device_accessible, device_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot see devices in buildings they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/devices/')

        assert response.status_code == 200
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Device'
        # Should NOT see "Restricted Device"

    def test_user_cannot_retrieve_device_in_restricted_building(
        self, api_client, regular_user, device_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot retrieve device details from restricted building."""
        authenticate_client(api_client, regular_user)

        response = api_client.get(f'/api/devices/{device_not_accessible.id}/')

        assert response.status_code == 404

    def test_user_cannot_update_device_in_restricted_building(
        self, api_client, regular_user, device_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot update devices in restricted buildings."""
        authenticate_client(api_client, regular_user)

        response = api_client.patch(
            f'/api/devices/{device_not_accessible.id}/',
            {'name': 'Hacked Device'}
        )

        assert response.status_code == 404

        # Verify device was not modified
        device_not_accessible.refresh_from_db()
        assert device_not_accessible.name == 'Restricted Device'

    def test_user_can_create_device_in_accessible_building(
        self, api_client, regular_user, building_accessible, user_building_association
    ):
        """User can create devices in buildings they have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.post('/api/devices/', {
            'name': 'New Device',
            'device_type': 'sensor',
            'serial_number': 'NEW-001',
            'building': str(building_accessible.id)
        })

        assert response.status_code == 201
        assert response.data['name'] == 'New Device'
        assert Device.objects.filter(name='New Device').exists()

    def test_user_cannot_create_device_in_restricted_building(
        self, api_client, regular_user, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot create devices in buildings they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.post('/api/devices/', {
            'name': 'Unauthorized Device',
            'device_type': 'sensor',
            'serial_number': 'UNAUTH-001',
            'building': str(building_not_accessible.id)
        })

        # Should fail (400 or 403 depending on implementation)
        assert response.status_code in [400, 403]
        assert not Device.objects.filter(name='Unauthorized Device').exists()


# ============================================================================
# Staff Role Tests
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestAPIStaffRole:
    """Test API with staff role - staff should see everything."""

    def test_staff_can_see_all_buildings(
        self, api_client, staff_user, building_accessible, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """Staff users can see all buildings regardless of associations."""
        authenticate_client(api_client, staff_user)

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        assert len(response.data['results']) == 2
        building_names = {b['name'] for b in response.data['results']}
        assert 'Accessible Building' in building_names
        assert 'Restricted Building' in building_names

    def test_staff_can_see_all_devices(
        self, api_client, staff_user, device_accessible, device_not_accessible,
        user_building_association, another_user_building_association
    ):
        """Staff users can see all devices regardless of building associations."""
        authenticate_client(api_client, staff_user)

        response = api_client.get('/api/devices/')

        assert response.status_code == 200
        assert len(response.data['results']) == 2
        device_names = {d['name'] for d in response.data['results']}
        assert 'Accessible Device' in device_names
        assert 'Restricted Device' in device_names

    def test_staff_can_retrieve_any_building(
        self, api_client, staff_user, building_not_accessible
    ):
        """Staff can retrieve any building by ID."""
        authenticate_client(api_client, staff_user)

        response = api_client.get(f'/api/buildings/{building_not_accessible.id}/')

        assert response.status_code == 200
        assert response.data['name'] == 'Restricted Building'

    def test_staff_can_update_any_building(
        self, api_client, staff_user, building_not_accessible
    ):
        """Staff can update any building."""
        authenticate_client(api_client, staff_user)

        response = api_client.patch(
            f'/api/buildings/{building_not_accessible.id}/',
            {'name': 'Staff Updated Building'}
        )

        assert response.status_code == 200
        building_not_accessible.refresh_from_db()
        assert building_not_accessible.name == 'Staff Updated Building'

    def test_staff_can_delete_any_building(
        self, api_client, staff_user, building_not_accessible
    ):
        """Staff can delete any building."""
        authenticate_client(api_client, staff_user)

        building_id = building_not_accessible.id
        response = api_client.delete(f'/api/buildings/{building_id}/')

        assert response.status_code == 204
        assert not Building.objects.filter(id=building_id).exists()


# ============================================================================
# Role Switching Tests
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestRoleSwitching:
    """Test role switching behavior via X-User-Role header."""

    def test_staff_can_switch_to_user_role(
        self, api_client, staff_user, building_accessible, building_not_accessible,
        another_user_building_association
    ):
        """Staff user switching to 'user' role should have restricted access."""
        # Create association for staff user with one building
        UserBuilding.objects.create(
            user=staff_user,
            building=building_accessible,
            role='member'
        )

        # Switch to 'user' role
        authenticate_client(api_client, staff_user, role='user')

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        # Should only see building they have association with
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Building'

    def test_staff_with_staff_role_sees_everything(
        self, api_client, staff_user, building_accessible, building_not_accessible,
        another_user_building_association
    ):
        """Staff user with 'staff' role should see all buildings."""
        # No need to create association
        authenticate_client(api_client, staff_user, role='staff')

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        # Should see all buildings
        assert len(response.data['results']) == 2

    def test_regular_user_cannot_switch_to_staff_role(
        self, api_client, regular_user, building_accessible, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """Regular user cannot switch to staff role (not in allowed_roles)."""
        # Try to switch to 'staff' role (should be ignored)
        authenticate_client(api_client, regular_user, role='staff')

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        # Should still have user-level access only
        assert len(response.data['results']) == 1
        assert response.data['results'][0]['name'] == 'Accessible Building'

    def test_superuser_can_switch_to_any_role(
        self, api_client, superuser, building_accessible, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """Superuser can switch to any role and access is restricted accordingly."""
        # Superuser switching to 'user' role with no associations
        authenticate_client(api_client, superuser, role='user')

        response = api_client.get('/api/buildings/')

        assert response.status_code == 200
        # Should see no buildings (no associations)
        assert len(response.data['results']) == 0


# ============================================================================
# UserBuilding Association Tests
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestUserBuildingAPI:
    """Test UserBuilding API access control."""

    def test_user_can_see_own_associations(
        self, api_client, regular_user, user_building_association
    ):
        """User can see their own building associations."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/user-buildings/')

        assert response.status_code == 200
        assert len(response.data['results']) == 1
        assert str(response.data['results'][0]['user']) == str(regular_user.id)

    def test_user_cannot_see_other_user_associations(
        self, api_client, regular_user, user_building_association,
        another_user_building_association
    ):
        """User cannot see other users' building associations."""
        authenticate_client(api_client, regular_user)

        response = api_client.get('/api/user-buildings/')

        assert response.status_code == 200
        # Should only see their own association
        assert len(response.data['results']) == 1
        assert str(response.data['results'][0]['user']) == str(regular_user.id)

    def test_staff_can_see_all_associations(
        self, api_client, staff_user, user_building_association,
        another_user_building_association
    ):
        """Staff can see all user-building associations."""
        authenticate_client(api_client, staff_user)

        response = api_client.get('/api/user-buildings/')

        assert response.status_code == 200
        # Staff should see all associations
        assert len(response.data['results']) == 2

    def test_user_cannot_create_association_for_restricted_building(
        self, api_client, regular_user, building_not_accessible,
        user_building_association, another_user_building_association
    ):
        """User cannot create associations for buildings they don't have access to."""
        authenticate_client(api_client, regular_user)

        response = api_client.post('/api/user-buildings/', {
            'user': str(regular_user.id),
            'building': str(building_not_accessible.id),
            'role': 'member'
        })

        # Should fail due to RLS
        assert response.status_code in [400, 403]


# ============================================================================
# Unauthenticated Access Tests
# ============================================================================

@pytest.mark.django_db
@pytest.mark.integration
@pytest.mark.api
class TestUnauthenticatedAccess:
    """Test that unauthenticated requests are properly rejected."""

    def test_unauthenticated_cannot_list_buildings(self, api_client, building_accessible):
        """Unauthenticated users cannot list buildings."""
        response = api_client.get('/api/buildings/')

        assert response.status_code == 401

    def test_unauthenticated_cannot_retrieve_building(self, api_client, building_accessible):
        """Unauthenticated users cannot retrieve building details."""
        response = api_client.get(f'/api/buildings/{building_accessible.id}/')

        assert response.status_code == 401

    def test_unauthenticated_cannot_create_building(self, api_client):
        """Unauthenticated users cannot create buildings."""
        response = api_client.post('/api/buildings/', {
            'name': 'Unauthorized Building',
            'address': '789 Hacker St'
        })

        assert response.status_code == 401

    def test_unauthenticated_cannot_list_devices(self, api_client, device_accessible):
        """Unauthenticated users cannot list devices."""
        response = api_client.get('/api/devices/')

        assert response.status_code == 401
