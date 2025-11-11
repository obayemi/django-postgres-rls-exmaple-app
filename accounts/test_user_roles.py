"""
Unit tests for User role management with RlsUser.

Tests that the User model correctly assigns PostgreSQL roles based on user type:
- Superusers should get 'app_superuser' role
- All other users (staff and regular) should get 'app_user' role
"""
import pytest
from django.test import TestCase
from accounts.models import User


@pytest.mark.unit
class TestUserRoleAssignment(TestCase):
    """Test the RlsUser integration and PostgreSQL role assignment."""

    def setUp(self):
        """Set up test fixtures."""
        self.superuser_email = 'superuser@test.com'
        self.staff_email = 'staff@test.com'
        self.regular_email = 'regular@test.com'

    def test_superuser_gets_app_superuser_role(self):
        """Test that superusers are assigned the app_superuser PostgreSQL role."""
        user = User.objects.create_superuser(
            email=self.superuser_email,
            password='testpass123'
        )

        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertEqual(user.get_postgres_role(), 'app_superuser')

    def test_staff_user_gets_app_user_role(self):
        """Test that staff users are assigned the app_user PostgreSQL role."""
        user = User.objects.create_user(
            email=self.staff_email,
            password='testpass123',
            is_staff=True
        )

        self.assertTrue(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.get_postgres_role(), 'app_user')

    def test_regular_user_gets_app_user_role(self):
        """Test that regular users are assigned the app_user PostgreSQL role."""
        user = User.objects.create_user(
            email=self.regular_email,
            password='testpass123'
        )

        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(user.get_postgres_role(), 'app_user')

    def test_user_promoted_to_superuser_gets_correct_role(self):
        """Test that promoting a user to superuser changes their PostgreSQL role."""
        user = User.objects.create_user(
            email='promoted@test.com',
            password='testpass123'
        )

        # Initially should be app_user
        self.assertEqual(user.get_postgres_role(), 'app_user')

        # Promote to superuser
        user.is_superuser = True
        user.save()

        # Should now be app_superuser
        self.assertEqual(user.get_postgres_role(), 'app_superuser')

    def test_superuser_demoted_gets_correct_role(self):
        """Test that demoting a superuser changes their PostgreSQL role."""
        user = User.objects.create_superuser(
            email='demoted@test.com',
            password='testpass123'
        )

        # Initially should be app_superuser
        self.assertEqual(user.get_postgres_role(), 'app_superuser')

        # Demote from superuser
        user.is_superuser = False
        user.save()

        # Should now be app_user
        self.assertEqual(user.get_postgres_role(), 'app_user')

    def test_inactive_superuser_still_gets_superuser_role(self):
        """Test that inactive superusers still get the superuser role."""
        user = User.objects.create_superuser(
            email='inactive@test.com',
            password='testpass123'
        )
        user.is_active = False
        user.save()

        self.assertFalse(user.is_active)
        self.assertTrue(user.is_superuser)
        self.assertEqual(user.get_postgres_role(), 'app_superuser')

    def test_user_has_rls_user_mixin(self):
        """Test that User model has RlsUser mixin and implements required method."""
        user = User.objects.create_user(
            email='mixin@test.com',
            password='testpass123'
        )

        # Check that get_postgres_role method exists and is callable
        self.assertTrue(hasattr(user, 'get_postgres_role'))
        self.assertTrue(callable(getattr(user, 'get_postgres_role')))

        # Check that it returns a string
        role = user.get_postgres_role()
        self.assertIsInstance(role, str)
        self.assertIn(role, ['app_user', 'app_superuser'])

    def test_user_manager_create_superuser_sets_flags_correctly(self):
        """Test that UserManager.create_superuser sets all required flags."""
        user = User.objects.create_superuser(
            email='manager_test@test.com',
            password='testpass123'
        )

        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_active)
        self.assertEqual(user.get_postgres_role(), 'app_superuser')

    def test_multiple_users_get_independent_roles(self):
        """Test that multiple users can have different roles simultaneously."""
        superuser = User.objects.create_superuser(
            email='multi_super@test.com',
            password='testpass123'
        )
        staff = User.objects.create_user(
            email='multi_staff@test.com',
            password='testpass123',
            is_staff=True
        )
        regular = User.objects.create_user(
            email='multi_regular@test.com',
            password='testpass123'
        )

        self.assertEqual(superuser.get_postgres_role(), 'app_superuser')
        self.assertEqual(staff.get_postgres_role(), 'app_user')
        self.assertEqual(regular.get_postgres_role(), 'app_user')
