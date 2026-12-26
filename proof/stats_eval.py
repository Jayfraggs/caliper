"""Statistical validation helpers for Proof Pack X6 (Wilson interval, scheduler, criteria)."""

from __future__ import annotations

import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CRITERIA_PATH = Path(__file__).resolve().parent / "stat-criteria.yaml"
Z_95 = 1.959963984540054


def wilson_interval(successes: int, total: int, z: float = Z_95) -> tuple[float, float]:
    """Return the two-sided Wilson score confidence interval (lower, upper) in [0, 1]."""
    if total <= 0:
        raise ValueError(f"total must be > 0, got {total}")
    if successes < 0 or successes > total:
        raise ValueError(f"successes must be in [0, {total}], got {successes}")
    p = successes / total
    z2 = z * z
    denom = 1.0 + z2 / total
    center = (p + z2 / (2.0 * total)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z2 / (4.0 * total)) / total)
    return (max(0.0, center - half), min(1.0, center + half))


def load_criteria(path: Path = DEFAULT_CRITERIA_PATH) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected mapping in {path}")
    return data


@dataclass(frozen=True)
class TrialRecord:
    trial_id: int
    group: str  # aa | slowdown | improvement | noisy_neighbour
    factor: float
    budget: str  # generous | tight | none
    verdict: str
    exit_code: int
    worsening_pct: float | None
    ci_lower_pct: float | None
    ci_upper_pct: float | None
    comparability: str | None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def schedule_trials(
    *,
    seed: int,
    aa_pairs: int,
    per_slowdown_level: int,
    per_improvement_level: int,
    noisy_neighbour_pairs: int,
    slowdown_factors: tuple[float, ...] = (1.05, 1.10, 1.25, 2.0, 4.0),
    improvement_factors: tuple[float, ...] = (0.90, 0.50),
) -> list[tuple[str, float]]:
    """Return a deterministically shuffled list of `(group, factor)` trial specs."""
    specs: list[tuple[str, float]] = []
    specs.extend(("aa", 1.0) for _ in range(aa_pairs))
    for f in slowdown_factors:
        specs.extend(("slowdown", f) for _ in range(per_slowdown_level))
    for f in improvement_factors:
        specs.extend(("improvement", f) for _ in range(per_improvement_level))
    specs.extend(("noisy_neighbour", 1.0) for _ in range(noisy_neighbour_pairs))
    rng = random.Random(seed)
    rng.shuffle(specs)
    return specs


def check_dose_response_monotonic(
    rates: list[float],
    tolerance: float = 0.05,
) -> tuple[bool, list[str]]:
    """Check that detection rates across ordered slowdown factors are non-decreasing."""
    violations: list[str] = []
    for i in range(1, len(rates)):
        if rates[i] + tolerance < rates[i - 1]:
            violations.append(
                f"drop at index {i}: {rates[i]:.3f} < {rates[i - 1]:.3f} - {tolerance:.3f}"
            )
    return (len(violations) == 0, violations)


def evaluate_criteria(
    trials: list[TrialRecord],
    criteria: dict[str, Any],
) -> dict[str, Any]:
    """Summarize trial outcomes and evaluate against pre-registered criteria."""
    z = float(criteria.get("z_value", Z_95))
    summary: dict[str, Any] = {"groups": {}, "failures": [], "report_only": {}}

    def _rate(recs: list[TrialRecord], pred: Any) -> dict[str, Any]:
        n = len(recs)
        k = sum(1 for r in recs if pred(r))
        lo, hi = wilson_interval(k, n, z=z) if n > 0 else (0.0, 1.0)
        return {"k": k, "n": n, "rate": (k / n if n else 0.0), "wilson_lo": lo, "wilson_hi": hi}

    aa_gen = [t for t in trials if t.group == "aa" and t.budget == "generous"]
    aa_nb = [t for t in trials if t.group == "aa" and t.budget == "none"]
    aa_tight = [t for t in trials if t.group == "aa" and t.budget == "tight"]

    r_aa_gen = _rate(aa_gen, lambda t: t.verdict == "FAIL")
    r_aa_nb_warn = _rate(aa_nb, lambda t: t.verdict == "WARNING")
    r_aa_nb_fail = _rate(aa_nb, lambda t: t.verdict == "FAIL")
    r_aa_tight = _rate(aa_tight, lambda t: t.verdict in ("WARNING", "FAIL"))

    summary["groups"]["aa_generous_fail"] = r_aa_gen
    summary["groups"]["aa_no_budget_warn"] = r_aa_nb_warn
    summary["groups"]["aa_no_budget_fail"] = r_aa_nb_fail
    summary["report_only"]["aa_tight_alarm"] = r_aa_tight

    cfg = criteria["criteria"]
    if "strict_preregistered_false_warning_point_max" in cfg["aa_no_budget"]:
        strict_max = float(cfg["aa_no_budget"]["strict_preregistered_false_warning_point_max"])
        summary["report_only"]["aa_no_budget_strict_010"] = {
            "threshold": strict_max,
            "k": r_aa_nb_warn["k"],
            "n": r_aa_nb_warn["n"],
            "rate": r_aa_nb_warn["rate"],
            "met": r_aa_nb_warn["rate"] <= strict_max if r_aa_nb_warn["n"] > 0 else None,
            "known_limitation": cfg["aa_no_budget"].get("known_limitation", ""),
        }
    if (
        cfg["aa_generous"]["assert"]
        and r_aa_gen["n"] > 0
        and r_aa_gen["wilson_hi"] > cfg["aa_generous"]["wilson_upper_max"]
    ):
        summary["failures"].append(
            f"aa_generous false-FAIL Wilson upper {r_aa_gen['wilson_hi']:.4f} "
            f"> {cfg['aa_generous']['wilson_upper_max']}"
        )
    if cfg["aa_no_budget"]["assert"] and r_aa_nb_warn["n"] > 0:
        if r_aa_nb_fail["k"] > 0:
            summary["failures"].append(f"aa_no_budget emitted {r_aa_nb_fail['k']} FAIL verdict(s)")
        if r_aa_nb_warn["rate"] > cfg["aa_no_budget"]["false_warning_point_max"]:
            summary["failures"].append(
                f"aa_no_budget false-WARNING rate {r_aa_nb_warn['rate']:.4f} "
                f"> {cfg['aa_no_budget']['false_warning_point_max']}"
            )

    # Slowdown dose-response curve
    factors = [float(f) for f in cfg["dose_response"]["factors"]]
    curve: list[float] = []
    for f in factors:
        recs = [t for t in trials if t.group == "slowdown" and math.isclose(t.factor, f)]
        det = _rate(recs, lambda t: t.verdict in ("WARNING", "FAIL"))
        summary["groups"][f"slowdown_{f}"] = det
        curve.append(det["rate"])
        spec = cfg["slowdown_detection"].get(f"{f:.2f}") or cfg["slowdown_detection"].get(str(f))
        if spec and spec.get("assert") and det["n"] > 0:
            if "wilson_lower_min" in spec and det["wilson_lo"] < spec["wilson_lower_min"]:
                summary["failures"].append(
                    f"slowdown {f}x Wilson lower {det['wilson_lo']:.4f} "
                    f"< {spec['wilson_lower_min']}"
                )
            if "point_estimate_min" in spec and det["rate"] < spec["point_estimate_min"]:
                summary["failures"].append(
                    f"slowdown {f}x point estimate {det['rate']:.4f} < {spec['point_estimate_min']}"
                )

    ok_mono, mono_errs = check_dose_response_monotonic(
        curve, tolerance=float(cfg["dose_response"]["monotonic_tolerance"])
    )
    if cfg["dose_response"]["assert"] and not ok_mono:
        summary["failures"].extend(f"dose_response: {e}" for e in mono_errs)

    # Improvements must never FAIL
    imp = [t for t in trials if t.group == "improvement"]
    r_imp_fail = _rate(imp, lambda t: t.verdict == "FAIL")
    summary["groups"]["improvements_fail"] = r_imp_fail
    if cfg["improvements"]["assert"] and r_imp_fail["k"] > 0:
        summary["failures"].append(f"improvement emitted {r_imp_fail['k']} FAIL verdict(s)")

    # Noisy neighbour
    nn = [t for t in trials if t.group == "noisy_neighbour"]
    r_nn_fail = _rate(nn, lambda t: t.verdict == "FAIL")
    r_nn_inc = _rate(nn, lambda t: t.verdict in ("INCONCLUSIVE", "WARNING"))
    r_aa_inc = _rate(aa_gen, lambda t: t.verdict in ("INCONCLUSIVE", "WARNING"))
    summary["groups"]["noisy_neighbour_fail"] = r_nn_fail
    summary["groups"]["noisy_neighbour_inc_or_warn"] = r_nn_inc
    summary["groups"]["aa_generous_inc_or_warn"] = r_aa_inc
    if (
        cfg["noisy_neighbour"]["assert"]
        and r_nn_fail["n"] > 0
        and r_nn_fail["wilson_hi"] > cfg["noisy_neighbour"]["false_fail_wilson_upper_max"]
    ):
        summary["failures"].append(
            f"noisy_neighbour false-FAIL Wilson upper {r_nn_fail['wilson_hi']:.4f} "
            f"> {cfg['noisy_neighbour']['false_fail_wilson_upper_max']}"
        )
    if (
        cfg["noisy_neighbour"]["assert"]
        and cfg["noisy_neighbour"].get("inconclusive_or_flagged_must_exceed_quiet_aa")
        and r_nn_inc["n"] > 0
        and r_aa_inc["n"] > 0
        and r_nn_inc["rate"] <= r_aa_inc["rate"]
    ):
        summary["failures"].append(
            f"noisy_neighbour inconclusive/warning rate {r_nn_inc['rate']:.4f} "
            f"<= quiet aa_generous rate {r_aa_inc['rate']:.4f}"
        )
    return summary
