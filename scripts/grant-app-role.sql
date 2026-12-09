-- Grant the application role only what it needs (Phase 19, D-089).
--
-- Run AFTER `alembic upgrade head`, as the database owner:
--     psql -U mathtricks_owner -d mathtricks -f scripts/grant-app-role.sql
--
-- Deliberately no DDL: no CREATE, no ALTER, no DROP. A compromised API process
-- should be able to read and write rows, not reshape the schema or drop an
-- audit table. That constraint is the point of having a separate role at all —
-- RLS protects against cross-tenant reads, this protects against the app
-- itself becoming the attacker's tool.

\set ON_ERROR_STOP on

GRANT USAGE ON SCHEMA public TO mathtricks_app;

-- Row access, not schema access.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO mathtricks_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO mathtricks_app;

-- Future tables get the same rights automatically, so a forgotten GRANT after
-- a migration becomes "works" instead of "500 at 3am".
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO mathtricks_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO mathtricks_app;

-- Verify the posture we just claimed, and fail loudly if it is not true.
DO $$
DECLARE
    is_super boolean;
    bypasses boolean;
    policies int;
BEGIN
    SELECT rolsuper, rolbypassrls INTO is_super, bypasses
      FROM pg_roles WHERE rolname = 'mathtricks_app';

    IF is_super OR bypasses THEN
        RAISE EXCEPTION
            'mathtricks_app is superuser=% BYPASSRLS=% — RLS would be silently ignored',
            is_super, bypasses;
    END IF;

    SELECT count(*) INTO policies
      FROM pg_policies WHERE policyname = 'tenant_isolation';
    IF policies = 0 THEN
        RAISE EXCEPTION 'no tenant_isolation policies: run alembic upgrade head first';
    END IF;

    RAISE NOTICE 'app role OK: superuser=%, bypassrls=%, policies=%',
        is_super, bypasses, policies;
END
$$;
