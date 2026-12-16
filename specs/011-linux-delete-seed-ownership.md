# Linux delete after OpsAi seed

Tracer: `ham delete` removes a Linux bind-mounted agent after OpsAi seed, including agents already left behind by a failed delete.

## Problem

On Linux, `/opt/data` is the host directory bind mount. Seed runs after the container is up:

1. `docker exec --user root mkdir -p /opt/data/skills/erpnext/scripts`
2. `docker cp` of `SOUL.md` and skill files
3. `chmod +x` the script

Those paths are owned by root on the host. Hermes stage2 only chowns `skills/` at boot, so seed files created later stay root-owned. `ham delete` then `shutil.rmtree` as the operator and hits `PermissionError` on `skills/erpnext`.

The container is already gone when that happens, so a retry still fails.

## Behavior

1. After seed copy, `chown` seeded paths to the host operator uid/gid (`HERMES_UID` / `HERMES_GID`).
2. `ham delete` and host restore `rmtree`: on `PermissionError`, chown the data directory via a short-lived Alpine container, then retry.
3. Surface remaining removal failures as `InstallError` (no raw traceback).

## Status

Implemented: seed chowns skills + SOUL.md; delete/restore reclaim on `PermissionError`.

## Out of scope

- Changing Hermes image boot chown
- `chown -R` of the whole `/opt/data` tree on every seed
- Migrating agents except through the delete recover path
