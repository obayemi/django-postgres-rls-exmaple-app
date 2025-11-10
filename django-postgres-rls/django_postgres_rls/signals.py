"""
Django PostgreSQL RLS Signal Handlers.

This module provides signal handlers for automatically applying RLS policies
after migrations.
"""

import logging
from typing import List, Type, Optional
from django.apps import apps
from django.db import connection
from django.db.models.signals import post_migrate
from django.dispatch import receiver

from .management import apply_rls_policies

logger = logging.getLogger(__name__)


# Registry for models that should have RLS policies auto-applied
_rls_model_registry: List[Type] = []


def register_rls_model(model: Type) -> Type:
    """
    Register a model to have RLS policies automatically applied on post_migrate.

    This is a decorator that can be used on model classes to register them
    for automatic RLS policy application.

    Args:
        model: Django model class with RLSModel mixin

    Returns:
        The model class (unchanged)

    Example:
        from django_postgres_rls import RLSModel, register_rls_model

        @register_rls_model
        class MyModel(RLSModel, models.Model):
            class Meta:
                rls_policies = [...]
    """
    if model not in _rls_model_registry:
        _rls_model_registry.append(model)
    return model


def unregister_rls_model(model: Type) -> None:
    """
    Unregister a model from automatic RLS policy application.

    Args:
        model: Django model class to unregister
    """
    if model in _rls_model_registry:
        _rls_model_registry.remove(model)


def get_registered_models() -> List[Type]:
    """
    Get list of models registered for automatic RLS policy application.

    Returns:
        List of registered model classes
    """
    return _rls_model_registry.copy()


@receiver(post_migrate)
def auto_apply_rls_policies(sender, app_config, verbosity, **kwargs):
    """
    Signal handler to automatically apply RLS policies after migrations.

    This handler is triggered after Django runs migrations. It will:
    1. Find all registered RLS models
    2. Enable RLS on their tables
    3. Create/update their policies

    To use this handler, you need to:
    1. Register your models using @register_rls_model decorator
    2. Ensure this signal handler is connected (it's auto-connected on import)

    Args:
        sender: The sender of the signal
        app_config: The AppConfig of the app being migrated
        verbosity: Verbosity level (0-3)
        **kwargs: Additional keyword arguments
    """
    if not _rls_model_registry:
        return

    # Filter models for this app
    app_models = [
        model for model in _rls_model_registry
        if model._meta.app_label == app_config.label
    ]

    if not app_models:
        return

    if verbosity >= 1:
        logger.info(f"Applying RLS policies for app '{app_config.label}'...")

    total_created = 0
    total_skipped = 0

    for model in app_models:
        model_name = f"{model._meta.app_label}.{model.__name__}"

        try:
            # Check if model has any policies defined
            policies = model.get_rls_policies()
            if not policies:
                if verbosity >= 2:
                    logger.info(f"  {model_name}: No RLS policies defined, skipping")
                continue

            if verbosity >= 1:
                logger.info(f"  {model_name}: Applying RLS policies...")

            created, skipped = apply_rls_policies(model, verbosity=verbosity)
            total_created += created
            total_skipped += skipped

        except Exception as e:
            logger.error(f"  {model_name}: Error applying RLS policies: {e}")
            if verbosity >= 2:
                import traceback
                traceback.print_exc()

    if verbosity >= 1 and (total_created > 0 or total_skipped > 0):
        logger.info(
            f"RLS policy application complete: "
            f"{total_created} created, {total_skipped} skipped"
        )


class RLSAutoApplyConfig:
    """
    Configuration class for automatic RLS policy application.

    This can be used in Django settings to configure how RLS policies are
    automatically applied.

    Example:
        # settings.py
        DJANGO_POSTGRES_RLS = {
            'AUTO_APPLY': True,  # Enable automatic policy application
            'VERBOSITY': 2,       # Verbosity level
            'APPS': ['myapp'],    # Only apply to specific apps
        }
    """

    def __init__(self):
        from django.conf import settings

        config = getattr(settings, 'DJANGO_POSTGRES_RLS', {})
        self.auto_apply = config.get('AUTO_APPLY', True)
        self.verbosity = config.get('VERBOSITY', 1)
        self.apps = config.get('APPS', None)  # None means all apps


def setup_rls_for_app(app_label: str, verbosity: int = 1) -> None:
    """
    Manually apply RLS policies for all models in a Django app.

    This can be used in management commands or for manual policy application.

    Args:
        app_label: Django app label (e.g., 'myapp')
        verbosity: Verbosity level (0=silent, 1=normal, 2=verbose)

    Example:
        from django_postgres_rls import setup_rls_for_app

        # In a management command
        setup_rls_for_app('myapp', verbosity=2)
    """
    try:
        app_config = apps.get_app_config(app_label)
    except LookupError:
        logger.error(f"App '{app_label}' not found")
        return

    # Get all models from the app
    models = app_config.get_models()

    # Filter models that have RLS policies
    rls_models = [
        model for model in models
        if hasattr(model, 'get_rls_policies') and model.get_rls_policies()
    ]

    if not rls_models:
        if verbosity >= 1:
            logger.info(f"No RLS models found in app '{app_label}'")
        return

    if verbosity >= 1:
        logger.info(f"Setting up RLS for {len(rls_models)} models in app '{app_label}'...")

    total_created = 0
    total_skipped = 0

    for model in rls_models:
        model_name = f"{model._meta.app_label}.{model.__name__}"

        try:
            if verbosity >= 1:
                logger.info(f"  {model_name}: Applying RLS policies...")

            created, skipped = apply_rls_policies(model, verbosity=verbosity)
            total_created += created
            total_skipped += skipped

        except Exception as e:
            logger.error(f"  {model_name}: Error applying RLS policies: {e}")
            if verbosity >= 2:
                import traceback
                traceback.print_exc()

    if verbosity >= 1:
        logger.info(
            f"RLS setup complete for '{app_label}': "
            f"{total_created} policies created, {total_skipped} skipped"
        )


def setup_rls_for_model(model: Type, verbosity: int = 1) -> None:
    """
    Manually apply RLS policies for a specific model.

    Args:
        model: Django model class with RLSModel mixin
        verbosity: Verbosity level (0=silent, 1=normal, 2=verbose)

    Example:
        from myapp.models import MyModel
        from django_postgres_rls import setup_rls_for_model

        setup_rls_for_model(MyModel, verbosity=2)
    """
    model_name = f"{model._meta.app_label}.{model.__name__}"

    policies = model.get_rls_policies()
    if not policies:
        if verbosity >= 1:
            logger.info(f"{model_name}: No RLS policies defined")
        return

    try:
        if verbosity >= 1:
            logger.info(f"{model_name}: Applying RLS policies...")

        created, skipped = apply_rls_policies(model, verbosity=verbosity)

        if verbosity >= 1:
            logger.info(
                f"{model_name}: {created} policies created, {skipped} skipped"
            )

    except Exception as e:
        logger.error(f"{model_name}: Error applying RLS policies: {e}")
        if verbosity >= 2:
            import traceback
            traceback.print_exc()
        raise
