# Guided Optimisation Engine (`caliper optimise`)

Caliper enforces a guided, restart-safe experiment lifecycle for performance optimisations. **Division of labor:** the coding agent (or developer) reasons and edits code; Caliper measures, validates, gates, and records. Caliper never edits project code and never mutates Git state (`commit`, `stash`, `checkout`, `reset`, `push`, or `revert`).

## 1. Lifecycle State Machine

```mermaid
flowchart LR
  identified --> baselined --> hypothesised --> proposed
  proposed -->|"GREEN"| applied
  proposed -->|"AMBER / RED"| awaiting_approval
  awaiting_approval --> approved --> applied
  awaiting_approval --> denied --> decided
  applied --> correctness_checked --> candidate_benchmarked --> compared --> decided --> recorded
  correctness_checked -->|"failed"| decided
```

Terminal states: `recorded`, `aborted`, `blocked`. Every transition is validated against `ALLOWED_TRANSITIONS` and persisted atomically to `.caliper/experiments/<exp_id>.json` so interrupted workflows resume cleanly across restarts.

## 2. Hard Gates (Enforced in Code)

1. **Baseline required:** An experiment cannot leave `identified` without an attached baseline (`optimisation.require_baseline: true`).
2. **Correctness before candidate benchmarking:** `candidate_benchmarked` is blocked until `correctness_checked` has passed (`optimisation.require_correctness_tests: true`).
3. **`keep` decision gate:** `keep` requires passing correctness, a `completed` candidate run, a P6 comparison, and a verdict that is not `FAIL`, `INCONCLUSIVE`, or `BLOCKED`. An `INCONCLUSIVE` verdict only allows `inconclusive`, `revise`, `revert`, or `rejected`.
4. **Approval checkpoint:** `AMBER` and `RED` experiments cannot reach `applied` without a matching `ApprovalRecord` routed through `SafetyPolicy`. Non-interactive runs default to deny (exit `7`).
5. **Definition fingerprint lock:** Comparing a candidate whose `definition_fingerprint` differs from the baseline is blocked (exit `7`).

## 3. Risk Classification & Diff Escalation

- **Declared `change_type`:** `local-algorithm` / `allocation-reduction` -> `GREEN`; `caching` / `concurrency` / `dependency` / `numeric-precision` / `db-access` -> `AMBER`; `schema` / `infrastructure` / `security-relevant` / `public-api` / `test-or-validation-change` / `other` (or unknown) -> `RED`.
- **Evidence-based diff escalation (conservative heuristics):**
  - Touching dependency manifests/lockfiles escalates to at least `AMBER`.
  - Removing/skipping tests or weakening assertions, or touching files matching `optimisation.sensitive_file_patterns`, escalates to `RED`.
  - Files outside `--scope` emit a warning.
  - *Limitations:* Diff heuristics can produce false positives (e.g., refactoring a test helper) and false negatives (e.g., indirect behavioral changes).

## 4. Git Integration (Optional by Design)

- **Git present:** Captures branch, starting commit, dirty state, changed files, diff hash, and provides the exact revert command as *text* (`git restore --source=... -- ...`) without ever running it (`optimisation.auto_revert_failed_changes` accepts only `false`). Dirty trees at start require `--ack-dirty`.
- **Git absent:** Records SHA-256 file hashes for `--file` targets, marks `revert_safety: "unknown"`, and requires a written `--recovery-plan` before `record-change` can mark the experiment `applied`.

## 5. Standard Command Sequence (for P9 Skill Integration)

```bash
caliper optimise start --benchmark <name> --title "<title>" --file <path>
caliper optimise baseline <exp_id>
caliper optimise hypothesis <exp_id> --hypothesis "<what & expected metric delta>" --change-type local-algorithm
caliper optimise propose <exp_id>
# (if AMBER/RED: caliper optimise approve <exp_id> --interactive)
caliper optimise record-change <exp_id> --file <path>
caliper optimise check <exp_id>
caliper optimise candidate <exp_id>
caliper optimise compare <exp_id>
caliper optimise decide <exp_id> --decision keep --reason "<rationale>"
```
