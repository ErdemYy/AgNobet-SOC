#!/bin/sh
set -eu
LAB_MIGRATOR=$(cat /run/lab-secrets/pg-migrator)
LAB_RUNTIME=$(cat /run/lab-secrets/pg-runtime)
PGPASSWORD=$(cat /run/lab-secrets/pg-bootstrap)
export LAB_MIGRATOR LAB_RUNTIME PGPASSWORD

psql -X -w -h /tmp -U lab_bootstrap -d agnobet_lab -v ON_ERROR_STOP=1 <<'SQL'
\getenv migrator_password LAB_MIGRATOR
\getenv runtime_password LAB_RUNTIME
BEGIN;
CREATE ROLE agnobet_owner_v1 NOLOGIN;
CREATE ROLE agnobet_lab_migrator LOGIN NOINHERIT PASSWORD :'migrator_password';
CREATE ROLE agnobet_lab_runtime LOGIN NOINHERIT PASSWORD :'runtime_password';
GRANT agnobet_owner_v1 TO agnobet_lab_migrator;
REVOKE ALL ON DATABASE agnobet_lab FROM PUBLIC;
GRANT CONNECT ON DATABASE agnobet_lab TO agnobet_lab_runtime, agnobet_lab_migrator;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO agnobet_owner_v1;
GRANT USAGE ON SCHEMA public TO agnobet_lab_runtime;
COMMIT;
SQL
