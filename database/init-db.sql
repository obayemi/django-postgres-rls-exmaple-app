-- PostgreSQL Initialization Script for Django RLS Project
-- Creates roles with appropriate permissions for Row-Level Security testing

-- Create application roles (no LOGIN - used via SET ROLE from postgres user)
CREATE ROLE app_user;
CREATE ROLE app_staff;
CREATE ROLE app_superuser;

-- Grant these roles to postgres user so it can switch to them
GRANT app_user TO postgres;
GRANT app_staff TO postgres;
GRANT app_superuser TO postgres;

-- Grant schema usage (will be executed after schema creation)
GRANT USAGE ON SCHEMA public TO app_user;
GRANT USAGE ON SCHEMA public TO app_staff;
GRANT USAGE ON SCHEMA public TO app_superuser;

-- Grant table permissions (Django will create tables, so we set defaults)
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_staff;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_superuser;

-- Grant sequence permissions for auto-increment fields
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_staff;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_superuser;

-- Create a comment explaining the roles
COMMENT ON ROLE app_user IS 'Application role for regular users - subject to RLS policies';
COMMENT ON ROLE app_staff IS 'Application role for staff users - bypasses some RLS restrictions';
COMMENT ON ROLE app_superuser IS 'Application role for superusers - bypasses most RLS restrictions';

-- Note: The postgres superuser will own the tables and create RLS policies
-- The application will connect as app_user/app_staff/app_superuser for normal operations
-- This ensures RLS policies are enforced (they don't apply to table owners)
