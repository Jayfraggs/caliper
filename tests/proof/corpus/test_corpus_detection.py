"""X7 T1/T2: Corpus manifest validation and pinned real-repo inspection (F7, F8, F9, S1)."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.cli_runner import run_caliper
from proof.helpers import assert_expected_unsupported

ROOT = Path(__file__).resolve().parents[3]
CORPUS_YAML = ROOT / "proof" / "corpus.yaml"
PERMISSIVE_LICENSES = {"MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "Unlicense", "ISC"}
_SHA40_RE = re.compile(r"^[0-9a-f]{40}$")


def _load_corpus() -> list[dict[str, Any]]:
    data = yaml.safe_load(CORPUS_YAML.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and isinstance(data.get("projects"), list)
    return data["projects"]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F8", "F9")
def test_corpus_manifest_is_pinned_and_permissive() -> None:
    projects = _load_corpus()
    langs = {str(p["language"]) for p in projects}
    expected_langs = {"python", "javascript", "typescript", "go", "rust", "java", "csharp", "cpp"}
    assert langs == expected_langs, f"Corpus languages {sorted(langs)} != {sorted(expected_langs)}"
    for p in projects:
        assert _SHA40_RE.match(str(p["commit"])), f"{p['id']}: commit not pinned 40-char SHA"
        assert str(p["license"]) in PERMISSIVE_LICENSES, f"{p['id']}: license {p['license']!r}"
        assert str(p["url"]).startswith("https://github.com/"), f"{p['id']}: invalid URL"
        assert p.get("mode") in ("inspect-only", "benchmark")


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F7", "F8", "S1")
def test_corpus_shallow_fetch_and_inspect_small_repos(tmp_path: Path) -> None:
    """Shallow-fetch two tiny pinned repos (gjson/go and cjson/cpp) and inspect read-only."""
    projects = {str(p["id"]): p for p in _load_corpus()}
    for pid in ("gjson", "cjson"):
        entry = projects[pid]
        dest = tmp_path / pid
        dest.mkdir()
        proc = subprocess.run(
            ["git", "init", "-q"],
            cwd=dest,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            assert_expected_unsupported(
                capability="git",
                observed_status="missing_dependency",
                expected_statuses=("missing_dependency",),
                reason="git unavailable for corpus shallow fetch",
            )
            return
        fetch = subprocess.run(
            ["git", "fetch", "--depth", "1", str(entry["url"]), str(entry["commit"])],
            cwd=dest,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if fetch.returncode != 0:
            assert_expected_unsupported(
                capability="network_git_fetch",
                observed_status="unavailable",
                expected_statuses=("unavailable",),
                reason=f"Cannot shallow-fetch {entry['repo']} in this environment",
            )
            return
        subprocess.run(["git", "checkout", "-q", "FETCH_HEAD"], cwd=dest, check=True)
        r = run_caliper(["--project", str(dest), "inspect", "--json"], cwd=dest)
        assert r.exit_code == 0 and r.data is not None, r.combined
        got_langs: set[str] = set()
        for root_entry in r.data.get("roots", []):
            for eco in root_entry.get("ecosystems", []):
                got_langs.add(str(eco).lower())
        for exp in entry["expected_ecosystems"]:
            assert exp.lower() in got_langs, f"{pid}: expected {exp}, got {sorted(got_langs)}"
