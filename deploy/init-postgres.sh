#!/bin/sh
# Official Postgres entrypoint executes this only for a NEW empty volume.
set -eu
APP_PASSWORD=$(cat /run/secrets/app_db_password)
export APP_PASSWORD
psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<'SQL'
\getenv app_password APP_PASSWORD
CREATE ROLE assorti LOGIN PASSWORD :'app_password' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE assorti_beta OWNER assorti;
SQL
unset APP_PASSWORD
