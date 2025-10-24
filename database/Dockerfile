FROM postgres:16-alpine

# Copy initialization scripts
COPY init-db.sql /docker-entrypoint-initdb.d/

# Set default environment variables
ENV POSTGRES_DB=django_db
ENV POSTGRES_USER=postgres
ENV POSTGRES_PASSWORD=postgres
