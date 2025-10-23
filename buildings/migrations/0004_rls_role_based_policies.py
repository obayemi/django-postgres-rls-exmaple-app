# Generated migration for role-based RLS policies

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('buildings', '0003_update_rls_for_roles'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Drop all existing policies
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

            ----------------------------------------
            -- HELPER FUNCTIONS FOR ROLE CHECKING
            ----------------------------------------

            -- Check if current role is staff
            CREATE FUNCTION is_role_staff() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN get_current_user_role() = 'staff';
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Check if current role is superuser
            CREATE FUNCTION is_role_superuser() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN get_current_user_role() = 'superuser';
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Check if current role is staff or superuser
            CREATE FUNCTION is_role_staff_or_superuser() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN get_current_user_role() IN ('staff', 'superuser');
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Check if current role is user
            CREATE FUNCTION is_role_user() RETURNS BOOLEAN AS $$
            BEGIN
                RETURN get_current_user_role() = 'user';
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Grant execute permissions
            GRANT EXECUTE ON FUNCTION is_role_staff() TO PUBLIC;
            GRANT EXECUTE ON FUNCTION is_role_superuser() TO PUBLIC;
            GRANT EXECUTE ON FUNCTION is_role_staff_or_superuser() TO PUBLIC;
            GRANT EXECUTE ON FUNCTION is_role_user() TO PUBLIC;

            ----------------------------------------
            -- USERS TABLE POLICIES (Role-Based)
            ----------------------------------------

            -- Policy: Superuser role - full access to all users
            CREATE POLICY users_role_superuser ON users
                FOR ALL
                TO PUBLIC
                USING (is_role_superuser())
                WITH CHECK (is_role_superuser());

            -- Policy: Staff role - full access to all users
            CREATE POLICY users_role_staff ON users
                FOR ALL
                TO PUBLIC
                USING (is_role_staff())
                WITH CHECK (is_role_staff());

            -- Policy: User role - can see only themselves
            CREATE POLICY users_role_user_select ON users
                FOR SELECT
                TO PUBLIC
                USING (is_role_user() AND id = get_current_user_id());

            -- Policy: User role - can update only themselves
            CREATE POLICY users_role_user_update ON users
                FOR UPDATE
                TO PUBLIC
                USING (is_role_user() AND id = get_current_user_id())
                WITH CHECK (is_role_user() AND id = get_current_user_id());

            ----------------------------------------
            -- BUILDINGS TABLE POLICIES (Role-Based)
            ----------------------------------------

            -- Policy: Superuser role - full access to all buildings
            CREATE POLICY buildings_role_superuser ON buildings
                FOR ALL
                TO PUBLIC
                USING (is_role_superuser())
                WITH CHECK (is_role_superuser());

            -- Policy: Staff role - full access to all buildings
            CREATE POLICY buildings_role_staff ON buildings
                FOR ALL
                TO PUBLIC
                USING (is_role_staff())
                WITH CHECK (is_role_staff());

            -- Policy: User role - can see buildings they have access to
            CREATE POLICY buildings_role_user_select ON buildings
                FOR SELECT
                TO PUBLIC
                USING (
                    is_role_user() AND
                    EXISTS(
                        SELECT 1
                        FROM user_buildings
                        WHERE user_id = get_current_user_id()
                        AND building_id = buildings.id
                    )
                );

            ----------------------------------------
            -- DEVICES TABLE POLICIES (Role-Based)
            ----------------------------------------

            -- Policy: Superuser role - full access to all devices
            CREATE POLICY devices_role_superuser ON devices
                FOR ALL
                TO PUBLIC
                USING (is_role_superuser())
                WITH CHECK (is_role_superuser());

            -- Policy: Staff role - full access to all devices
            CREATE POLICY devices_role_staff ON devices
                FOR ALL
                TO PUBLIC
                USING (is_role_staff())
                WITH CHECK (is_role_staff());

            -- Policy: User role - can see devices in accessible buildings
            CREATE POLICY devices_role_user_select ON devices
                FOR SELECT
                TO PUBLIC
                USING (is_role_user() AND has_building_access(building_id));

            -- Policy: User role - can insert devices in accessible buildings
            CREATE POLICY devices_role_user_insert ON devices
                FOR INSERT
                TO PUBLIC
                WITH CHECK (is_role_user() AND has_building_access(building_id));

            -- Policy: User role - can update devices in accessible buildings
            CREATE POLICY devices_role_user_update ON devices
                FOR UPDATE
                TO PUBLIC
                USING (is_role_user() AND has_building_access(building_id))
                WITH CHECK (is_role_user() AND has_building_access(building_id));

            -- Policy: User role - can delete devices in accessible buildings
            CREATE POLICY devices_role_user_delete ON devices
                FOR DELETE
                TO PUBLIC
                USING (is_role_user() AND has_building_access(building_id));

            ----------------------------------------
            -- USER_BUILDINGS TABLE POLICIES (Role-Based)
            ----------------------------------------

            -- Policy: Superuser role - full access to all associations
            CREATE POLICY user_buildings_role_superuser ON user_buildings
                FOR ALL
                TO PUBLIC
                USING (is_role_superuser())
                WITH CHECK (is_role_superuser());

            -- Policy: Staff role - full access to all associations
            CREATE POLICY user_buildings_role_staff ON user_buildings
                FOR ALL
                TO PUBLIC
                USING (is_role_staff())
                WITH CHECK (is_role_staff());

            -- Policy: User role - can see only their own associations
            CREATE POLICY user_buildings_role_user_select ON user_buildings
                FOR SELECT
                TO PUBLIC
                USING (is_role_user() AND user_id = get_current_user_id());

            -- Drop and recreate has_building_access function to remove staff bypass
            -- It should only check user_buildings table (role checks are in policies)
            DROP FUNCTION has_building_access(UUID);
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
            """,
            reverse_sql="""
            -- Drop role-specific helper functions
            DROP FUNCTION is_role_staff();
            DROP FUNCTION is_role_superuser();
            DROP FUNCTION is_role_staff_or_superuser();
            DROP FUNCTION is_role_user();

            -- Drop all role-based policies
            DROP POLICY users_role_superuser ON users;
            DROP POLICY users_role_staff ON users;
            DROP POLICY users_role_user_select ON users;
            DROP POLICY users_role_user_update ON users;

            DROP POLICY buildings_role_superuser ON buildings;
            DROP POLICY buildings_role_staff ON buildings;
            DROP POLICY buildings_role_user_select ON buildings;

            DROP POLICY devices_role_superuser ON devices;
            DROP POLICY devices_role_staff ON devices;
            DROP POLICY devices_role_user_select ON devices;
            DROP POLICY devices_role_user_insert ON devices;
            DROP POLICY devices_role_user_update ON devices;
            DROP POLICY devices_role_user_delete ON devices;

            DROP POLICY user_buildings_role_superuser ON user_buildings;
            DROP POLICY user_buildings_role_staff ON user_buildings;
            DROP POLICY user_buildings_role_user_select ON user_buildings;

            -- Restore old policies (from 0002_setup_rls.py)
            CREATE POLICY users_staff_all ON users
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            CREATE POLICY users_see_self ON users
                FOR SELECT
                TO PUBLIC
                USING (id = get_current_user_id());

            CREATE POLICY users_update_self ON users
                FOR UPDATE
                TO PUBLIC
                USING (id = get_current_user_id());

            CREATE POLICY buildings_staff_all ON buildings
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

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

            CREATE POLICY devices_staff_all ON devices
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            CREATE POLICY devices_user_select ON devices
                FOR SELECT
                TO PUBLIC
                USING (has_building_access(building_id));

            CREATE POLICY devices_user_insert ON devices
                FOR INSERT
                TO PUBLIC
                WITH CHECK (has_building_access(building_id));

            CREATE POLICY devices_user_update ON devices
                FOR UPDATE
                TO PUBLIC
                USING (has_building_access(building_id))
                WITH CHECK (has_building_access(building_id));

            CREATE POLICY devices_user_delete ON devices
                FOR DELETE
                TO PUBLIC
                USING (has_building_access(building_id));

            CREATE POLICY user_buildings_staff_all ON user_buildings
                FOR ALL
                TO PUBLIC
                USING (is_staff_or_superuser());

            CREATE POLICY user_buildings_user_select ON user_buildings
                FOR SELECT
                TO PUBLIC
                USING (user_id = get_current_user_id());

            -- Restore old has_building_access with staff bypass
            DROP FUNCTION has_building_access(UUID);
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
            """
        ),
    ]
