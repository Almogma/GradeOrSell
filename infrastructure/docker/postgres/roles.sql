-- Creates the role the application runs as. Run once per database, connected to it as
-- the owner role that also runs migrations:
--   psql "$OWNER_URL" -v app_password="..." -f roles.sql
-- The role owns nothing, so it cannot change tables or switch off row-level security.
SELECT format('CREATE ROLE gradeorsell_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'gradeorsell_app')
\gexec
SELECT format('ALTER ROLE gradeorsell_app PASSWORD %L', :'app_password')
\gexec
GRANT USAGE ON SCHEMA public TO gradeorsell_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gradeorsell_app;
