#!/bin/sh
# One PostgreSQL server, one database and login per service (decision D12).
# Runs on every `up` and only creates what is missing, so new services work on existing volumes.
set -e
export PGPASSWORD="$POSTGRES_PASSWORD"
psql_admin() { psql -v ON_ERROR_STOP=1 -h postgres -U postgres -d postgres -tAq "$@"; }

create() { # name password [CREATEDB]
  psql_admin <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '$1') THEN
    CREATE ROLE $1 LOGIN PASSWORD '$2' $3;
  END IF;
END \$\$;
SQL
  if [ -z "$(psql_admin -c "SELECT 1 FROM pg_database WHERE datname = '$1'")" ]; then
    psql_admin -c "CREATE DATABASE $1 OWNER $1"
    echo "created database $1"
  fi
}

create keycloak "$KEYCLOAK_DB_PASSWORD"
create temporal "$TEMPORAL_DB_PASSWORD" CREATEDB
create scan "$SCAN_DB_PASSWORD"
create profile "$PROFILE_DB_PASSWORD"
create catalog "$CATALOG_DB_PASSWORD"
create progress "$PROGRESS_DB_PASSWORD"
create notification "$NOTIFICATION_DB_PASSWORD"
echo "databases ready"
