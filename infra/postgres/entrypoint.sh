#!/usr/bin/env bash
set -euo pipefail

# Compose file secrets are host bind mounts: mode/uid remapping is not portable.
# Read owner-only host files during the official image's root bootstrap, before
# it drops to postgres. init.sh is sourced and unsets these after role creation.
if [ ! -s "${PGDATA:?}/PG_VERSION" ]; then
  export EVIDOC_BOOTSTRAP_MIGRATOR_PASSWORD
  export EVIDOC_BOOTSTRAP_RUNTIME_PASSWORD
  EVIDOC_BOOTSTRAP_MIGRATOR_PASSWORD="$(cat /run/secrets/migrator_password)"
  EVIDOC_BOOTSTRAP_RUNTIME_PASSWORD="$(cat /run/secrets/runtime_password)"
fi
exec /usr/local/bin/docker-entrypoint.sh "$@"
