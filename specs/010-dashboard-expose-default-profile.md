# Dashboard expose + default profile name

Tracer: optional LAN bind for the host-published dashboard, and name the root Hermes profile instead of creating a second one.

## Expose

Default publish stays localhost-only. Opt in with `--expose`.

| Mode | Docker publish | Marker |
|------|----------------|--------|
| default | `127.0.0.1:<host-port>:9119` | omit `.dashboard_expose` |
| exposed | `0.0.0.0:<host-port>:9119` | `.dashboard_expose` contains `1\n` |

- Browser / OpsAi printed URLs stay as today (`http://127.0.0.1:<port>`, site-network gateway). Only the Docker bind changes.
- `ham create … --expose` writes the marker and publishes `0.0.0.0`.
- `ham update <agent> --expose` / `--no-expose` (exactly one required). Recreate the container only when the bind would change (same name, data mount/volume, host port, env, network alias). No re-seed, no profile changes.
- After remove, if the new `docker run` fails: restore the previous marker and attempt recreate with the previous bind; then raise.
- `ham list` and `ham info` show Expose `yes` / `no` from the marker.

## Default profile name

On **new** `ham create` only:

1. Start gateway (`HERMES_HOME=/opt/data` → root profile id `default`).
2. Do **not** run `hermes profile create`.
3. Best-effort: `hermes profile rename default <agent-name>` (Hermes display name; canonical id stays `default`). Warn and continue if rename fails.

Existing agents that already have `default` + a named profile are left alone.

## Commands

```bash
ham create <agent> --site <fm-site> --user <name> [--expose]
ham update <agent> --expose|--no-expose [--site <fm-site>]
```

## Files

- `hermes_agent_manager/dashboard_expose.py` — marker helpers
- `docker_runner.py` — publish host; `rename_default_profile`
- `installer.py` — `--expose` on create; rename instead of create
- `agent_control.py` — `update_expose`
- `cli.py` / `display.py` — `update`, Expose column
- Tests for create expose, rename argv, update no-op / flip / rollback
