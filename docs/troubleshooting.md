# Troubleshooting

## `caliper init` refuses to overwrite existing config (exit code `2`)

`caliper init` never overwrites `.caliper/config.yaml` silently. Pass `--force` to create a timestamped backup in `.caliper/backups/` and write a fresh config.

## `caliper validate` exits with code `2` vs `5`

- **Exit `2`:** `.caliper/config.yaml` is missing, invalid YAML, uses an unsupported `schema_version`, or contains unknown/misspelled keys.
- **Exit `5`:** One or more JSON/JSONL files under `.caliper/` failed parsing, contain a truncated trailing JSONL line, or have a newer unsupported record `schema_version`.

## Lock timeout (`LockTimeoutError`)

If a previous process crashed while holding a `.lock` file, `FileLock` checks whether the recorded PID is still alive and cleans up stale locks automatically. On network filesystems (NFS/SMB), advisory locks are not guaranteed; run Caliper on a local filesystem.

## `caliper doctor` reports `git: unavailable`

`git` is optional. `caliper doctor` reports missing optional tools as `unavailable` without failing.
