# Merged migration for PostgreSQL Row-Level Security setup
# Uses PostgreSQL role switching (SET ROLE) with role-specific policies

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("buildings", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            ----------------------------------------
            -- CREATE POSTGRESQL ROLES
            -- (if they don't exist, required for stuff like tests as roles are shared through the whole db server, not by database)
            ----------------------------------------

            -- Create app_user role (for regular users)
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                    CREATE ROLE app_user;
                END IF;
            END
            $$;

            -- Create app_staff role (for staff users)
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_staff') THEN
                    CREATE ROLE app_staff;
                END IF;
            END
            $$;

            -- Create app_superuser role (for superusers)
            DO $$
            BEGIN
                IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_superuser') THEN
                    CREATE ROLE app_superuser;
                END IF;
            END
            $$;

            -- Grant roles to current user (usually postgres) so they can SET ROLE
            GRANT app_user TO CURRENT_USER;
            GRANT app_staff TO CURRENT_USER;
            GRANT app_superuser TO CURRENT_USER;

            -- Grant basic permissions to all roles
            GRANT USAGE ON SCHEMA public TO app_user, app_staff, app_superuser;
            GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_user, app_staff, app_superuser;
            GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user, app_staff, app_superuser;

            -- Set default privileges for future tables
            ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_user, app_staff, app_superuser;
            ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO app_user, app_staff, app_superuser;

            ----------------------------------------
            -- ENABLE ROW-LEVEL SECURITY
            ----------------------------------------

            -- Enable Row-Level Security on all tables with FORCE
            -- FORCE ROW LEVEL SECURITY ensures RLS is enforced even for table owners
            ALTER TABLE users ENABLE ROW LEVEL SECURITY;
            ALTER TABLE users FORCE ROW LEVEL SECURITY;

            ALTER TABLE buildings ENABLE ROW LEVEL SECURITY;
            ALTER TABLE buildings FORCE ROW LEVEL SECURITY;

            ALTER TABLE devices ENABLE ROW LEVEL SECURITY;
            ALTER TABLE devices FORCE ROW LEVEL SECURITY;

            ALTER TABLE user_buildings ENABLE ROW LEVEL SECURITY;
            ALTER TABLE user_buildings FORCE ROW LEVEL SECURITY;

            ----------------------------------------
            -- HELPER FUNCTIONS
            ----------------------------------------

            -- Get current user ID from session variable
            CREATE FUNCTION get_current_user_id() RETURNS UUID AS $$
            BEGIN
                RETURN COALESCE(
                    current_setting('app.current_user_id', true)::uuid,
                    '00000000-0000-0000-0000-000000000000'::uuid
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Check if user has access to a building (only checks user_buildings table)
            CREATE FUNCTION has_building_access(building_uuid UUID) RETURNS BOOLEAN AS $$
            BEGIN
                RETURN EXISTS(
                    SELECT 1
                    FROM user_buildings
                    WHERE user_id = get_current_user_id()
                    AND building_id = building_uuid
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Grant execute permissions
            GRANT EXECUTE ON FUNCTION get_current_user_id() TO PUBLIC;
            GRANT EXECUTE ON FUNCTION has_building_access(UUID) TO PUBLIC;

            ----------------------------------------
            -- USERS TABLE POLICIES (Role-Specific)
            ----------------------------------------

            -- Policy for app_superuser: Full access to all users
            CREATE POLICY users_superuser_all ON users
                TO app_superuser
                USING (true)
                WITH CHECK (true);

            -- Policy for app_staff: Full access to all users
            CREATE POLICY users_staff_all ON users
                TO app_staff
                USING (true)
                WITH CHECK (true);

            -- Policy for app_user: Can see only themselves
            CREATE POLICY users_user_select ON users
                FOR SELECT
                TO app_user
                USING (id = get_current_user_id());

            -- Policy for app_user: Can update only themselves
            CREATE POLICY users_user_update ON users
                FOR UPDATE
                TO app_user
                USING (id = get_current_user_id())
                WITH CHECK (id = get_current_user_id());

            ----------------------------------------
            -- BUILDINGS TABLE POLICIES (Role-Specific)
            ----------------------------------------

            -- Policy for app_superuser: Full access to all buildings
            CREATE POLICY buildings_superuser_all ON buildings
                TO app_superuser
                USING (true)
                WITH CHECK (true);

            -- Policy for app_staff: Full access to all buildings
            CREATE POLICY buildings_staff_all ON buildings
                TO app_staff
                USING (true)
                WITH CHECK (true);

            -- Policy for app_user: Can see buildings they have access to
            CREATE POLICY buildings_user_select ON buildings
                FOR SELECT
                TO app_user
                USING (
                    EXISTS(
                        SELECT 1
                        FROM user_buildings
                        WHERE user_id = get_current_user_id()
                        AND building_id = buildings.id
                    )
                );

            ----------------------------------------
            -- DEVICES TABLE POLICIES (Role-Specific)
            ----------------------------------------

            -- Policy for app_superuser: Full access to all devices
            CREATE POLICY devices_superuser_all ON devices
                TO app_superuser
                USING (true)
                WITH CHECK (true);

            -- Policy for app_staff: Full access to all devices
            CREATE POLICY devices_staff_all ON devices
                TO app_staff
                USING (true)
                WITH CHECK (true);

            -- Policy for app_user: Can see devices in accessible buildings
            CREATE POLICY devices_user_select ON devices
                FOR SELECT
                TO app_user
                USING (has_building_access(building_id));

            -- Policy for app_user: Can insert devices in accessible buildings
            CREATE POLICY devices_user_insert ON devices
                FOR INSERT
                TO app_user
                WITH CHECK (has_building_access(building_id));

            -- Policy for app_user: Can update devices in accessible buildings
            CREATE POLICY devices_user_update ON devices
                FOR UPDATE
                TO app_user
                USING (has_building_access(building_id))
                WITH CHECK (has_building_access(building_id));

            -- Policy for app_user: Can delete devices in accessible buildings
            CREATE POLICY devices_user_delete ON devices
                FOR DELETE
                TO app_user
                USING (has_building_access(building_id));

            ----------------------------------------
            -- USER_BUILDINGS TABLE POLICIES (Role-Specific)
            ----------------------------------------

            -- Policy for app_superuser: Full access to all associations
            CREATE POLICY user_buildings_superuser_all ON user_buildings
                TO app_superuser
                USING (true)
                WITH CHECK (true);

            -- Policy for app_staff: Full access to all associations
            CREATE POLICY user_buildings_staff_all ON user_buildings
                TO app_staff
                USING (true)
                WITH CHECK (true);

            -- Policy for app_user: Can see only their own associations
            CREATE POLICY user_buildings_user_select ON user_buildings
                FOR SELECT
                TO app_user
                USING (user_id = get_current_user_id());
            """,
            reverse_sql="""
            -- Drop all policies
            DROP POLICY users_superuser_all ON users;
            DROP POLICY users_staff_all ON users;
            DROP POLICY users_user_select ON users;
            DROP POLICY users_user_update ON users;

            DROP POLICY buildings_superuser_all ON buildings;
            DROP POLICY buildings_staff_all ON buildings;
            DROP POLICY buildings_user_select ON buildings;

            DROP POLICY devices_superuser_all ON devices;
            DROP POLICY devices_staff_all ON devices;
            DROP POLICY devices_user_select ON devices;
            DROP POLICY devices_user_insert ON devices;
            DROP POLICY devices_user_update ON devices;
            DROP POLICY devices_user_delete ON devices;

            DROP POLICY user_buildings_superuser_all ON user_buildings;
            DROP POLICY user_buildings_staff_all ON user_buildings;
            DROP POLICY user_buildings_user_select ON user_buildings;

            -- Drop functions
            DROP FUNCTION has_building_access(UUID);
            DROP FUNCTION get_current_user_id();

            -- Disable Row-Level Security
            ALTER TABLE users NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE users DISABLE ROW LEVEL SECURITY;

            ALTER TABLE buildings NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE buildings DISABLE ROW LEVEL SECURITY;

            ALTER TABLE devices NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE devices DISABLE ROW LEVEL SECURITY;

            ALTER TABLE user_buildings NO FORCE ROW LEVEL SECURITY;
            ALTER TABLE user_buildings DISABLE ROW LEVEL SECURITY;

            -- Drop roles
            DROP ROLE IF EXISTS app_superuser;
            DROP ROLE IF EXISTS app_staff;
            DROP ROLE IF EXISTS app_user;
            """,
        ),
    ]
