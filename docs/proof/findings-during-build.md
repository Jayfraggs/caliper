# Findings Recorded During Proof Suite Build (X2–X8)

Per proof-pack rules (X2 §4), product bugs or contract discrepancies discovered while building the proof suite are **recorded here, not fixed** (fixes happen in X10).

## X2 Findings

### Finding X2-1: `caliper benchmark validate --file <invalid.yaml>` exits `5` instead of `2`
- **Test ID:** `tests/proof/scenario/test_language_scenarios.py::test_step03_define_validate_and_reject_invalid[<lang>]`
- **Observed:** `caliper --project <dir> benchmark validate --file bad.yaml --json` returned exit code `5` (`VALIDATION_OR_CORRECTNESS_FAILURE`) with JSON `"ok": false` and clear Pydantic validation error (`command: List should have at least 1 item`).
- **Expected by X2:** exit code `2` (`INVALID_ARGS_OR_CONFIG`).
- **Notes:** `docs/cli-reference.md` documents `2` for invalid arguments/config and `5` for validation/correctness failure. Clarify whether `benchmark validate` should keep `5` or return `2` on invalid benchmark definition YAML in X10.
- **Test action:** Assertion kept at `exit_code == 2` (not weakened).

### Note X2-N1 (informational): `caliper report --json` includes wall-clock `generated_at`
- **Test ID:** `tests/proof/scenario/test_language_scenarios.py::test_step16_17_reports_and_history[<lang>]`
- **Observed:** Two consecutive `caliper report --json` calls produce byte-identical output except for the `generated_at` timestamp field.
- **Test action:** The test strips `generated_at` recursively before checking determinism; recorded here so X3/X10 can decide whether to expose a deterministic-timestamp flag or document `generated_at` explicitly as the only varying field.

