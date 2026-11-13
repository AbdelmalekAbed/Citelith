#!/usr/bin/env bash
set -euo pipefail

# Invoked by the official image once, on an empty volume. Never enable shell tracing.
: "${EVIDOC_BOOTSTRAP_MIGRATOR_PASSWORD:?bootstrap credential required}"
: "${EVIDOC_BOOTSTRAP_RUNTIME_PASSWORD:?bootstrap credential required}"

psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --no-psqlrc \
  --set ON_ERROR_STOP=1 <<'SQL'
\getenv migrator_password EVIDOC_BOOTSTRAP_MIGRATOR_PASSWORD
\getenv runtime_password EVIDOC_BOOTSTRAP_RUNTIME_PASSWORD
-- Do not log password-bearing provisioning statements, including on errors.
SET log_statement = 'none';
SET log_min_error_statement = 'panic';
SET password_encryption = 'scram-sha-256';
BEGIN;
CREATE ROLE evidoc_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE evidoc_migrator LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'migrator_password';
CREATE ROLE evidoc_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD :'runtime_password';
GRANT evidoc_owner TO evidoc_migrator WITH INHERIT FALSE, SET TRUE;
ALTER DATABASE evidoc OWNER TO evidoc_owner;
REVOKE ALL ON DATABASE evidoc FROM PUBLIC;
GRANT CONNECT ON DATABASE evidoc TO evidoc_migrator, evidoc_runtime;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA evidoc AUTHORIZATION evidoc_owner;
CREATE SCHEMA extensions AUTHORIZATION evidoc_owner;
CREATE EXTENSION vector WITH SCHEMA extensions;
GRANT USAGE ON SCHEMA evidoc, extensions TO evidoc_runtime;
ALTER ROLE evidoc_runtime IN DATABASE evidoc SET search_path = evidoc, extensions, pg_catalog;
ALTER DEFAULT PRIVILEGES FOR ROLE evidoc_owner IN SCHEMA evidoc REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;
COMMIT;
SQL

unset EVIDOC_BOOTSTRAP_MIGRATOR_PASSWORD EVIDOC_BOOTSTRAP_RUNTIME_PASSWORD
