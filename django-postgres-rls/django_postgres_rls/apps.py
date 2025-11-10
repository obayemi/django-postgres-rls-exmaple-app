"""
Django app configuration for django-postgres-rls.
"""

from django.apps import AppConfig


class DjangoPostgresRLSConfig(AppConfig):
    """
    AppConfig for django-postgres-rls package.
    """

    name = 'django_postgres_rls'
    verbose_name = 'Django PostgreSQL RLS'

    def ready(self):
        """
        Called when the app is ready.

        Currently no initialization needed.
        """
        pass
