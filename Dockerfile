# Use official Python image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_SYSTEM_PYTHON=1

# Set work directory for the workspace root
WORKDIR /workspace

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy workspace root files
COPY pyproject.toml uv.lock ./

# Copy django-postgres-rls library
COPY django-postgres-rls/pyproject.toml ./django-postgres-rls/
COPY django-postgres-rls/django_postgres_rls/ ./django-postgres-rls/django_postgres_rls/
COPY django-postgres-rls/README.md django-postgres-rls/LICENSE ./django-postgres-rls/

# Copy example_app dependency files
COPY example_app/pyproject.toml example_app/uv.lock ./example_app/

# Install dependencies from workspace root
RUN uv sync --frozen --no-dev

# Go back to workspace root to copy example_app files
WORKDIR /workspace
COPY example_app/ ./example_app/

# Set working directory to example_app
WORKDIR /workspace/example_app

# Expose port
EXPOSE 80

# Run migrations and start server
CMD ["sh", "-c", "uv run python manage.py migrate && uv run gunicorn config.wsgi:application --bind 0.0.0.0:80"]
