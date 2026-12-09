#!/bin/sh
set -eu
password=$(cat /run/lab-secrets/pg-migrator)
export AGNOBET_DATABASE_URL="postgresql+asyncpg://agnobet_lab_migrator:${password}@postgres:5432/agnobet_lab"
export AGNOBET_REDIS_URL='redis://redis:6379/0'
export AGNOBET_TELEMETRY_ACCESS=disabled
cd /lab
exec alembic -c /lab/alembic.ini -x role=agnobet_owner_v1 upgrade 0012
