# Project Detection (`caliper inspect`)

`caliper inspect` inspects a project **without executing any project code** (never runs `setup.py`, `package.json` scripts, `cargo build`, or `gradle`).

## What Is Detected

| Ecosystem | Manifest / Signal Files |
|---|---|
| Python | `pyproject.toml`, `requirements*.txt`, `setup.py`/`setup.cfg` (text only), `uv.lock`, `poetry.lock`, `Pipfile.lock`, `.python-version`, `pytest.ini` |
| Rust | `Cargo.toml` (`[package]`, `[workspace]`, `[[bench]]`, `criterion`), `Cargo.lock`, `rust-toolchain(.toml)` |
| JavaScript | `package.json` (`engines`, `packageManager`, `workspaces`, deps, script names only), lockfiles (`npm`, `yarn`, `pnpm`, `bun`), `.nvmrc` |
| TypeScript | `tsconfig.json`, `typescript` dependency |
| Java | `pom.xml` (safe XML), `build.gradle(.kts)` (text heuristic) |
| C/C++ | `CMakeLists.txt`, `meson.build`, `vcpkg.json`, `conanfile.txt` |
| Go | `go.mod`, `go.work`, `*_test.go` (`func Benchmark*`) |
| .NET | `*.csproj` (safe XML), `*.sln`, `global.json` |
| Generic | File-type census and likely entry points (`main.*`, `Makefile`, `scripts/*`) |

## Confidence and `declared` vs `observed`

- **High confidence:** Structured manifest keys (`pyproject.toml`, `Cargo.toml`, `package.json`, `pom.xml`, `*.csproj`, `go.mod`).
- **Medium confidence:** Secondary markers (`requirements*.txt`, `meson.build`, `rust-toolchain`).
- **Low confidence:** Text heuristics (`setup.py`, `build.gradle`, `CMakeLists.txt`, hotspot filename/size heuristics).
- **Declared vs observed:** Manifest entries are always reported as `declared`. Passing `--deep` performs a bounded static import scan to upgrade findings to `observed` with file/line evidence.
- **Ambiguity and conflicts:** Multiple ecosystems in one root are all reported; conflicting lockfiles are reported as conflicts with both pieces of evidence.

## Safety and Bounds

- **No symlinks:** `FileIndex` never follows symlinked files or symlinked directories (cycle-safe).
- **XML hardening:** `pom.xml` and `*.csproj` containing `<!DOCTYPE` or `<!ENTITY` are rejected before parsing (stdlib `xml.etree.ElementTree`, no external XML dependency).
- **Bounded traversal:** Default caps (`max_depth=8`, `max_files=5000`, `max_file_bytes=524288`) are explicitly reported when reached.
- **Deterministic `project_id`:** `proj-<sha256(normalized_name)[:12]>`.
- **Read-only by default:** `caliper inspect` writes nothing unless `--save` is passed.
