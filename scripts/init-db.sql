-- MathTricks — production database bootstrap (Phase 19, D-089).
--
-- Runs once, on an EMPTY data directory (Docker's docker-entrypoint-initdb.d).
-- Its whole job is the thing D-087 refuses to boot without: an application
-- role that row-level security actually applies to.
--
-- Why this is not in a migration: creating roles needs CREATEROLE and is a
-- cluster-level operation, while migrations are per-database schema changes
-- run by the app. Mixing them means the app needs privileges it should never
-- have.

\set ON_ERROR_STOP on

-- The application role. NOT superuser, NOT the owner of anything, and
-- explicitly NOBYPASSRLS — which is the default, but stated because the default
-- is precisely what a copy-paste "GRANT ALL" tends to undo.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'mathtricks_app') THEN
        CREATE ROLE mathtricks_app LOGIN
            NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS
            PASSWORD 'CHANGE_ME_VIA_ENV';
    END IF;
END
$$;

-- The password is set from the environment by the deploy script, never
-- committed: `ALTER ROLE mathtricks_app PASSWORD :'app_password'`.
-- Left as a placeholder here so a leaked init file is not a leaked credential.

-- READ COMMITTED is the default; stated so "we never changed it" is visible.
ALTER ROLE mathtricks_app SET default_transaction_isolation = 'read committed';

-- The API owns no tables. Migrations run as the owner (the `migrate` service
-- connects as mathtricks_owner); the API only reads and writes rows. That split
-- is what makes "the app cannot drop a table it does not like" true rather than
-- aspirational.
--
-- Grants for the tables themselves are applied after migrations, because the
-- tables do not exist yet at init time. See scripts/grant-app-role.sql.
