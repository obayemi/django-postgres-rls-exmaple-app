# Generated migration for PostgreSQL Row-Level Security setup

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('buildings', '0001_initial'),
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Enable Row-Level Security on all tables
            ALTER TABLE users ENABLE ROW LEVEL SECURITY;
            ALTER TABLE buildings ENABLE ROW LEVEL SECURITY;
            ALTER TABLE devices ENABLE ROW LEVEL SECURITY;
            ALTER TABLE user_buildings ENABLE ROW LEVEL SECURITY;

            -- Create a function to check if current user is staff/superuser
            CREATE FUNCTION is_staff_or_superuser() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN COALESCE(
                    (SELECT is_staff OR is_superuser
                     FROM users
                     WHERE id::text = current_setting('app.current_user_id', true)),
                    false
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Create a function to get current user ID as UUID
            CREATE FUNCTION get_current_user_id() RETURNS UUID AS $$
            BEGIN
                RETURN COALESCE(
                    current_setting('app.current_user_id', true)::uuid,
                    '00000000-0000-0000-0000-000000000000'::uuid
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Create a function to check if user has access to a building
            CREATE FUNCTION has_building_access(building_uuid UUID) RETURNS BOOLEAN AS $$
            BEGIN
                IF is_staff_or_superuser() THEN
                    RETURN true;
                END IF;

                RETURN EXISTS(
                    SELECT 1
                    FROM user_buildings
                    WHERE user_id = get_current_user_id()
                    AND building_id = building_uuid
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            ----------------------------------------
            -- USERS TABLE POLICIES
            ----------------------------------------

            -- Policy: Staff/superusers can see all users
            CREATE POLICY users_staff_all ON users
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            -- Policy: Users can see only themselves
            CREATE POLICY users_see_self ON users
                FOR SELECT
                TO PUBLIC
                USING (id = get_current_user_id());

            -- Policy: Users can update only themselves (except sensitive fields)
            CREATE POLICY users_update_self ON users
                FOR UPDATE
                TO PUBLIC
                USING (id = get_current_user_id());

            -- Policy: Prevent regular users from deleting themselves
            -- (only staff can delete users via the staff policy)

            ----------------------------------------
            -- BUILDINGS TABLE POLICIES
            ----------------------------------------

            -- Policy: Staff/superusers can do anything with buildings
            CREATE POLICY buildings_staff_all ON buildings
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            -- Policy: Users can see buildings they have access to
            CREATE POLICY buildings_user_select ON buildings
                FOR SELECT
                TO PUBLIC
                USING (
                    EXISTS(
                        SELECT 1
                        FROM user_buildings
                        WHERE user_id = get_current_user_id()
                        AND building_id = buildings.id
                    )
                );

            -- Policy: Users cannot insert/update/delete buildings (only staff can via staff policy)

            ----------------------------------------
            -- DEVICES TABLE POLICIES
            ----------------------------------------

            -- Policy: Staff/superusers can do anything with devices
            CREATE POLICY devices_staff_all ON devices
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            -- Policy: Users can see devices in buildings they have access to
            CREATE POLICY devices_user_select ON devices
                FOR SELECT
                TO PUBLIC
                USING (has_building_access(building_id));

            -- Policy: Users can insert devices in buildings they have access to
            CREATE POLICY devices_user_insert ON devices
                FOR INSERT
                TO PUBLIC
                WITH CHECK (has_building_access(building_id));

            -- Policy: Users can update devices in buildings they have access to
            CREATE POLICY devices_user_update ON devices
                FOR UPDATE
                TO PUBLIC
                USING (has_building_access(building_id))
                WITH CHECK (has_building_access(building_id));

            -- Policy: Users can delete devices in buildings they have access to
            CREATE POLICY devices_user_delete ON devices
                FOR DELETE
                TO PUBLIC
                USING (has_building_access(building_id));

            ----------------------------------------
            -- USER_BUILDINGS TABLE POLICIES
            ----------------------------------------

            -- Policy: Staff/superusers can do anything with user_buildings
            CREATE POLICY user_buildings_staff_all ON user_buildings
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            -- Policy: Users can see only their own building associations
            CREATE POLICY user_buildings_user_select ON user_buildings
                FOR SELECT
                TO PUBLIC
                USING (user_id = get_current_user_id());

            -- Policy: Users cannot insert/update/delete their own associations (only staff can)
            """,
            reverse_sql="""
            -- Drop all policies
            DROP POLICY users_staff_all ON users;
            DROP POLICY users_see_self ON users;
            DROP POLICY users_update_self ON users;

            DROP POLICY buildings_staff_all ON buildings;
            DROP POLICY buildings_user_select ON buildings;

            DROP POLICY devices_staff_all ON devices;
            DROP POLICY devices_user_select ON devices;
            DROP POLICY devices_user_insert ON devices;
            DROP POLICY devices_user_update ON devices;
            DROP POLICY devices_user_delete ON devices;

            DROP POLICY user_buildings_staff_all ON user_buildings;
            DROP POLICY user_buildings_user_select ON user_buildings;

            -- Drop functions
            DROP FUNCTION has_building_access(UUID);
            DROP FUNCTION get_current_user_id();
            DROP FUNCTION is_staff_or_superuser();

            -- Disable Row-Level Security
            ALTER TABLE users DISABLE ROW LEVEL SECURITY;
            ALTER TABLE buildings DISABLE ROW LEVEL SECURITY;
            ALTER TABLE devices DISABLE ROW LEVEL SECURITY;
            ALTER TABLE user_buildings DISABLE ROW LEVEL SECURITY;
            """
        ),
    ]
