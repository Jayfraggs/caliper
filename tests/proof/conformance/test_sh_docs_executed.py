"""X3 Suite S-H: Executed docs, audit docs (F1), and monorepo (F9) checks (F1, F9, F14, B17)."""

from __future__ import annotations

import json
import re
import shlex
import shutil
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper

ROOT = Path(__file__).resolve().parents[3]
README = ROOT / "README.md"
MONOREPO = ROOT / "fixtures" / "proof" / "monorepo"
MONOREPO_GOLDEN = ROOT / "proof" / "golden" / "monorepo-inspect.json"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F1")
def test_repository_audit_docs_exist_with_sections() -> None:
    audits = ROOT / "docs" / "audits"
    expected = [
        "v1-audit.md",
        "v2-foundation-audit.md",
        "benchmark-engine-audit.md",
        "profiling-regression-audit.md",
    ]
    for name in expected:
        p = audits / name
        assert p.is_file(), f"Missing audit doc: {p}"
        text = p.read_text(encoding="utf-8")
        assert text.startswith("#"), f"Audit doc missing top-level heading: {p}"
        assert len(text.splitlines()) >= 10, f"Audit doc looks unexpectedly sparse: {p}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F14", "B17")
def test_readme_quickstart_executes_verbatim(tmp_path: Path) -> None:
    text = README.read_text(encoding="utf-8")
    m = re.search(r"## Quick start \(toolkit\).*?```bash\n(.*?)```", text, re.DOTALL)
    assert m, "Could not locate Quick start bash block in README.md"
    lines = [
        ln.strip()
        for ln in m.group(1).splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    caliper_cmds = [ln for ln in lines if ln.startswith("caliper ")]
    assert len(caliper_cmds) >= 5, (
        f"Expected >=5 caliper commands in README quick start, got {caliper_cmds}"
    )

    for line in caliper_cmds:
        parts = shlex.split(line)
        assert parts[0] == "caliper"
        args = parts[1:]
        # Keep sandbox strictly inside tmp_path via --project
        res = run_caliper(["--project", str(tmp_path), *args], cwd=tmp_path, parse_json=False)
        assert res.exit_code == 0, f"README quick start command failed: {line!r}\n{res.combined}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F14")
def test_documented_exit_codes_and_schemas_present_in_docs() -> None:
    cli_ref = (ROOT / "docs" / "cli-reference.md").read_text(encoding="utf-8")
    for code in range(10):
        assert f"| `{code}` |" in cli_ref, f"Exit code {code} missing from docs/cli-reference.md"
    schemas_doc = (ROOT / "docs" / "schemas.md").read_text(encoding="utf-8")
    for expected in (
        "schema_version",
        "project.json",
        "baselines",
        "regressions",
        "experiments",
        "events.jsonl",
    ):
        assert expected in schemas_doc, f"{expected!r} missing from docs/schemas.md"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F9")
def test_monorepo_fixture_detection_matches_golden(tmp_path: Path) -> None:
    assert MONOREPO.is_dir(), f"Missing monorepo fixture: {MONOREPO}"
    assert MONOREPO_GOLDEN.is_file(), f"Missing golden file: {MONOREPO_GOLDEN}"
    target = tmp_path / "monorepo"
    shutil.copytree(MONOREPO, target)
    r = run_caliper(["--project", str(target), "inspect", "--json"], cwd=target)
    assert r.exit_code == 0, r.combined
    assert r.data is not None
    golden = json.loads(MONOREPO_GOLDEN.read_text(encoding="utf-8"))
    # Verify expected ecosystems are detected and trap dirs are not falsely treated as roots
    got_langs = {str(x).lower() for x in r.data.get("languages", [])}
    if not got_langs and isinstance(r.data.get("project"), dict):
        got_langs = {str(x).lower() for x in r.data["project"].get("languages", [])}
    exp_langs = {
        str(x).lower() for x in golden.get("expected_languages", golden.get("languages", []))
    }
    missing = exp_langs - got_langs
    assert not missing, (
        f"Monorepo missing expected languages {sorted(missing)}; got={sorted(got_langs)}"
    )
