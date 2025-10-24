"""
Test settings for running tests without requiring a PostgreSQL database.
"""
from .settings import *

# Use standard BigAutoField for tests instead of UUIDField
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Use SQLite for faster tests
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Disable RLS migrations for tests
# (They require PostgreSQL-specific features)
class DisableMigrations:
    def __contains__(self, item):
        return True

    def __getitem__(self, item):
        return None

MIGRATION_MODULES = DisableMigrations()

# Faster password hashing for tests
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

# Disable debug toolbar and other development tools in tests
DEBUG = False
