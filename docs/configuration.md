# Configuration Reference

Caliper configuration lives at `.caliper/config.yaml` and is validated strictly using Pydantic v2 (`extra="forbid"`). Unknown keys in a same-version file fail validation with exit code `2`.

## Schema `1.0` Keys (P1)

```yaml
schema_version: "1.0"
project:
  name: auto
  root: "."
  detection: automatic
platform:
  target: auto
storage:
  backend: json
  directory: .caliper
safety:
  autonomy: guarded
  allow_production_targets: false
  require_approval_for_dependencies: true
  require_approval_for_destructive_operations: true
  default_timeout_seconds: 300
```

| Key | Type / Allowed Values | Default | Description |
|---|---|---|---|
| `schema_version` | `"1.0"` | `"1.0"` | Config schema version |
| `project` | mapping | — | Project identification settings |
| `project.name` | non-empty string | `"auto"` | Project name (`auto` uses root directory name) |
| `project.root` | non-empty string | `"."` | Project root path |
| `project.detection` | `"automatic"` \| `"manual"` | `"automatic"` | Project detection mode |
| `platform` | mapping | — | Target platform settings |
| `platform.target` | `"auto"` \| `"linux"` \| `"windows"` \| `"macos"` | `"auto"` | Expected target OS |
| `storage` | mapping | — | Local storage settings |
| `storage.backend` | `"json"` | `"json"` | Canonical storage backend |
| `storage.directory` | non-empty string | `".caliper"` | Local Caliper data directory |
| `safety` | mapping | — | Guarded autonomy and safety limits |
| `safety.autonomy` | `"guarded"` | `"guarded"` | Autonomy mode (`guarded` is the only accepted value) |
| `safety.allow_production_targets` | boolean | `false` | Whether production targets may be proposed (still RED) |
| `safety.require_approval_for_dependencies` | boolean | `true` | Require AMBER approval for dependency changes |
| `safety.require_approval_for_destructive_operations` | boolean | `true` | Require RED approval for destructive operations |
| `safety.default_timeout_seconds` | integer >= 1 | `300` | Default subprocess timeout in seconds |

## Schema Migrations

- Migrations run on the raw YAML mapping so unknown fields in compatible records are preserved.
- Before modifying `.caliper/config.yaml`, a backup is written to `.caliper/backups/<timestamp>-config.yaml`.
- Downgrades and versions newer than supported are rejected with an error.
