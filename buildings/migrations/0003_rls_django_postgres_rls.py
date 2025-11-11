# Migration using django-postgres-rls declarative policies
# Replaces the old homebrew RLS setup with django-postgres-rls approach

from django.db import migrations
from django_postgres_rls import generate_rls_migration_operations


def get_operations():
    """Generate RLS migration operations for all models"""
    from accounts.models import User
    from buildings.models import Building, Device, UserBuilding

    operations = []

    # Generate operations for User model
    operations.extend(generate_rls_migration_operations(User))

    # Generate operations for Building model
    operations.extend(generate_rls_migration_operations(Building))

    # Generate operations for Device model
    operations.extend(generate_rls_migration_operations(Device))

    # Generate operations for UserBuilding model
    operations.extend(generate_rls_migration_operations(UserBuilding))

    return operations


class Migration(migrations.Migration):
    dependencies = [
        ("buildings", "0002_rls_setup"),
        ("accounts", "0001_initial"),
    ]

    operations = get_operations()
