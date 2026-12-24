"""Benchmark and immutable baseline store on JsonStorage (L6, D-12)."""

from __future__ import annotations

import hashlib
import math
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from caliper.benchmarking.models import (
    BaselineRecord,
    BenchmarkRun,
    BenchmarkStatus,
    RawMetricSamples,
)
from caliper.benchmarking.statistics import summarize_samples
from caliper.environment import EnvironmentRecord
from caliper.storage import JsonStorage, StorageError
from caliper.storage.locking import FileLock
from caliper.utils import generate_id, utc_now, utc_now_iso


class BaselineError(Exception):
    """Raised when baseline creation or validation fails."""


class BaselineExistsError(BaselineError):
    """Raised when a baseline already exists and replace=False."""


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _approx_eq(a: float | None, b: float | None, tol: float = 1e-9) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=tol, abs_tol=tol)


class BenchmarkStore:
    """Manages raw samples, run summaries, baselines, and store validation."""

    def __init__(self, storage: JsonStorage) -> None:
        self.storage = storage

    def raw_dir(self, benchmark_id: str) -> Path:
        return self.storage.root / "benchmarks" / "raw" / benchmark_id

    def raw_path(self, benchmark_id: str, metric: str) -> Path:
        return self.raw_dir(benchmark_id) / f"{metric}.json"

    def summary_path(self, benchmark_id: str) -> Path:
        return self.storage.root / "benchmarks" / "summaries" / f"{benchmark_id}.json"

    def env_path(self, env_id: str) -> Path:
        return self.storage.root / "environments" / f"{env_id}.json"

    def baseline_dir(self, benchmark_name: str) -> Path:
        return self.storage.root / "baselines" / benchmark_name

    def save_run(
        self,
        run: BenchmarkRun,
        raw_samples: dict[str, RawMetricSamples],
        *,
        env: EnvironmentRecord | None = None,
        retain_raw_data: bool = True,
    ) -> Path:
        self.storage.ensure_layout()
        if env is not None:
            ep = self.env_path(env.id)
            if not ep.exists():
                self.storage.write_json_atomic(ep, env.model_dump(mode="json"))

        if retain_raw_data:
            for metric, raw in raw_samples.items():
                rp = self.raw_path(run.id, metric)
                self.storage.create_exclusive_json(rp, raw.model_dump(mode="json"))

        sp = self.summary_path(run.id)
        self.storage.create_exclusive_json(sp, run.model_dump(mode="json"))

        from caliper.storage import append_chained_event

        append_chained_event(
            self.storage.root / "history" / "events.jsonl",
            {
                "schema_version": "1.0",
                "id": generate_id("evt"),
                "event": "benchmark_run",
                "created_at": utc_now_iso(),
                "project_id": run.project_id,
                "benchmark_id": run.id,
                "definition_name": run.definition_name,
                "status": run.status.value,
            },
            record_path=sp,
            record_rel_path=sp.relative_to(self.storage.root).as_posix(),
        )
        return sp

    def get_run(self, benchmark_id: str) -> BenchmarkRun:
        if benchmark_id.startswith("prof-"):
            raise StorageError(
                f"{benchmark_id!r} is a profile record, not a benchmark run; "
                "instrumented timings are not comparable to benchmark timings."
            )
        data = self.storage.read_json(self.summary_path(benchmark_id))
        return BenchmarkRun.model_validate(data)

    def get_raw(self, benchmark_id: str, metric: str) -> RawMetricSamples:
        data = self.storage.read_json(self.raw_path(benchmark_id, metric))
        return RawMetricSamples.model_validate(data)

    def list_runs(
        self,
        *,
        definition_name: str | None = None,
        status: BenchmarkStatus | None = None,
        since: datetime | None = None,
        include_calibration: bool = False,
    ) -> list[BenchmarkRun]:
        summaries_dir = self.storage.root / "benchmarks" / "summaries"
        if not summaries_dir.is_dir():
            return []
        runs: list[BenchmarkRun] = []
        for p in sorted(summaries_dir.glob("*.json")):
            run = BenchmarkRun.model_validate(self.storage.read_json(p))
            if not include_calibration and run.calibration_group_id is not None:
                continue
            if definition_name is not None and run.definition_name != definition_name:
                continue
            if status is not None and run.status != status:
                continue
            if since is not None and run.started_at < since:
                continue
            runs.append(run)
        runs.sort(key=lambda r: r.started_at)
        return runs

    def latest_run(
        self,
        definition_name: str,
        *,
        completed_only: bool = False,
        include_calibration: bool = False,
    ) -> BenchmarkRun | None:
        status = BenchmarkStatus.COMPLETED if completed_only else None
        runs = self.list_runs(
            definition_name=definition_name,
            status=status,
            include_calibration=include_calibration,
        )
        return runs[-1] if runs else None

    def save_baseline(
        self,
        run: BenchmarkRun,
        *,
        replace: bool = False,
        label: str | None = None,
    ) -> BaselineRecord:
        if run.status != BenchmarkStatus.COMPLETED:
            raise BaselineError(
                f"Only 'completed' runs can become baselines (got {run.status.value})."
            )

        raw_hashes: dict[str, str] = {}
        for metric in run.summaries:
            rp = self.raw_path(run.id, metric)
            if not rp.is_file():
                raise BaselineError(
                    f"Cannot create baseline for {run.id}: raw sample file missing ({rp})."
                )
            raw_hashes[metric] = _sha256_file(rp)

        bdir = self.baseline_dir(run.definition_name)
        bdir.mkdir(parents=True, exist_ok=True)
        ptr = bdir / "current.json"
        lock_path = bdir / "current.json.lock"
        with FileLock(lock_path, timeout_seconds=10.0):
            supersedes: str | None = None
            if ptr.is_file():
                cur_data = self.storage.read_json(ptr)
                cur_id = cur_data.get("baseline_id")
                if not replace:
                    raise BaselineExistsError(
                        f"Baseline already exists for {run.definition_name} ({cur_id}); "
                        "pass replace=True (--replace) to supersede it."
                    )
                supersedes = str(cur_id) if cur_id else None

            clean_label = label.strip() if (label is not None and label.strip()) else None
            baseline = BaselineRecord(
                id=generate_id("base"),
                project_id=run.project_id,
                benchmark_name=run.definition_name,
                benchmark_id=run.id,
                label=clean_label,
                created_at=utc_now(),
                supersedes=supersedes,
                sampling_plan=run.sampling_plan,
                environment_id=run.environment_id,
                raw_hashes=raw_hashes,
                definition_fingerprint=run.definition_fingerprint,
            )
            bpath = bdir / f"{baseline.id}.json"
            self.storage.create_exclusive_json(bpath, baseline.model_dump(mode="json"))
            self.storage.write_json_atomic(
                ptr,
                {
                    "schema_version": "1.0",
                    "benchmark_name": run.definition_name,
                    "baseline_id": baseline.id,
                    "updated_at": utc_now_iso(),
                },
            )
            return baseline

    def get_current_baseline(self, benchmark_name: str) -> BaselineRecord | None:
        ptr = self.baseline_dir(benchmark_name) / "current.json"
        if not ptr.is_file():
            return None
        cur_data = self.storage.read_json(ptr)
        bid = cur_data.get("baseline_id")
        if not isinstance(bid, str):
            return None
        bpath = self.baseline_dir(benchmark_name) / f"{bid}.json"
        return BaselineRecord.model_validate(self.storage.read_json(bpath))

    def list_baselines(self, benchmark_name: str) -> list[BaselineRecord]:
        bdir = self.baseline_dir(benchmark_name)
        if not bdir.is_dir():
            return []
        out: list[BaselineRecord] = []
        for p in sorted(bdir.glob("base-*.json")):
            out.append(BaselineRecord.model_validate(self.storage.read_json(p)))
        out.sort(key=lambda b: b.created_at)
        return out

    def resolve_run_or_baseline(
        self,
        ref: str,
        *,
        benchmark_name: str | None = None,
    ) -> BenchmarkRun:
        """Resolve a run ID, baseline ID (`base-...`), baseline label, or `latest`."""
        if ref == "latest":
            if benchmark_name is not None:
                found = self.latest_run(benchmark_name, completed_only=True)
                if found is None:
                    raise StorageError(f"No completed runs found for benchmark {benchmark_name!r}.")
                return found
            runs = self.list_runs(status=BenchmarkStatus.COMPLETED)
            if not runs:
                raise StorageError("No completed benchmark runs found for 'latest'.")
            return runs[-1]

        if ref.startswith("base-"):
            baselines_root = self.storage.root / "baselines"
            if baselines_root.is_dir():
                for path in baselines_root.glob(f"*/{ref}.json"):
                    record = BaselineRecord.model_validate(self.storage.read_json(path))
                    return self.get_run(record.benchmark_id)
            raise StorageError(f"Baseline '{ref}' not found.")

        if not ref.startswith("bench-"):
            baselines_root = self.storage.root / "baselines"
            if baselines_root.is_dir():
                search_dirs = (
                    [self.baseline_dir(benchmark_name)]
                    if benchmark_name is not None
                    else sorted(p for p in baselines_root.iterdir() if p.is_dir())
                )
                matches: list[BaselineRecord] = []
                for bdir in search_dirs:
                    if not bdir.is_dir():
                        continue
                    for path in sorted(bdir.glob("base-*.json")):
                        rec = BaselineRecord.model_validate(self.storage.read_json(path))
                        if rec.label == ref:
                            matches.append(rec)
                if matches:
                    matches.sort(key=lambda b: b.created_at)
                    return self.get_run(matches[-1].benchmark_id)

        return self.get_run(ref)

    def validate_runs_and_baselines(self) -> list[str]:
        """Recompute stats from raw samples, check baseline hashes, and find orphans."""
        issues: list[str] = []
        summaries_dir = self.storage.root / "benchmarks" / "summaries"
        raw_root = self.storage.root / "benchmarks" / "raw"

        seen_run_ids: set[str] = set()
        if summaries_dir.is_dir():
            for sp in sorted(summaries_dir.glob("*.json")):
                try:
                    run = BenchmarkRun.model_validate(self.storage.read_json(sp))
                except (StorageError, ValidationError) as exc:
                    issues.append(f"{sp}: invalid run summary ({exc})")
                    continue
                seen_run_ids.add(run.id)

                for metric, stored_sum in run.summaries.items():
                    rp = self.raw_path(run.id, metric)
                    if not rp.is_file():
                        issues.append(f"{sp}: missing raw samples file {rp} for metric {metric!r}")
                        continue
                    try:
                        raw = RawMetricSamples.model_validate(self.storage.read_json(rp))
                    except (StorageError, ValidationError) as exc:
                        issues.append(f"{rp}: invalid raw samples ({exc})")
                        continue
                    recomputed = summarize_samples(
                        stored_sum.name,
                        stored_sum.unit,
                        raw.samples,
                        direction=stored_sum.direction,
                        deterministic=stored_sum.deterministic,
                    )
                    ci_mismatch = (recomputed.median_ci is None) != (
                        stored_sum.median_ci is None
                    ) or (
                        recomputed.median_ci is not None
                        and stored_sum.median_ci is not None
                        and (
                            not _approx_eq(recomputed.median_ci.lower, stored_sum.median_ci.lower)
                            or not _approx_eq(
                                recomputed.median_ci.upper, stored_sum.median_ci.upper
                            )
                        )
                    )
                    if (
                        recomputed.count != stored_sum.count
                        or not _approx_eq(recomputed.mean, stored_sum.mean)
                        or not _approx_eq(recomputed.median, stored_sum.median)
                        or not _approx_eq(recomputed.stddev, stored_sum.stddev)
                        or not _approx_eq(recomputed.min, stored_sum.min)
                        or not _approx_eq(recomputed.max, stored_sum.max)
                        or not _approx_eq(recomputed.iqr, stored_sum.iqr)
                        or not _approx_eq(recomputed.cv, stored_sum.cv)
                        or not _approx_eq(recomputed.p90.value, stored_sum.p90.value)
                        or not _approx_eq(recomputed.p95.value, stored_sum.p95.value)
                        or not _approx_eq(recomputed.p99.value, stored_sum.p99.value)
                        or ci_mismatch
                        or recomputed.outlier_indices != stored_sum.outlier_indices
                        or recomputed.note != stored_sum.note
                    ):
                        issues.append(
                            f"{sp}: summary for metric {metric!r} "
                            f"does not match recomputed raw samples ({rp})"
                        )

        if raw_root.is_dir():
            for rdir in sorted(raw_root.iterdir()):
                if rdir.is_dir() and rdir.name not in seen_run_ids:
                    issues.append(f"{rdir}: orphaned raw sample directory (missing run summary)")

        baselines_root = self.storage.root / "baselines"
        if baselines_root.is_dir():
            for bp in sorted(baselines_root.rglob("base-*.json")):
                try:
                    base = BaselineRecord.model_validate(self.storage.read_json(bp))
                except (StorageError, ValidationError) as exc:
                    issues.append(f"{bp}: invalid baseline record ({exc})")
                    continue
                for metric, expected_hash in base.raw_hashes.items():
                    rp = self.raw_path(base.benchmark_id, metric)
                    if not rp.is_file():
                        issues.append(f"{bp}: referenced raw sample file missing ({rp})")
                        continue
                    actual_hash = _sha256_file(rp)
                    if actual_hash != expected_hash:
                        issues.append(f"{bp}: raw sample hash mismatch for {metric!r} ({rp})")

        return issues
