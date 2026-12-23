"""X3 Suite S-J: Packaging metadata, wheel and sdist contents (Q6)."""

from __future__ import annotations

import email.parser
import importlib.util
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from proof.helpers import assert_expected_unsupported

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q6")
def test_wheel_and_sdist_contents_and_metadata(tmp_path: Path) -> None:
    if importlib.util.find_spec("build") is None:
        assert_expected_unsupported(
            capability="build",
            observed_status="missing_dependency",
            expected_statuses=("missing_dependency",),
            reason="Python `build` frontend is not installed in this environment",
        )
        return
    outdir = tmp_path / "dist"
    outdir.mkdir()
    proc = subprocess.run(
        [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(outdir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert proc.returncode == 0, f"build failed:\n{proc.stdout}\n{proc.stderr}"

    wheels = list(outdir.glob("*.whl"))
    sdists = list(outdir.glob("*.tar.gz"))
    assert len(wheels) == 1, f"Expected 1 wheel, got {wheels}"
    assert len(sdists) == 1, f"Expected 1 sdist, got {sdists}"

    # Wheel checks
    with zipfile.ZipFile(wheels[0]) as zf:
        names = set(zf.namelist())
        assert any(n.endswith("caliper/py.typed") for n in names), "Missing py.typed in wheel"
        assert any("caliper/_skill/SKILL.md" in n for n in names), "Missing bundled skill in wheel"
        assert any("LICENSE" in n for n in names), "Missing LICENSE in wheel"
        assert not any(n.startswith("tests/") for n in names), "Tests leaked into wheel"
        assert not any("fixtures/proof/" in n for n in names), "Proof fixtures leaked into wheel"
        meta_name = next(n for n in names if n.endswith(".dist-info/METADATA"))
        meta = email.parser.Parser().parsestr(zf.read(meta_name).decode("utf-8"))
        assert meta["Name"] == "caliper-perf"
        assert meta["Requires-Python"] == ">=3.11"
        reqs = {
            r.split(";")[0].strip().lower()
            for r in meta.get_all("Requires-Dist", [])
            if "extra ==" not in r
        }
        assert any(r.startswith("typer") for r in reqs)
        assert any(r.startswith("pydantic") for r in reqs)
        assert any(r.startswith("pyyaml") for r in reqs)
        entry_name = next(n for n in names if n.endswith(".dist-info/entry_points.txt"))
        assert "caliper = caliper.cli:app" in zf.read(entry_name).decode("utf-8")

    # Sdist checks
    with tarfile.open(sdists[0], "r:gz") as tf:
        snames = tf.getnames()
        assert any(n.endswith("/LICENSE") for n in snames), "Missing LICENSE in sdist"
        assert any(n.endswith("/pyproject.toml") for n in snames), "Missing pyproject.toml in sdist"
        assert not any("/tests/proof/" in n for n in snames), "tests/proof leaked into sdist"
        assert not any("/fixtures/proof/" in n for n in snames), "fixtures/proof leaked into sdist"
        assert not any("/proof/" in n and "/tests/" not in n for n in snames), (
            "proof/ leaked into sdist"
        )
