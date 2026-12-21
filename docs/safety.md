# Safety Model and Enforcement Boundaries

Caliper implements guarded autonomy (`GREEN`, `AMBER`, `RED`) in `caliper.safety.SafetyPolicy` and routes all toolkit subprocesses through `caliper.execution.CommandRunner`.

> **Honest boundary:** Caliper **cannot** intercept or prevent an AI coding agent (or human) from editing files or running shell commands outside Caliper. Enforcement applies only to operations routed through the Caliper toolkit.

## Approval Mechanics

- **Interactive TTY:** Prompts `[y/N]` for `AMBER` and `RED` actions. Approved actions are logged (actor, timestamp, tier, scope, reason) to `.caliper/history/events.jsonl`.
- **Non-interactive (default):** Denies `AMBER` and `RED` actions with exit code `7` (`SafetyBlockedError`), unless an explicit scope-matched `approval_token` (`<kind>:<target>`) is supplied for that specific action. There is no blanket "yes to all" flag.

## Spec Rules 1–12 Enforcement Classification

| # | Spec Rule | Classification | Mechanism |
|---|---|---|---|
| 1 | No production benchmarking by default | Enforced by Caliper (for toolkit actions) | `safety.allow_production_targets=false` denies `PRODUCTION_TARGET` / `is_production=True` |
| 2 | No destructive command without approval | Enforced only for actions routed through Caliper | `SafetyPolicy` requires RED approval for `DESTRUCTIVE_OPERATION` / `DELETE_DATA` |
| 3 | No unbounded benchmark execution | Enforced by Caliper | `CommandRunner` enforces `timeout_seconds` and kills the process tree |
| 4 | No unlimited parallel benchmark processes | Enforced by Caliper (P3/P4) | `max_parallel_benchmarks` config key ships in P3/P4 |
| 5 | No silent dependency changes | Enforced for toolkit actions + P7 diff escalation | `MODIFY_DEPENDENCY` requires AMBER approval; P7 `record-change` escalates touched manifests to AMBER |
| 6 | No disabling tests to improve scores | Enforced by P7 heuristic + advisory | P7 `record-change` flags removed/skipped tests as RED; direct agent edits outside Caliper remain advisory |
| 7 | No accepting an optimisation that breaks correctness | Enforced by Caliper (P7) | Hard gates 2 & 3 block `candidate_benchmarked` and `keep` without passing correctness |
| 8 | No automatic deletion of history | Enforced by Caliper | `JsonStorage` uses exclusive-create / append-only JSONL; no auto-prune |
| 9 | No unapproved network activity | Enforced only for actions routed through Caliper | `NETWORK_ACCESS` requires AMBER approval; OS-level network is not sandboxed |
| 10 | No automatic commit or push | Enforced by Caliper (no git write calls) + advisory | Caliper never runs `git commit` or `git push` |
| 11 | Never pretend a failed safety check succeeded | Enforced by Caliper | Raises `SafetyBlockedError` (exit `7`) |
| 12 | Preserve the developer's ability to cancel | Enforced by Caliper | `CommandRunner` catches `KeyboardInterrupt`, kills child process tree, returns `cancelled` |

## HTTP Load-Test Safety (D-35)

Load generation is restricted to loopback (`127.0.0.1`, `::1`, `localhost`) or hosts explicitly listed in `safety.load_test_allowed_hosts`. Non-allowlisted hosts and cap exceedances are denied with exit code `7` (`SafetyBlockedError`), and `allow_production_targets` does not override the allowlist. See [load-testing.md](load-testing.md).
