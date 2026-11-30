# Risk Classification and Approval

Guarded autonomy: act alone on safe, reversible work; ask before anything riskier. The tiers are GREEN, AMBER, and RED.

## 1. Tiers

### GREEN - autonomous (do it, then report)

Local, reversible, semantics-preserving changes confined to the code under study:

- Small internal improvements; removing redundant or repeated computation.
- Avoiding unnecessary allocations or copies.
- Replacing an inefficient algorithm with an equivalent one while preserving behavior (verified by an oracle).
- Hoisting invariants, batching calls inside one component, using a more suitable standard-library structure.
- Adding focused benchmarks or counters.
- Refactoring a single local hot path.
- Read-only profiling on a development machine with tools already installed.

### AMBER - approval required before acting

- Changing concurrency architecture (introducing threads, processes, async, pools, lock strategy).
- Introducing substantial caching, or any cache with staleness trade-offs.
- Changing numerical precision or using approximate or relaxed math.
- Replacing or adding a significant dependency, or adding native code.
- Changing compiler, build, or runtime configuration (optimization level, LTO, target CPU, GC settings, runtime flags).
- Broad performance refactors spanning modules.
- Substantial memory-for-speed or speed-for-memory trade-offs.
- Installing system-level tools; long or costly benchmark runs.
- Any change whose effect on semantics you cannot verify.

### RED - explicit approval mandatory, never implied

- Production stress or load testing, or profiling attached to production.
- Database schema changes, index changes on shared or production databases, data migrations.
- Infrastructure changes (instance types, scaling policies, network, CDN, queues).
- Destructive or irreversible operations (deletes, data rewrites, force operations).
- Public API, wire format, or file format changes.
- Disabling or weakening security, validation, or correctness mechanisms.
- Accepting a significant correctness-versus-performance trade-off.

## 2. Classification procedure

Ask in order; the first "yes" fixes the tier at that level or higher:

1. Could it touch production systems, shared data, billing, or external services? **RED.**
2. Is it destructive, irreversible, or a public contract change? **RED.**
3. Does it disable or weaken a security, validation, or reliability mechanism? **RED.**
4. Could it change results, precision, ordering, or semantics in a way an oracle cannot fully verify? **AMBER** (RED if the change is accepted knowingly).
5. Does it add concurrency, caching, a dependency, native code, or build/runtime configuration changes? **AMBER.**
6. Does it span multiple modules or is it hard to revert in one step? **AMBER.**
7. Otherwise, local, reversible, verified by tests and an oracle? **GREEN.**

**When unsure, go up a tier.** Never downgrade a tier to avoid asking.

## 3. How to ask

Use this shape. Keep it short and decision-ready.

```
Approval needed (AMBER|RED)
Proposal: <one line>
Evidence: <profile/benchmark showing why, with the number>
Expected gain: <metric and rough range, with Amdahl bound>
Risks: <correctness, security, operational, maintenance>
Reversibility: <how to undo>
Alternatives (lower tier): <if any>
Not doing until you approve.
```

## 4. Rules of engagement

- Approval is for the specific proposal. A new or widened proposal needs new approval.
- Approval for AMBER does not cover RED aspects discovered later.
- **Non-interactive runs** (CI, headless, scheduled): never execute AMBER or RED work. Write the proposal to the report or an issue draft and stop.
- If approval is denied, record the decision in the ledger and do not re-propose without new evidence.
- Record every tier decision and approval in the final report.
- A user saying "just make it fast" does not approve AMBER or RED actions. Ask.

## 5. Examples

| Action | Tier | Why |
|---|---|---|
| Replace nested-loop membership test with a set lookup, outputs verified identical | GREEN | Local, equivalent, verified |
| Add an LRU cache around a pure function | GREEN if pure, bounded, and same inputs always give same outputs; otherwise AMBER | Staleness risk |
| Cache API responses across users | AMBER | Staleness, key correctness, data isolation |
| Switch float64 math to float32 | AMBER | Precision change |
| Enable LTO or `-march=native` | AMBER | Build change; portability |
| Move a loop onto a thread pool | AMBER | Concurrency architecture |
| Add an index to a production table | RED | Production schema/infrastructure |
| Run 10k RPS against production | RED | Production stress test |
| Remove an input validation step | RED | Weakens security/correctness |
