"""Persistence and history-awareness store for experiments (.caliper/experiments/)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from caliper.experiments.models import (
    ExperimentDecision,
    ExperimentRecord,
    ExperimentState,
)
from caliper.storage import JsonStorage, StorageError
from caliper.utils import utc_now_iso


@dataclass(frozen=True)
class HistoricalAttempt:
    """A prior failed, rejected, or inconclusive experiment surfaced as context."""

    experiment_id: str
    title: str
    benchmark_name: str
    state: str
    decision: str | None
    reason: str | None
    match_reasons: tuple[str, ...]


HISTORICAL_DISCLAIMER = "historical records are evidence, not universal truths"


class ExperimentStore:
    """Manages immutable-transition experiment records and history lookup."""

    def __init__(self, storage: JsonStorage) -> None:
        self.storage = storage

    def experiments_dir(self) -> Path:
        return self.storage.root / "experiments"

    def experiment_path(self, experiment_id: str) -> Path:
        return self.experiments_dir() / f"{experiment_id}.json"

    def correctness_output_path(self, experiment_id: str) -> Path:
        return self.experiments_dir() / "outputs" / f"{experiment_id}-correctness.log"

    def save(self, record: ExperimentRecord, *, event: str | None = None) -> Path:
        self.storage.ensure_layout()
        exp_dir = self.experiments_dir()
        exp_dir.mkdir(parents=True, exist_ok=True)
        path = self.experiment_path(record.id)
        self.storage.write_json_atomic(path, record.model_dump(mode="json"))

        if event is not None:
            from caliper.storage import append_chained_event

            append_chained_event(
                self.storage.root / "history" / "events.jsonl",
                {
                    "schema_version": "1.0",
                    "event": event,
                    "created_at": utc_now_iso(),
                    "experiment_id": record.id,
                    "project_id": record.project_id,
                    "benchmark_name": record.benchmark_name,
                    "state": record.state.value,
                    "decision": record.decision.value if record.decision else None,
                },
                record_path=path,
                record_rel_path=path.relative_to(self.storage.root).as_posix(),
            )
        return path

    def get(self, experiment_id: str) -> ExperimentRecord:
        path = self.experiment_path(experiment_id)
        if not path.is_file():
            raise StorageError(f"Experiment '{experiment_id}' not found.")
        return ExperimentRecord.model_validate(self.storage.read_json(path))

    def list_all(self) -> list[ExperimentRecord]:
        exp_dir = self.experiments_dir()
        if not exp_dir.is_dir():
            return []
        records: list[ExperimentRecord] = []
        for p in sorted(exp_dir.glob("exp-*.json")):
            records.append(ExperimentRecord.model_validate(self.storage.read_json(p)))
        records.sort(key=lambda r: r.created_at)
        return records

    def active_experiments(self) -> list[ExperimentRecord]:
        terminal = {
            ExperimentState.RECORDED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
        return [r for r in self.list_all() if r.state not in terminal]

    def find_prior_failures(
        self,
        *,
        benchmark_name: str,
        title: str = "",
        files: list[str] | None = None,
    ) -> list[HistoricalAttempt]:
        """Surface earlier failed, rejected, reverted, or inconclusive attempts."""
        failure_decisions = {
            ExperimentDecision.REVERT,
            ExperimentDecision.REVISE,
            ExperimentDecision.INCONCLUSIVE,
            ExperimentDecision.REJECTED,
            ExperimentDecision.BLOCKED,
        }
        failure_states = {
            ExperimentState.DENIED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
        title_tokens = {w.lower() for w in title.split() if len(w) >= 3}
        target_files = set(files or [])

        matches: list[HistoricalAttempt] = []
        for rec in self.list_all():
            is_failure = (
                rec.decision in failure_decisions
                or rec.state in failure_states
                or (rec.correctness is not None and not rec.correctness.passed)
            )
            if not is_failure:
                continue

            reasons: list[str] = []
            if rec.benchmark_name == benchmark_name:
                reasons.append(f"same benchmark ({benchmark_name})")
            overlap_files = target_files & set(rec.changed_files)
            if overlap_files:
                reasons.append(f"overlapping files ({', '.join(sorted(overlap_files))})")
            rec_tokens = {w.lower() for w in rec.title.split() if len(w) >= 3}
            overlap_words = title_tokens & rec_tokens
            if overlap_words:
                reasons.append(f"similar title ({', '.join(sorted(overlap_words))})")

            if reasons:
                matches.append(
                    HistoricalAttempt(
                        experiment_id=rec.id,
                        title=rec.title,
                        benchmark_name=rec.benchmark_name,
                        state=rec.state.value,
                        decision=rec.decision.value if rec.decision else None,
                        reason=rec.decision_reason,
                        match_reasons=tuple(reasons),
                    )
                )
        return matches
