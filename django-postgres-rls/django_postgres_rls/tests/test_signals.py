"""
Tests for django_postgres_rls.signals module.

Tests cover:
- Model registration
- post_migrate signal handler
- Manual policy application functions
"""

import pytest
from unittest.mock import Mock, patch, MagicMock, call
from django.apps import AppConfig
from django.db import models
from django.test import TestCase

from django_postgres_rls import (
    RLSModel,
    RlsPolicy,
    PolicyCommand,
    register_rls_model,
    unregister_rls_model,
    get_registered_models,
    setup_rls_for_app,
    setup_rls_for_model,
)
from django_postgres_rls.signals import auto_apply_rls_policies


class TestModelRegistration(TestCase):
    """Test model registration for auto-apply."""

    def setUp(self):
        """Clear registry before each test."""
        # Clear the registry
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    def tearDown(self):
        """Clean up registry after each test."""
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    def test_register_rls_model(self):
        """Test registering a model."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        # Register model
        register_rls_model(TestModel)

        # Check it's in the registry
        registered = get_registered_models()
        assert TestModel in registered

    def test_register_rls_model_as_decorator(self):
        """Test using register_rls_model as a decorator."""
        @register_rls_model
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        # Check it's registered
        registered = get_registered_models()
        assert TestModel in registered

    def test_register_returns_model(self):
        """Test that register_rls_model returns the model unchanged."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        result = register_rls_model(TestModel)
        assert result is TestModel

    def test_register_multiple_models(self):
        """Test registering multiple models."""
        class TestModel1(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        class TestModel2(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel1)
        register_rls_model(TestModel2)

        registered = get_registered_models()
        assert TestModel1 in registered
        assert TestModel2 in registered
        assert len(registered) == 2

    def test_register_same_model_twice(self):
        """Test registering the same model twice doesn't duplicate."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)
        register_rls_model(TestModel)

        registered = get_registered_models()
        assert registered.count(TestModel) == 1

    def test_unregister_rls_model(self):
        """Test unregistering a model."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)
        assert TestModel in get_registered_models()

        unregister_rls_model(TestModel)
        assert TestModel not in get_registered_models()

    def test_unregister_not_registered_model(self):
        """Test unregistering a model that wasn't registered."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        # Should not raise error
        unregister_rls_model(TestModel)

    def test_get_registered_models_returns_copy(self):
        """Test that get_registered_models returns a copy."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)

        registered1 = get_registered_models()
        registered2 = get_registered_models()

        # Should be equal but not the same object
        assert registered1 == registered2
        assert registered1 is not registered2

    def test_get_registered_models_empty(self):
        """Test get_registered_models when no models registered."""
        registered = get_registered_models()
        assert registered == []


class TestAutoApplyRLSPolicies(TestCase):
    """Test auto_apply_rls_policies signal handler."""

    def setUp(self):
        """Clear registry before each test."""
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    def tearDown(self):
        """Clean up registry after each test."""
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_no_registered_models(self, mock_apply):
        """Test signal handler with no registered models."""
        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should not call apply_rls_policies
        mock_apply.assert_not_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_with_registered_model(self, mock_apply):
        """Test signal handler with registered model."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [
                RlsPolicy(to='app_user', using='true'),
            ]

            class Meta:
                app_label = 'test_app'
                db_table = 'test_model'

        register_rls_model(TestModel)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        mock_apply.return_value = (1, 0)  # 1 created, 0 skipped

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should call apply_rls_policies for the model
        mock_apply.assert_called_once_with(TestModel, verbosity=1)

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_different_app(self, mock_apply):
        """Test signal handler with model from different app."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [
                RlsPolicy(to='app_user', using='true'),
            ]

            class Meta:
                app_label = 'other_app'

        register_rls_model(TestModel)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'  # Different app

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should not call apply_rls_policies (different app)
        mock_apply.assert_not_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_model_without_policies(self, mock_apply):
        """Test signal handler with model that has no policies."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should not call apply_rls_policies (no policies)
        mock_apply.assert_not_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_multiple_models(self, mock_apply):
        """Test signal handler with multiple registered models."""
        class TestModel1(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        class TestModel2(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_staff', using='true')]

            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel1)
        register_rls_model(TestModel2)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        mock_apply.return_value = (1, 0)

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should call apply_rls_policies for both models
        assert mock_apply.call_count == 2

    @patch('django_postgres_rls.signals.apply_rls_policies')
    @patch('django_postgres_rls.signals.logger')
    def test_auto_apply_handles_errors(self, mock_logger, mock_apply):
        """Test signal handler handles errors gracefully."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        mock_apply.side_effect = Exception("Database error")

        # Should not raise exception
        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Should log error
        mock_logger.error.assert_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_auto_apply_verbosity_levels(self, mock_apply):
        """Test signal handler with different verbosity levels."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        register_rls_model(TestModel)

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        mock_apply.return_value = (1, 0)

        # Test different verbosity levels
        for verbosity in [0, 1, 2, 3]:
            auto_apply_rls_policies(
                sender=None,
                app_config=mock_app_config,
                verbosity=verbosity
            )

            # Should pass verbosity to apply_rls_policies
            mock_apply.assert_called_with(TestModel, verbosity=verbosity)


class TestSetupRLSForApp(TestCase):
    """Test setup_rls_for_app function."""

    @patch('django_postgres_rls.signals.apps.get_app_config')
    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_setup_rls_for_app_basic(self, mock_apply, mock_get_app):
        """Test basic app setup."""
        # Create mock models
        class TestModel1(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        class TestModel2(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.get_models.return_value = [TestModel1, TestModel2]
        mock_get_app.return_value = mock_app_config

        mock_apply.return_value = (1, 0)

        setup_rls_for_app('test_app', verbosity=1)

        # Should call apply_rls_policies for TestModel1 only (has policies)
        mock_apply.assert_called_once_with(TestModel1, verbosity=1)

    @patch('django_postgres_rls.signals.apps.get_app_config')
    @patch('django_postgres_rls.signals.logger')
    def test_setup_rls_for_app_not_found(self, mock_logger, mock_get_app):
        """Test setup with non-existent app."""
        mock_get_app.side_effect = LookupError("App not found")

        setup_rls_for_app('nonexistent_app', verbosity=1)

        # Should log error
        mock_logger.error.assert_called()

    @patch('django_postgres_rls.signals.apps.get_app_config')
    def test_setup_rls_for_app_no_models(self, mock_get_app):
        """Test setup with app that has no RLS models."""
        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.get_models.return_value = []
        mock_get_app.return_value = mock_app_config

        # Should not raise error
        setup_rls_for_app('test_app', verbosity=1)

    @patch('django_postgres_rls.signals.apps.get_app_config')
    @patch('django_postgres_rls.signals.apply_rls_policies')
    @patch('django_postgres_rls.signals.logger')
    def test_setup_rls_for_app_handles_errors(self, mock_logger, mock_apply, mock_get_app):
        """Test setup handles errors gracefully."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.get_models.return_value = [TestModel]
        mock_get_app.return_value = mock_app_config

        mock_apply.side_effect = Exception("Database error")

        # Should not raise exception
        setup_rls_for_app('test_app', verbosity=1)

        # Should log error
        mock_logger.error.assert_called()


class TestSetupRLSForModel(TestCase):
    """Test setup_rls_for_model function."""

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_setup_rls_for_model_basic(self, mock_apply):
        """Test basic model setup."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        mock_apply.return_value = (1, 0)

        setup_rls_for_model(TestModel, verbosity=1)

        # Should call apply_rls_policies
        mock_apply.assert_called_once_with(TestModel, verbosity=1)

    @patch('django_postgres_rls.signals.apply_rls_policies')
    @patch('django_postgres_rls.signals.logger')
    def test_setup_rls_for_model_no_policies(self, mock_logger, mock_apply):
        """Test setup for model without policies."""
        class TestModel(RLSModel, models.Model):
            class Meta:
                app_label = 'test_app'

        setup_rls_for_model(TestModel, verbosity=1)

        # Should not call apply_rls_policies
        mock_apply.assert_not_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    @patch('django_postgres_rls.signals.logger')
    def test_setup_rls_for_model_handles_errors(self, mock_logger, mock_apply):
        """Test setup handles errors."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        mock_apply.side_effect = Exception("Database error")

        # Should raise the exception
        with pytest.raises(Exception):
            setup_rls_for_model(TestModel, verbosity=1)

        # Should log error
        mock_logger.error.assert_called()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_setup_rls_for_model_verbosity_levels(self, mock_apply):
        """Test setup with different verbosity levels."""
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        mock_apply.return_value = (1, 0)

        # Test different verbosity levels
        for verbosity in [0, 1, 2]:
            setup_rls_for_model(TestModel, verbosity=verbosity)
            mock_apply.assert_called_with(TestModel, verbosity=verbosity)


class TestIntegration(TestCase):
    """Integration tests combining multiple components."""

    def setUp(self):
        """Clear registry before each test."""
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    def tearDown(self):
        """Clean up registry after each test."""
        from django_postgres_rls.signals import _rls_model_registry
        _rls_model_registry.clear()

    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_register_and_auto_apply(self, mock_apply):
        """Test full workflow: register model and auto-apply on migrate."""
        @register_rls_model
        class TestModel(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        # Verify registration
        assert TestModel in get_registered_models()

        # Simulate post_migrate signal
        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.label = 'test_app'

        mock_apply.return_value = (1, 0)

        auto_apply_rls_policies(
            sender=None,
            app_config=mock_app_config,
            verbosity=1
        )

        # Verify apply was called
        mock_apply.assert_called_once()

    @patch('django_postgres_rls.signals.apps.get_app_config')
    @patch('django_postgres_rls.signals.apply_rls_policies')
    def test_setup_multiple_models_in_app(self, mock_apply, mock_get_app):
        """Test setting up multiple models in the same app."""
        class TestModel1(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_user', using='true')]

            class Meta:
                app_label = 'test_app'

        class TestModel2(RLSModel, models.Model):
            rls_policies = [RlsPolicy(to='app_staff', using='true')]

            class Meta:
                app_label = 'test_app'

        mock_app_config = Mock(spec=AppConfig)
        mock_app_config.get_models.return_value = [TestModel1, TestModel2]
        mock_get_app.return_value = mock_app_config

        mock_apply.return_value = (1, 0)

        setup_rls_for_app('test_app', verbosity=1)

        # Should call apply for both models
        assert mock_apply.call_count == 2
