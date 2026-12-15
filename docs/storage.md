# Local Storage (`JsonStorage`)

Caliper stores all project data locally under `.caliper/` using UTF-8 encoding and `\n` line endings.

## Directory Layout

Created by `caliper init`:

- `.caliper/config.yaml` — strict YAML configuration
- `.caliper/project.json` — project metadata
- `.caliper/.gitignore` — ignores `benchmarks/raw/`, `profiles/`, `cache/`, `database/`, `backups/`, `*.lock`, and `*.tmp.*` by default
- `benchmarks/definitions/`, `benchmarks/raw/`, `benchmarks/summaries/`
- `profiles/`, `baselines/`, `experiments/`, `history/`, `reports/`, `cache/`, `backups/`, `database/`

## Guarantees and Limits

- **Atomic JSON writes:** Writes to a temporary file in the same directory, flushes and `fsync`s, then calls `os.replace` (with bounded retry on Windows `PermissionError`). Orphaned `*.tmp.*` files are cleaned up on storage startup.
- **Exclusive create:** Immutable records (such as baselines) use `x` mode (`create_exclusive_json`) and raise `StorageExistsError` rather than overwriting.
- **JSONL append & recovery:** Appends are serialized under an advisory `FileLock` with a single `os.write` + `fsync`. Reading tolerates and reports at most one truncated trailing line from an interrupted append without losing earlier records.
- **Cross-platform file locking:** Uses `fcntl.flock` on POSIX and `msvcrt.locking` on Windows, with timeout and stale-PID cleanup. **Advisory locks do not guarantee mutual exclusion on network filesystems (NFS/SMB).**
- **Corruption & schema checks:** Invalid JSON raises `StorageCorruptError` naming the file; records with a newer `schema_version` raise `UnsupportedSchemaError` non-destructively.
