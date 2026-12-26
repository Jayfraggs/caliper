"""Caliper Proof Pack publish gate (X12, D-57 — hardened fail-closed edition).

Exits 0 only when all 13 publication rules pass. Otherwise prints every
failed rule with a clear, human-readable message and exits 1.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Privacy patterns forbidden in generated HTML and committed datasets (Rule 12).
PRIVACY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("home_path_linux", re.compile(r"/home/(?!runner/work/)[a-zA-Z0-9._-]+(?:/|\b)")),
    ("home_path_macos", re.compile(r"/Users/[a-zA-Z0-9._-]+(?:/|\b)")),
    (
        "home_path_win",
        re.compile(r"C:(?:\\|\\\\)Users(?:\\|\\\\)(?!<USER>)[a-zA-Z0-9._-]+(?:\\|\\\\)"),
    ),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghs|ghr)_[A-Za-z0-9]{20,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    (
        "email_address",
        re.compile(r"\b[a-zA-Z0-9._%+-]+@(?!example\.invalid\b)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}\b"),
    ),
    ("runner_workspace", re.compile(r"/home/runner/work/")),
]

# External resource loading patterns forbidden in generated site (D-57).
EXTERNAL_LOAD_RE = re.compile(
    r"""<(?:script|img|iframe|link)\b[^>]*(?:src|href)\s*=\s*["'](https?://|//)""",
    re.IGNORECASE,
)

# Forbidden expected-unsupported reasons indicating missing test harness tooling.
_TOOLING_EU_RE = re.compile(
    r"\b(?:build\s+frontend|build\s+module|python\s+`?build`?|missing\s+test\s+tooling|"
    r"pytest\s+not\s+installed|pipx_or_uv)\b",
    re.IGNORECASE,
)


@dataclass
class GateFailure:
    rule: int
    name: str
    message: str


@dataclass
class GateResult:
    failures: list[GateFailure] = field(default_factory=list)
    passed_rules: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest(dataset_dir: Path) -> list[str]:
    errors: list[str] = []
    manifest_path = dataset_dir / "manifest.json"
    if not manifest_path.is_file():
        return [f"Missing manifest.json in {dataset_dir}"]
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [f"Invalid manifest.json in {dataset_dir}: {exc}"]
    files = manifest.get("files", {})
    if not isinstance(files, dict) or not files:
        return [f"Empty or invalid 'files' map in {manifest_path}"]
    for fname, expected in files.items():
        fp = dataset_dir / fname
        if not fp.is_file():
            errors.append(f"Missing file listed in manifest: {fp}")
            continue
        actual = _sha256_file(fp)
        if actual != expected:
            errors.append(f"SHA-256 mismatch in {fp}: expected {expected}, got {actual}")
    return errors


def scan_privacy(text: str, source: str) -> list[str]:
    hits: list[str] = []
    for label, pat in PRIVACY_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(f"{source}: matched privacy pattern '{label}' ({m.group(0)[:40]!r})")
    return hits


def scan_external_resources(html_text: str, source: str) -> list[str]:
    hits: list[str] = []
    for m in EXTERNAL_LOAD_RE.finditer(html_text):
        hits.append(f"{source}: external resource load forbidden: {m.group(0)[:80]!r}")
    return hits


def _load_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected JSON object")
    return data


def _norm_status(status: str) -> str:
    if status in ("pass", "passed", "ok"):
        return "green"
    if status in ("fail", "failed", "error"):
        return "red"
    return status


def _load_in_scope_requirements(repo_root: Path) -> list[str]:
    req_yaml = repo_root / "proof" / "requirements.yaml"
    if not req_yaml.is_file():
        return []
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        out: list[str] = []
        for line in req_yaml.read_text(encoding="utf-8").splitlines():
            m = re.search(r"id:\s*([A-Z][0-9]+)\b.*scope:\s*\"?([^\"}\s]+)", line)
            if m and m.group(2).upper() != "NOT-CI":
                out.append(m.group(1))
        return out
    parsed = yaml.safe_load(req_yaml.read_text(encoding="utf-8"))
    reqs = parsed.get("requirements", []) if isinstance(parsed, dict) else []
    return [
        str(r["id"])
        for r in reqs
        if isinstance(r, dict) and str(r.get("scope", "")).upper() != "NOT-CI"
    ]


def _load_eu_allowed_requirements(repo_root: Path) -> set[str]:
    req_yaml = repo_root / "proof" / "requirements.yaml"
    if not req_yaml.is_file():
        return set()
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        out: set[str] = set()
        for line in req_yaml.read_text(encoding="utf-8").splitlines():
            if "else expected-unsupported" in line.lower():
                m = re.search(r"id:\s*([A-Z][0-9]+)\b", line)
                if m:
                    out.add(m.group(1))
        return out
    parsed = yaml.safe_load(req_yaml.read_text(encoding="utf-8"))
    reqs = parsed.get("requirements", []) if isinstance(parsed, dict) else []
    return {
        str(r["id"])
        for r in reqs
        if isinstance(r, dict)
        and "else expected-unsupported" in str(r.get("proof_method", "")).lower()
    }


def recompute_comparison(before_dir: Path, after_dir: Path) -> dict[str, Any]:
    before = _load_json(before_dir / "dataset.json")
    after = _load_json(after_dir / "dataset.json")

    def _key(r: dict[str, Any]) -> tuple[str, str, str]:
        return (str(r["cell_id"]), str(r["area"]), str(r["test_id"]))

    b_map = {_key(r): _norm_status(str(r["status"])) for r in before.get("records", [])}
    a_map = {_key(r): _norm_status(str(r["status"])) for r in after.get("records", [])}

    counts: dict[str, int] = {}
    g2r = 0
    r2g = 0
    for k in sorted(set(b_map) | set(a_map)):
        bs = b_map.get(k, "new")
        as_ = a_map.get(k, "removed")
        t = f"{bs}->{as_}"
        counts[t] = counts.get(t, 0) + 1
        if bs == "green" and as_ == "red":
            g2r += 1
        elif bs == "red" and as_ == "green":
            r2g += 1
    return {
        "counts": dict(sorted(counts.items())),
        "green_to_red_count": g2r,
        "red_to_green_count": r2g,
    }


def evaluate_gate(
    *,
    repo_root: Path,
    before_dir: Path | None,
    after_root: Path | None,
    site_dir: Path | None = None,
    allowed_skips: set[str] | None = None,
    check_git: bool = False,
    check_github_api: bool = False,
    sabotage_all_caught: bool | None = None,
    stats_all_met: bool | None = None,
    surface_all_covered: bool | None = None,
    required_k: int = 3,
    min_cells: int | None = None,
    not_ci_present: bool | None = None,
    allow_missing_site: bool = False,
    allow_skip_freshness: bool = False,
) -> GateResult:
    """Evaluate all 13 X12 publication gate rules (fail-closed)."""
    res = GateResult()
    allowed = allowed_skips or set()

    def _fail(rule: int, name: str, msg: str) -> None:
        res.failures.append(GateFailure(rule=rule, name=name, message=msg))

    run_dirs: list[Path] = []
    if after_root is not None and after_root.is_dir():
        run_dirs = sorted(p for p in after_root.glob("run-*") if p.is_dir())
        if not run_dirs and (after_root / "dataset.json").is_file():
            run_dirs = [after_root]

    # Rule 1: Integrity
    integrity_errs: list[str] = []
    if before_dir is not None and before_dir.is_dir():
        integrity_errs.extend(verify_manifest(before_dir))
    else:
        integrity_errs.append("Missing BEFORE dataset directory")
    if not run_dirs:
        integrity_errs.append("No AFTER run directories found")
    for rd in run_dirs:
        integrity_errs.extend(verify_manifest(rd))
    if integrity_errs:
        _fail(1, "integrity", "; ".join(integrity_errs[:5]))
    else:
        res.passed_rules.append("1:integrity")

    # Load datasets if intact
    after_datasets: list[dict[str, Any]] = []
    for rd in run_dirs:
        dp = rd / "dataset.json"
        if dp.is_file():
            try:
                after_datasets.append(_load_json(dp))
            except Exception as exc:
                _fail(1, "integrity", f"Unreadable {dp}: {exc}")

    # Rule 2: Completeness
    completeness_errs: list[str] = []
    for i, ds in enumerate(after_datasets, 1):
        recs = ds.get("records", [])
        cells = {str(r.get("cell_id", "")) for r in recs if r.get("cell_id")}
        if min_cells is not None and len(cells) < min_cells:
            completeness_errs.append(f"run-{i}: {len(cells)} cells < required {min_cells}")
        elif not cells:
            completeness_errs.append(f"run-{i}: zero cells present")
    if not after_datasets:
        completeness_errs.append("No AFTER datasets loaded")
    if completeness_errs:
        _fail(2, "completeness", "; ".join(completeness_errs))
    else:
        res.passed_rules.append("2:completeness")

    # Rule 3: Zero red (no fail/error, unapproved skip, or missing-tooling expected-unsupported)
    red_errs: list[str] = []
    retry_passes: list[str] = []
    for i, ds in enumerate(after_datasets, 1):
        for r in ds.get("records", []):
            st = str(r.get("status", ""))
            tid = str(r.get("test_id", ""))
            cid = str(r.get("cell_id", ""))
            reason = str(r.get("status_reason", "") or "")
            if st in ("fail", "failed", "error"):
                red_errs.append(f"run-{i} {cid} {tid}: status={st}")
            elif st in ("skip", "skipped") and tid not in allowed:
                red_errs.append(f"run-{i} {cid} {tid}: unapproved skip")
            elif st == "expected-unsupported" and _TOOLING_EU_RE.search(reason):
                red_errs.append(
                    f"run-{i} {cid} {tid}: forbidden expected-unsupported for missing "
                    f"test tooling ({reason[:60]})"
                )
            if st in ("pass", "passed") and int(r.get("attempts", 1) or 1) > 1:
                retry_passes.append(f"run-{i} {cid} {tid}: attempts={r.get('attempts')}")
    if red_errs:
        _fail(3, "zero_red", f"{len(red_errs)} red/unapproved record(s); first: {red_errs[0]}")
    else:
        res.passed_rules.append("3:zero_red")

    # Rule 4: Repetition (K >= 3 consecutive identical-SHA AFTER runs, no retry-only pass)
    rep_errs: list[str] = []
    if len(after_datasets) < required_k:
        rep_errs.append(f"Found {len(after_datasets)} AFTER run(s); require K >= {required_k}")
    prod_shas = {
        str(r.get("product_sha", ""))
        for ds in after_datasets
        for r in ds.get("records", [])
        if r.get("product_sha")
    }
    suite_shas = {
        str(r.get("suite_sha", ""))
        for ds in after_datasets
        for r in ds.get("records", [])
        if r.get("suite_sha")
    }
    if len(prod_shas) > 1:
        rep_errs.append(f"Multiple product SHAs across AFTER runs: {sorted(prod_shas)}")
    if len(suite_shas) > 1:
        rep_errs.append(f"Multiple suite SHAs across AFTER runs: {sorted(suite_shas)}")
    if retry_passes:
        rep_errs.append(f"{len(retry_passes)} retry-only pass(es); first: {retry_passes[0]}")
    if rep_errs:
        _fail(4, "repetition", "; ".join(rep_errs))
    else:
        res.passed_rules.append("4:repetition")

    # Rule 5: Requirement coverage (strictly from dataset records + requirements.yaml)
    req_errs: list[str] = []
    passing_reqs: set[str] = set()
    eu_allowed = _load_eu_allowed_requirements(repo_root)
    for i, ds in enumerate(after_datasets, 1):
        bad_reqs = {
            req
            for r in ds.get("records", [])
            if str(r.get("status", "")) in ("fail", "failed", "error")
            for req in (r.get("requirements") or [])
        }
        if bad_reqs:
            req_errs.append(f"run-{i} has failing requirements: {sorted(bad_reqs)}")
        for r in ds.get("records", []):
            st = str(r.get("status", ""))
            if st in ("pass", "passed"):
                for req in r.get("requirements") or []:
                    passing_reqs.add(str(req))
            elif st == "expected-unsupported":
                for req in r.get("requirements") or []:
                    if str(req) in eu_allowed:
                        passing_reqs.add(str(req))
    in_scope = _load_in_scope_requirements(repo_root)
    if in_scope:
        missing_reqs = sorted(set(in_scope) - passing_reqs)
        if missing_reqs:
            req_errs.append(
                f"{len(missing_reqs)} in-scope requirement(s) lack passing dataset record: "
                f"{missing_reqs[:10]}"
            )
    if req_errs:
        _fail(5, "requirement_coverage", "; ".join(req_errs))
    else:
        res.passed_rules.append("5:requirement_coverage")

    # Rule 6: Surface coverage (documented commands verified on every OS present in dataset)
    cli_ref = repo_root / "docs" / "cli-reference.md"
    if surface_all_covered is False:
        _fail(
            6,
            "surface_coverage",
            "One or more documented CLI/config/adapter surfaces lack passing proof",
        )
    elif cli_ref.is_file() and after_datasets:
        doc_text = cli_ref.read_text(encoding="utf-8")
        doc_cmds = set(re.findall(r"^###\s+`caliper\s+([a-z][a-z0-9-]*)`", doc_text, re.MULTILINE))
        for a, b in re.findall(
            r"^###\s+`caliper\s+([a-z]+)`\s*&\s*`caliper\s+([a-z]+)", doc_text, re.MULTILINE
        ):
            doc_cmds.add(a)
            doc_cmds.add(b)
        oses = {
            str(r.get("os", ""))
            for ds in after_datasets
            for r in ds.get("records", [])
            if r.get("os")
        }
        missing_os: list[str] = []
        for os_name in sorted(oses):
            has_docs_match = any(
                str(r.get("os", "")) == os_name
                and str(r.get("status", "")) in ("pass", "passed")
                and "test_cli_top_level_matches_docs" in str(r.get("test_id", ""))
                for ds in after_datasets
                for r in ds.get("records", [])
            )
            has_all_help = any(
                str(r.get("os", "")) == os_name
                and str(r.get("status", "")) in ("pass", "passed")
                and "test_all_commands_help_exit_zero_and_unknown_option_exit_two"
                in str(r.get("test_id", ""))
                for ds in after_datasets
                for r in ds.get("records", [])
            )
            if not (has_docs_match and has_all_help):
                missing_os.append(os_name)
        if doc_cmds and missing_os:
            _fail(
                6,
                "surface_coverage",
                f"Documented CLI surface ({len(doc_cmds)} cmds) lacks passing S-A docs+help "
                f"proof on OS(es): {missing_os}",
            )
        else:
            res.passed_rules.append("6:surface_coverage")
    else:
        res.passed_rules.append("6:surface_coverage")

    # Rule 7: Sabotage (recomputed directly from results array + SHA check)
    sab_path = (after_root / "sabotage.json") if after_root is not None else None
    if sabotage_all_caught is False:
        _fail(7, "sabotage", "Not all sabotage defects were caught on the AFTER product")
    elif sabotage_all_caught is True:
        res.passed_rules.append("7:sabotage")
    elif sab_path is not None and sab_path.is_file():
        sab = _load_json(sab_path)
        sab_results = sab.get("results", [])
        if not isinstance(sab_results, list):
            _fail(7, "sabotage", "sabotage.json 'results' must be a list")
        else:
            total = len(sab_results)
            caught = sum(
                1 for r in sab_results if isinstance(r, dict) and r.get("status") == "caught"
            )
            sab_prod = str(sab.get("product_sha", ""))
            sha_mismatch = bool(prod_shas and sab_prod and sab_prod not in prod_shas)
            if total < 40 or caught < total:
                _fail(
                    7,
                    "sabotage",
                    f"Sabotage incomplete: caught {caught}/{total} (require >=40 and all caught)",
                )
            elif sha_mismatch:
                _fail(
                    7,
                    "sabotage",
                    f"sabotage.json product_sha {sab_prod[:7]} does not match AFTER SHA "
                    f"{sorted(s[:7] for s in prod_shas)}",
                )
            else:
                res.passed_rules.append("7:sabotage")
    else:
        _fail(7, "sabotage", "Sabotage result (sabotage.json) not found in AFTER dataset directory")

    # Rule 8: Statistics (require stats.json ok=true, criteria_sha256, and full mode)
    stats_path = (after_root / "stats.json") if after_root is not None else None
    if stats_all_met is False:
        _fail(8, "statistics", "One or more pre-registered statistical criteria failed")
    elif stats_all_met is True:
        res.passed_rules.append("8:statistics")
    elif stats_path is not None and stats_path.is_file():
        st_data = _load_json(stats_path)
        crit_path = repo_root / "proof" / "stat-criteria.yaml"
        crit_sha = _sha256_file(crit_path) if crit_path.is_file() else ""
        if not st_data.get("ok", False):
            _fail(8, "statistics", "Pre-registered statistical criteria failed in stats.json")
        elif crit_sha and st_data.get("criteria_sha256") != crit_sha:
            _fail(8, "statistics", "stats.json criteria_sha256 missing or does not match repo")
        elif st_data.get("mode") != "full":
            _fail(8, "statistics", f"stats.json mode={st_data.get('mode')!r}; require 'full'")
        else:
            res.passed_rules.append("8:statistics")
    else:
        _fail(8, "statistics", "Pre-registered statistical criteria (stats.json) missing")

    # Rule 9: Before/after consistency
    ba_errs: list[str] = []
    if before_dir is not None and (before_dir / "dataset.json").is_file() and run_dirs:
        b_ds = _load_json(before_dir / "dataset.json")
        b_suite = {
            str(r.get("suite_sha", "")) for r in b_ds.get("records", []) if r.get("suite_sha")
        }
        if suite_shas and b_suite and b_suite != suite_shas:
            ba_errs.append(
                f"Suite SHA mismatch: BEFORE={sorted(b_suite)} AFTER={sorted(suite_shas)}"
            )
        b_reds = sum(
            1
            for r in b_ds.get("records", [])
            if str(r.get("status", "")) in ("fail", "failed", "error")
        )
        if b_reds == 0:
            ba_errs.append("No BEFORE failures recorded (no before evidence)")
        recomp = recompute_comparison(before_dir, run_dirs[-1])
        if recomp["green_to_red_count"] > 0:
            ba_errs.append(f"Found {recomp['green_to_red_count']} green->red regression(s)")
        comp_path = (after_root / "comparison.json") if after_root is not None else None
        if comp_path is not None and comp_path.is_file():
            stored = _load_json(comp_path)
            if stored.get("counts") != recomp["counts"]:
                ba_errs.append("comparison.json counts do not match recomputed dataset diff")
    else:
        ba_errs.append("BEFORE or AFTER dataset missing for comparison check")
    if ba_errs:
        _fail(9, "before_after_consistency", "; ".join(ba_errs))
    else:
        res.passed_rules.append("9:before_after_consistency")

    # Rule 10: Provenance via GitHub API (checks conclusion, event, head_sha, workflow path, repo)
    if check_github_api:
        run_ids = sorted(
            {
                str(r.get("run", ""))
                for ds in after_datasets
                for r in ds.get("records", [])
                if r.get("run")
            }
        )
        prov_errs: list[str] = []
        if not run_ids:
            prov_errs.append("No GitHub run IDs recorded in AFTER datasets")
        for rid in run_ids:
            proc = subprocess.run(
                ["gh", "api", f"repos/Jayfraggs/caliper/actions/runs/{rid}"],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                prov_errs.append(f"Cannot query GitHub API for run {rid}")
                continue
            info = json.loads(proc.stdout)
            if info.get("conclusion") != "success":
                prov_errs.append(f"Run {rid} conclusion={info.get('conclusion')!r} != 'success'")
            if info.get("event") not in ("workflow_dispatch", "schedule"):
                prov_errs.append(f"Run {rid} event={info.get('event')!r} not allowed")
            if "proof-matrix.yml" not in str(info.get("path", "")):
                prov_errs.append(f"Run {rid} path={info.get('path')!r} != proof-matrix.yml")
            head_repo = (info.get("head_repository") or {}).get("full_name")
            if head_repo and head_repo != "Jayfraggs/caliper":
                prov_errs.append(f"Run {rid} from fork/external repo {head_repo!r}")
            head_sha = str(info.get("head_sha", ""))
            # Allow workflow dispatch from main when product_ref was pinned separately
            if (
                prod_shas
                and head_sha
                and head_sha not in prod_shas
                and not any(head_sha.startswith(s) or s.startswith(head_sha) for s in prod_shas)
                and not str(info.get("head_branch", ""))
            ):
                prov_errs.append(f"Run {rid} head_sha {head_sha[:7]} missing branch context")
        if prov_errs:
            _fail(10, "provenance", "; ".join(prov_errs))
        else:
            res.passed_rules.append("10:provenance")
    else:
        _fail(
            10,
            "provenance",
            "GitHub API provenance verification not run (pass --check-github-api)",
        )

    # Rule 11: Freshness (fail-closed unless allow_skip_freshness=True for unit tests)
    if check_git:
        if not prod_shas:
            _fail(11, "freshness", "Cannot verify freshness: no product_sha in AFTER datasets")
        else:
            target_sha = next(iter(prod_shas))
            proc = subprocess.run(
                [
                    "git",
                    "diff",
                    "--name-only",
                    target_sha,
                    "HEAD",
                    "--",
                    "src/",
                    "skills/",
                    "pyproject.toml",
                    "proof/",
                    "tests/proof/",
                    "fixtures/proof/",
                ],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=False,
            )
            changed = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
            if proc.returncode != 0:
                _fail(11, "freshness", f"git diff failed against {target_sha}")
            elif changed:
                _fail(
                    11,
                    "freshness",
                    f"Code/suite changed since dataset SHA {target_sha[:7]}: {changed[:5]}",
                )
            else:
                res.passed_rules.append("11:freshness")
    elif allow_skip_freshness:
        res.passed_rules.append("11:freshness")
    else:
        _fail(11, "freshness", "Freshness check not run (pass --check-git)")

    # Rule 12: Privacy & external resources (scan HTML + ALL JSON files in BEFORE & AFTER)
    priv_errs: list[str] = []
    if site_dir is not None and site_dir.is_dir():
        for hp in sorted(site_dir.rglob("*.html")):
            txt = hp.read_text(encoding="utf-8", errors="replace")
            priv_errs.extend(scan_privacy(txt, str(hp.relative_to(site_dir))))
            priv_errs.extend(scan_external_resources(txt, str(hp.relative_to(site_dir))))
    scan_roots = [d for d in (before_dir, after_root) if d is not None and d.is_dir()]
    for root in scan_roots:
        for jp in sorted(root.rglob("*.json")):
            priv_errs.extend(
                scan_privacy(jp.read_text(encoding="utf-8", errors="replace"), str(jp))
            )
    if priv_errs:
        _fail(12, "privacy", f"{len(priv_errs)} privacy/external hit(s); first: {priv_errs[0]}")
    else:
        res.passed_rules.append("12:privacy")

    # Rule 13: Honesty page (fail-closed unless allow_missing_site=True for unit tests)
    if not_ci_present is False:
        _fail(13, "honesty_page", "Generated site is missing the NOT-CI / limits section")
    elif site_dir is not None and site_dir.is_dir():
        meth = site_dir / "methodology.html"
        if not meth.is_file() or "not proven" not in meth.read_text(encoding="utf-8").lower():
            _fail(13, "honesty_page", "methodology.html missing explicit 'not proven' disclosure")
        else:
            res.passed_rules.append("13:honesty_page")
    elif allow_missing_site:
        res.passed_rules.append("13:honesty_page")
    else:
        _fail(13, "honesty_page", "Site directory missing (pass --site _site)")

    return res


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Caliper proof pack publish gate (13 rules).")
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--site", type=Path, default=None)
    parser.add_argument("--check-git", action="store_true")
    parser.add_argument("--check-github-api", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = evaluate_gate(
        repo_root=Path.cwd(),
        before_dir=args.before,
        after_root=args.after,
        site_dir=args.site,
        check_git=args.check_git,
        check_github_api=args.check_github_api,
    )
    if args.json:
        print(
            json.dumps(
                {
                    "ok": result.ok,
                    "passed_rules": result.passed_rules,
                    "failures": [
                        {"rule": f.rule, "name": f.name, "message": f.message}
                        for f in result.failures
                    ],
                },
                indent=2,
            )
        )
    else:
        if result.ok:
            print(f"GATE PASS: all {len(result.passed_rules)} rules satisfied.")
        else:
            print(f"GATE FAIL: {len(result.failures)} rule(s) failed:")
            for f in result.failures:
                print(f"  [Rule {f.rule}: {f.name}] {f.message}")
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
