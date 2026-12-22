"""Canonical history queries, retention pruning, and optional SQLite index (L8)."""

from caliper.history.chain import (
    GENESIS_HASH,
    append_chained_event,
    canonical_event_hash,
    canonical_json_bytes,
    seal_checkpoint,
    verify_history_chain,
)
from caliper.history.queries import (
    HISTORICAL_EVIDENCE_LABEL,
    query_baselines,
    query_env_diff,
    query_events,
    query_experiments,
    query_profiles,
    query_regressions,
    query_runs,
    query_trends,
)
from caliper.history.retention import (
    ALLOWED_PRUNE_CATEGORIES,
    PROTECTED_CATEGORIES,
    PruneCandidate,
    execute_prune,
    plan_prune,
)
from caliper.history.sqlite_index import (
    check_index_drift,
    index_db_path,
    query_runs_indexed,
    rebuild_index,
)

__all__ = [
    "ALLOWED_PRUNE_CATEGORIES",
    "GENESIS_HASH",
    "HISTORICAL_EVIDENCE_LABEL",
    "PROTECTED_CATEGORIES",
    "PruneCandidate",
    "append_chained_event",
    "canonical_event_hash",
    "canonical_json_bytes",
    "check_index_drift",
    "execute_prune",
    "index_db_path",
    "plan_prune",
    "query_baselines",
    "query_env_diff",
    "query_events",
    "query_experiments",
    "query_profiles",
    "query_regressions",
    "query_runs",
    "query_runs_indexed",
    "query_trends",
    "rebuild_index",
    "seal_checkpoint",
    "verify_history_chain",
]
