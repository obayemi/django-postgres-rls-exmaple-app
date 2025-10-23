# Generated migration for PostgreSQL Row-Level Security role updates

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('buildings', '0002_setup_rls'),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            -- Drop and recreate is_staff_or_superuser function
            DROP FUNCTION is_staff_or_superuser();

            -- Create updated function to check role from session variable
            CREATE FUNCTION is_staff_or_superuser() RETURNS BOOLEAN AS $$
            DECLARE
                user_role TEXT;
            BEGIN
                -- Get the role from session variable
                user_role := current_setting('app.current_user_role', true);

                -- Check if role is staff or superuser
                RETURN user_role IN ('staff', 'superuser');
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Create helper function to get current role
            CREATE FUNCTION get_current_user_role() RETURNS TEXT AS $$
            BEGIN
                RETURN COALESCE(
                    current_setting('app.current_user_role', true),
                    'user'
                );
            END;
            $$ LANGUAGE plpgsql SECURITY DEFINER;

            -- Grant execute permissions
            GRANT EXECUTE ON FUNCTION get_current_user_role() TO PUBLIC;
            """,
            reverse_sql="""
            -- Drop the role function
            DROP FUNCTION get_current_user_role();

            -- Drop and recreate is_staff_or_superuser function
            DROP FUNCTION is_staff_or_superuser();

            -- Restore old is_staff_or_superuser function that queries the users table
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
            """
        ),
    ]
