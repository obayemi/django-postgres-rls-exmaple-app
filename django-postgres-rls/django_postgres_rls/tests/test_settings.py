"""Django settings for tests."""

DEBUG = True

# Use SQLite for unit tests (faster, no PostgreSQL required)
# Integration tests that need PostgreSQL should use pytest marks
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'django_postgres_rls',
]

SECRET_KEY = 'test-secret-key'

USE_TZ = True

MIDDLEWARE = []
