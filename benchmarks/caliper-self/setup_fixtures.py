"""Generate deterministic fixtures for Caliper self-benchmarks (G5)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
GEN_DIR = BASE_DIR / ".generated"
MONOREPO_DIR = GEN_DIR / "monorepo"
STORE_DIR = GEN_DIR / "store-5000"


def generate_monorepo(root: Path) -> None:
    """Create a small deterministic polyglot monorepo for `caliper inspect`."""
    root.mkdir(parents=True, exist_ok=True)
    # Python service
    py_dir = root / "services" / "api"
    py_dir.mkdir(parents=True, exist_ok=True)
    (py_dir / "pyproject.toml").write_text(
        '[project]\nname = "api-svc"\nversion = "0.1.0"\ndependencies = ["fastapi"]\n',
        encoding="utf-8",
    )
    for i in range(10):
        (py_dir / f"mod_{i}.py").write_text(
            f"def fn_{i}(x: int) -> int:\n    return x + {i}\n", encoding="utf-8"
        )

    # Node package
    js_dir = root / "apps" / "web"
    js_dir.mkdir(parents=True, exist_ok=True)
    (js_dir / "package.json").write_text(
        json.dumps({"name": "web-app", "version": "0.1.0", "dependencies": {"express": "4.0.0"}}),
        encoding="utf-8",
    )
    (js_dir / "tsconfig.json").write_text(
        '{"compilerOptions": {"strict": true}}\n', encoding="utf-8"
    )
    for i in range(10):
        (js_dir / f"comp_{i}.ts").write_text(
            f"export const val{i}: number = {i};\n", encoding="utf-8"
        )

    # Rust crate
    rs_dir = root / "crates" / "core"
    (rs_dir / "src").mkdir(parents=True, exist_ok=True)
    (rs_dir / "Cargo.toml").write_text(
        '[package]\nname = "core-lib"\nversion = "0.1.0"\nedition = "2021"\n', encoding="utf-8"
    )
    (rs_dir / "src" / "lib.rs").write_text(
        "pub fn add(a: i32, b: i32) -> i32 { a + b }\n", encoding="utf-8"
    )


def generate_store(root: Path, event_count: int = 5000) -> None:
    """Create a deterministic `.caliper/` store with `event_count` JSONL history events."""
    cal_dir = root / ".caliper"
    (cal_dir / "history").mkdir(parents=True, exist_ok=True)
    (cal_dir / "config.yaml").write_text(
        'schema_version: "1.7"\nproject:\n  name: self-bench-store\n',
        encoding="utf-8",
    )
    lines = []
    for i in range(event_count):
        rec = {
            "schema_version": "1.0",
            "id": f"evt-{i:06d}",
            "event": "benchmark_run",
            "created_at": f"2026-01-01T00:{(i // 60) % 60:02d}:{i % 60:02d}Z",
            "benchmark_name": f"bench-{i % 5}",
            "status": "completed",
        }
        lines.append(json.dumps(rec, separators=(",", ":")))
    (cal_dir / "history" / "events.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Caliper self-benchmark fixtures.")
    parser.add_argument("--events", type=int, default=5000)
    args = parser.parse_args()
    generate_monorepo(MONOREPO_DIR)
    generate_store(STORE_DIR, event_count=args.events)
    print(f"Generated fixtures in {GEN_DIR} (events={args.events})")


if __name__ == "__main__":
    main()
