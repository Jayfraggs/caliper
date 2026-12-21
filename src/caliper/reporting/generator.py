"""Deterministic Markdown and JSON report generator with verifiable evidence links (L8)."""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from pathlib import Path
from typing import Any

from caliper.benchmarking import BenchmarkRun, BenchmarkStore
from caliper.environment import EnvironmentRecord, compare_environments
from caliper.profiling.models import ProfileRecord
from caliper.regression import (
    evaluate_regression,
    load_budgets_if_present,
    resolve_budget,
)
from caliper.storage import JsonStorage, StorageError
from caliper.utils import utc_now_iso

REPORT_SCHEMA_VERSION = "1.0"


class ReportKind(StrEnum):
    RUN = "run"
    COMPARISON = "comparison"
    EXPERIMENT = "experiment"
    PROFILE = "profile"
    SUMMARY = "summary"


def _rel_if_exists(storage: JsonStorage, rel: str) -> str | None:
    if (storage.root / rel).exists():
        return rel
    return None


def _build_run_payload(storage: JsonStorage, run_id: str | None) -> dict[str, Any]:
    store = BenchmarkStore(storage)
    if run_id is None:
        runs = store.list_runs()
        if not runs:
            raise StorageError("No benchmark runs found.")
        run = runs[-1]
    else:
        run = store.get_run(run_id)

    links: list[str] = []
    for rel in [
        f"benchmarks/summaries/{run.id}.json",
        f"environments/{run.environment_id}.json",
        *run.metric_refs.values(),
    ]:
        if _rel_if_exists(storage, rel):
            links.append(rel)

    metrics = []
    for name in sorted(run.summaries):
        s = run.summaries[name]
        metrics.append(
            {
                "name": name,
                "unit": s.unit,
                "direction": s.direction.value,
                "count": s.count,
                "median": s.median,
                "mean": s.mean,
                "stddev": s.stddev,
                "p95": s.p95.value,
                "median_ci": s.median_ci.model_dump(mode="json") if s.median_ci else None,
                "raw_ref": run.metric_refs.get(name),
            }
        )

    return {
        "kind": ReportKind.RUN.value,
        "target_id": run.id,
        "title": f"Benchmark Run Report: {run.definition_name} ({run.id})",
        "statistical_method": "R-7 quantiles and percentile bootstrap median CI",
        "environment_id": run.environment_id,
        "status": run.status.value,
        "correctness_status": run.correctness_status,
        "reliability_flags": [f.model_dump(mode="json") for f in run.reliability_flags],
        "metrics": metrics,
        "evidence_links": sorted(set(links)),
    }


def _build_comparison_payload(
    storage: JsonStorage,
    project_root: Path,
    baseline_id: str | None,
    candidate_id: str | None,
) -> dict[str, Any]:
    if candidate_id is not None and candidate_id.startswith("cmp-"):
        from caliper.regression import RegressionResult

        reg_path = storage.root / "regressions" / f"{candidate_id}.json"
        if not reg_path.is_file():
            raise StorageError(f"Regression comparison '{candidate_id}' not found.")
        rec = RegressionResult.model_validate(storage.read_json(reg_path))
        d = rec.model_dump(mode="json")
        d.pop("evaluated_at", None)
        reg_links = [
            f"regressions/{rec.comparison_id}.json",
            f"benchmarks/summaries/{rec.baseline_id}.json",
            f"benchmarks/summaries/{rec.candidate_id}.json",
        ]
        return {
            "kind": ReportKind.COMPARISON.value,
            "target_id": rec.comparison_id,
            "title": f"Comparison Report: {rec.benchmark} ({rec.comparison_id})",
            "statistical_method": "Seeded two-sample bootstrap median CI (R-7 quantiles)",
            "environment_comparability": rec.environment_comparability,
            "baseline_flags": [],
            "candidate_flags": [],
            "results": [d],
            "evidence_links": sorted(p for p in set(reg_links) if _rel_if_exists(storage, p)),
        }

    store = BenchmarkStore(storage)
    runs = store.list_runs()
    if candidate_id is None:
        if not runs:
            raise StorageError("No benchmark runs found for comparison report.")
        cand_run = runs[-1]
    else:
        cand_run = store.get_run(candidate_id)

    if baseline_id is None:
        base_rec = store.get_current_baseline(cand_run.definition_name)
        if base_rec is None:
            raise StorageError(f"No current baseline found for '{cand_run.definition_name}'.")
        base_run = store.get_run(base_rec.benchmark_id)
        base_ref_link = f"baselines/{cand_run.definition_name}/{base_rec.id}.json"
    else:
        base_run = store.get_run(baseline_id)
        base_ref_link = None

    env_cmp = None
    ep_a = store.env_path(base_run.environment_id)
    ep_b = store.env_path(cand_run.environment_id)
    if ep_a.is_file() and ep_b.is_file():
        env_cmp = compare_environments(
            EnvironmentRecord.model_validate(storage.read_json(ep_a)),
            EnvironmentRecord.model_validate(storage.read_json(ep_b)),
        )

    budgets = load_budgets_if_present(project_root)
    results = []
    links: list[str] = [
        f"benchmarks/summaries/{base_run.id}.json",
        f"benchmarks/summaries/{cand_run.id}.json",
        f"environments/{base_run.environment_id}.json",
        f"environments/{cand_run.environment_id}.json",
    ]
    if base_ref_link:
        links.append(base_ref_link)

    for metric in sorted(set(base_run.summaries) | set(cand_run.summaries)):
        b_s = (
            list(store.get_raw(base_run.id, metric).samples)
            if metric in base_run.metric_refs
            else []
        )
        c_s = (
            list(store.get_raw(cand_run.id, metric).samples)
            if metric in cand_run.metric_refs
            else []
        )
        if metric in base_run.metric_refs:
            links.append(base_run.metric_refs[metric])
        if metric in cand_run.metric_refs:
            links.append(cand_run.metric_refs[metric])
        budget = resolve_budget(budgets, cand_run.definition_name, metric)
        res = evaluate_regression(
            base_run,
            cand_run,
            metric,
            b_s,
            c_s,
            budget=budget,
            env_comparison=env_cmp,
        )
        d = res.model_dump(mode="json")
        d.pop("evaluated_at", None)
        d.pop("comparison_id", None)
        results.append(d)

    return {
        "kind": ReportKind.COMPARISON.value,
        "target_id": f"{base_run.id}..{cand_run.id}",
        "title": f"Comparison Report: {cand_run.definition_name} ({cand_run.id} vs {base_run.id})",
        "statistical_method": "Seeded two-sample bootstrap median CI (R-7 quantiles)",
        "environment_comparability": env_cmp.status if env_cmp else "unknown",
        "baseline_flags": [f.model_dump(mode="json") for f in base_run.reliability_flags],
        "candidate_flags": [f.model_dump(mode="json") for f in cand_run.reliability_flags],
        "results": results,
        "evidence_links": sorted(p for p in set(links) if _rel_if_exists(storage, p)),
    }


def _build_experiment_payload(storage: JsonStorage, exp_id: str | None) -> dict[str, Any]:
    exp_dir = storage.root / "experiments"
    if not exp_dir.is_dir():
        raise StorageError("No experiments found.")
    if exp_id is None:
        files = sorted(exp_dir.glob("exp-*.json"))
        if not files:
            raise StorageError("No experiments found.")
        rec = storage.read_json(files[-1])
    else:
        p = exp_dir / f"{exp_id}.json"
        if not p.is_file():
            raise StorageError(f"Experiment '{exp_id}' not found.")
        rec = storage.read_json(p)

    eid = str(rec["id"])
    links: list[str] = [f"experiments/{eid}.json"]
    if rec.get("baseline_id") and rec.get("benchmark_name"):
        links.append(f"baselines/{rec['benchmark_name']}/{rec['baseline_id']}.json")
    for key in ("baseline_benchmark_id", "candidate_benchmark_id"):
        if rec.get(key):
            links.append(f"benchmarks/summaries/{rec[key]}.json")
    corr = rec.get("correctness")
    if isinstance(corr, dict) and corr.get("output_ref"):
        rel = str(corr["output_ref"])
        if rel.startswith(".caliper/"):
            rel = rel[len(".caliper/") :]
        links.append(rel)

    return {
        "kind": ReportKind.EXPERIMENT.value,
        "target_id": eid,
        "title": f"Experiment Report: {rec.get('title', eid)} ({eid})",
        "statistical_method": "P6 bootstrap regression verdict + P7 hard gates",
        "experiment": rec,
        "evidence_links": sorted(p for p in set(links) if _rel_if_exists(storage, p)),
    }


def _build_profile_payload(storage: JsonStorage, prof_id: str | None) -> dict[str, Any]:
    from caliper.analysis import build_analysis_finding

    prof_dir = storage.root / "profiles"
    if not prof_dir.is_dir():
        raise StorageError("No profiles found.")
    if prof_id is None:
        files = sorted(prof_dir.glob("prof-*.json"))
        if not files:
            raise StorageError("No profiles found.")
        prof = ProfileRecord.model_validate(storage.read_json(files[-1]))
    else:
        p = prof_dir / f"{prof_id}.json"
        if not p.is_file():
            raise StorageError(f"Profile '{prof_id}' not found.")
        prof = ProfileRecord.model_validate(storage.read_json(p))

    links: list[str] = [f"profiles/{prof.id}.json"]
    if _rel_if_exists(storage, f"environments/{prof.environment_id}.json"):
        links.append(f"environments/{prof.environment_id}.json")
    for orig in prof.original_output:
        rel = orig[len(".caliper/") :] if orig.startswith(".caliper/") else orig
        if _rel_if_exists(storage, rel):
            links.append(rel)

    finding = build_analysis_finding(prof)
    return {
        "kind": ReportKind.PROFILE.value,
        "target_id": prof.id,
        "title": f"Profile Report: {prof.tool} ({prof.mode.value}) — {prof.id}",
        "statistical_method": "Instrumented profile (not directly comparable to benchmark timings)",
        "overhead_disclosure": prof.overhead_disclosure,
        "warnings": prof.warnings,
        "top_functions": [f.model_dump(mode="json") for f in prof.top_functions],
        "allocation_hotspots": [h.model_dump(mode="json") for h in prof.allocation_hotspots],
        "analysis": {
            "profile_id": prof.id,
            "observed": [{"profile_id": prof.id, "text": t} for t in finding.observed_facts],
            "inference": [{"profile_id": prof.id, "text": t} for t in finding.inferences],
            "hypothesis": [{"profile_id": prof.id, "text": t} for t in finding.hypotheses],
            "recommendation": [{"profile_id": prof.id, "text": t} for t in finding.recommendations],
        },
        "evidence_links": sorted(set(links)),
    }


def _build_summary_payload(storage: JsonStorage) -> dict[str, Any]:
    store = BenchmarkStore(storage)
    runs: list[BenchmarkRun] = store.list_runs()
    exp_dir = storage.root / "experiments"
    exps = sorted(p.stem for p in exp_dir.glob("exp-*.json")) if exp_dir.is_dir() else []
    prof_dir = storage.root / "profiles"
    profs = sorted(p.stem for p in prof_dir.glob("prof-*.json")) if prof_dir.is_dir() else []

    links: list[str] = [f"benchmarks/summaries/{r.id}.json" for r in runs]
    links.extend(f"experiments/{e}.json" for e in exps)
    links.extend(f"profiles/{p}.json" for p in profs)

    return {
        "kind": ReportKind.SUMMARY.value,
        "target_id": "project-summary",
        "title": "Caliper Project Performance Summary",
        "statistical_method": "Derived from canonical JSON/JSONL records",
        "counts": {
            "runs": len(runs),
            "experiments": len(exps),
            "profiles": len(profs),
        },
        "latest_runs": [
            {
                "id": r.id,
                "benchmark": r.definition_name,
                "status": r.status.value,
                "environment_id": r.environment_id,
                "flags": [f.code for f in r.reliability_flags],
            }
            for r in runs[-10:]
        ],
        "evidence_links": sorted(p for p in set(links) if _rel_if_exists(storage, p)),
    }


def _render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = [
        f"# {report['title']}",
        "",
        f"- **Report Kind:** `{report['kind']}`",
        f"- **Target ID:** `{report['target_id']}`",
        f"- **Statistical Method:** {report['statistical_method']}",
        f"- **Generated At:** `{report['generated_at']}`",
        "",
    ]

    kind = report["kind"]
    if kind == ReportKind.RUN.value:
        lines.append(
            f"- **Status:** `{report['status']}` | **Environment:** `{report['environment_id']}`"
        )
        lines.append("")
        lines.append("## Metrics")
        lines.append("")
        lines.append("| Metric | Samples | Median | Unit | Raw Evidence |")
        lines.append("|---|---|---|---|---|")
        for m in report["metrics"]:
            lines.append(
                f"| `{m['name']}` | {m['count']} | {m['median']} | {m['unit']} | `{m['raw_ref']}` |"
            )
        if report["reliability_flags"]:
            lines.append("")
            lines.append("## Reliability Flags")
            for f in report["reliability_flags"]:
                lines.append(f"- **[{f['severity']}] {f['code']}:** {f['message']}")
    elif kind == ReportKind.COMPARISON.value:
        lines.append(f"- **Environment Comparability:** `{report['environment_comparability']}`")
        lines.append("")
        lines.append("## Regression Results")
        lines.append("")
        lines.append(
            "| Metric | Baseline Median | Candidate Median | Worsening % | Verdict | Confidence |"
        )
        lines.append("|---|---|---|---|---|---|")
        for r in report["results"]:
            lines.append(
                f"| `{r['metric']}` | {r['baseline_median']} | {r['candidate_median']} | "
                f"{r['worsening_pct']} | `{r['verdict']}` | `{r['confidence']}` |"
            )
    elif kind == ReportKind.EXPERIMENT.value:
        exp = report["experiment"]
        lines.append(
            f"- **State:** `{exp['state']}` | **Tier:** `{exp['tier']}` | "
            f"**Decision:** `{exp.get('decision')}` | "
            f"**Verdict:** `{exp.get('performance_verdict')}`"
        )
        lines.append(f"- **Hypothesis:** {exp.get('hypothesis')}")
    elif kind == ReportKind.PROFILE.value:
        lines.append(f"- **Overhead Disclosure:** {report['overhead_disclosure']}")
        if report["warnings"]:
            lines.append("")
            lines.append("## Warnings")
            for w in report["warnings"]:
                lines.append(f"- {w}")
        lines.append("")
        lines.append("## Top Functions")
        for tf in report["top_functions"][:10]:
            lines.append(f"- `{tf['name']}`: self={tf.get('self_time_seconds')}s")
    elif kind == ReportKind.SUMMARY.value:
        c = report["counts"]
        lines.append(
            f"- **Counts:** runs={c['runs']}, "
            f"experiments={c['experiments']}, profiles={c['profiles']}"
        )

    lines.extend(["", "## Evidence Links", ""])
    for link in report["evidence_links"]:
        lines.append(f"- `{link}`")
    lines.append("")
    return "\n".join(lines)


def generate_report(
    storage: JsonStorage,
    project_root: Path,
    kind: ReportKind,
    *,
    target_id: str | None = None,
    baseline_id: str | None = None,
    formats: tuple[str, ...] = ("markdown", "json"),
    output_dir: Path | None = None,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Generate deterministic Markdown/JSON report(s) and atomically update reports/index.json."""
    if kind == ReportKind.RUN:
        body = _build_run_payload(storage, target_id)
    elif kind == ReportKind.COMPARISON:
        body = _build_comparison_payload(storage, project_root, baseline_id, target_id)
    elif kind == ReportKind.EXPERIMENT:
        body = _build_experiment_payload(storage, target_id)
    elif kind == ReportKind.PROFILE:
        body = _build_profile_payload(storage, target_id)
    else:
        body = _build_summary_payload(storage)

    # Deterministic content hash (independent of generated_at)
    canonical_bytes = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(canonical_bytes).hexdigest()[:12]
    ts = generated_at or utc_now_iso()

    report_payload: dict[str, Any] = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "report_id": f"rep-{digest}",
        "generated_at": ts,
        **body,
    }

    rep_dir = output_dir or (storage.root / "reports")
    rep_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{kind.value}-{digest}"
    written_files: dict[str, str] = {}

    if "json" in formats:
        jpath = rep_dir / f"{stem}.json"
        storage.write_json_atomic(jpath, report_payload)
        written_files["json"] = (
            str(jpath.relative_to(storage.root))
            if jpath.is_relative_to(storage.root)
            else str(jpath)
        )

    if "markdown" in formats:
        mpath = rep_dir / f"{stem}.md"
        tmp = mpath.with_name(f".{mpath.name}.tmp")
        tmp.write_text(_render_markdown(report_payload), encoding="utf-8", newline="\n")
        tmp.replace(mpath)
        written_files["markdown"] = (
            str(mpath.relative_to(storage.root))
            if mpath.is_relative_to(storage.root)
            else str(mpath)
        )

    if "github-md" in formats:
        gh_path = rep_dir / f"{stem}.github.md"
        tmp = gh_path.with_name(f".{gh_path.name}.tmp")
        gh_text = render_github_summary(report_payload.get("results", []))
        tmp.write_text(gh_text, encoding="utf-8", newline="\n")
        tmp.replace(gh_path)
        written_files["github-md"] = (
            str(gh_path.relative_to(storage.root))
            if gh_path.is_relative_to(storage.root)
            else str(gh_path)
        )

    # Atomically update reports/index.json
    index_path = rep_dir / "index.json"
    if index_path.is_file():
        index_data = storage.read_json(index_path)
    else:
        index_data = {"schema_version": "1.0", "reports": []}
    entries = [
        e
        for e in index_data.get("reports", [])
        if e.get("report_id") != report_payload["report_id"]
    ]
    entries.append(
        {
            "report_id": report_payload["report_id"],
            "kind": kind.value,
            "target_id": report_payload["target_id"],
            "generated_at": ts,
            "files": written_files,
            "evidence_links": report_payload["evidence_links"],
        }
    )
    index_data["reports"] = entries
    storage.write_json_atomic(index_path, index_data)

    return {
        "report": report_payload,
        "files": written_files,
        "index_path": str(index_path),
    }


_VERDICT_ORDER = ("BLOCKED", "FAIL", "WARNING", "INCONCLUSIVE", "PASS")


def render_github_summary(
    results: list[dict[str, Any]],
    *,
    artifact_url: str | None = None,
    max_chars: int = 60000,
) -> str:
    """Render a deterministic GitHub PR / step summary Markdown block with size cap."""
    verdicts = {str(r.get("verdict", "INCONCLUSIVE")).upper() for r in results}
    overall = next((v for v in _VERDICT_ORDER if v in verdicts), "PASS" if not results else "PASS")
    if not results:
        overall = "INCONCLUSIVE"

    lines = [
        "<!-- caliper-summary -->",
        f"## Caliper Performance Summary: **{overall}**",
        "",
    ]
    if not results:
        lines.append("No regression comparisons were evaluated.")
    else:
        lines.extend(
            [
                "| Benchmark | Metric | Baseline | Candidate | Change "
                "| Interval | Samples | Verdict |",
                "| --- | --- | ---: | ---: | ---: | --- | --- | --- |",
            ]
        )
        for r in sorted(
            results, key=lambda x: (str(x.get("benchmark", "")), str(x.get("metric", "")))
        ):
            w = r.get("worsening_pct")
            change = f"{w:+.2f}%" if isinstance(w, (int, float)) else "n/a"
            iv = r.get("interval")
            if isinstance(iv, dict) and iv.get("lower_pct") is not None:
                interval_s = f"[{iv['lower_pct']:+.2f}%, {iv['upper_pct']:+.2f}%]"
            else:
                interval_s = "n/a"
            bm = r.get("baseline_median")
            cm = r.get("candidate_median")
            bm_s = f"{bm:.4g}" if isinstance(bm, (int, float)) else "n/a"
            cm_s = f"{cm:.4g}" if isinstance(cm, (int, float)) else "n/a"
            samples = f"{r.get('baseline_samples', '?')}/{r.get('candidate_samples', '?')}"
            lines.append(
                f"| `{r.get('benchmark', '')}` | `{r.get('metric', '')}` | "
                f"{bm_s} | {cm_s} | {change} | {interval_s} | {samples} | "
                f"**{r.get('verdict', 'UNKNOWN')}** |"
            )

        lines.extend(["", "<details>", "<summary>Details & reasons</summary>", ""])
        for r in sorted(
            results, key=lambda x: (str(x.get("benchmark", "")), str(x.get("metric", "")))
        ):
            cid = r.get("comparison_id")
            cid_s = f" (`{cid}`)" if cid else ""
            env_s = r.get("environment_comparability", "unknown")
            lines.append(
                f"- **{r.get('benchmark', '')} / {r.get('metric', '')}**{cid_s} — "
                f"verdict=`{r.get('verdict', '')}`, confidence=`{r.get('confidence', '')}`, "
                f"env=`{env_s}`"
            )
            for reason in r.get("reasons", []):
                lines.append(f"  - {reason}")
        lines.extend(["", "</details>"])

    if artifact_url:
        lines.extend(["", f"Artifacts: {artifact_url}"])

    lines.extend(
        [
            "",
            "> **Note:** Shared CI runners are noisy; use `--policy warning` on shared runners "
            "or run on dedicated/self-hosted hardware for strict gates.",
            "",
        ]
    )

    body = "\n".join(lines)
    if len(body) > max_chars:
        notice = "\n\n... *(truncated to fit GitHub comment size limit; see uploaded artifacts)*\n"
        keep = max(0, max_chars - len(notice))
        return body[:keep] + notice
    return body
