# Validation Rules

An optimization is valid only if behavior is preserved and the speedup is real. This module defines the correctness gate and the rejection protocol.

## 1. What must be preserved

Outputs for all inputs the code accepts; error and exception behavior; ordering and determinism guarantees callers rely on; numerical results within an agreed tolerance; resource limits and timeouts; thread-safety guarantees; security properties (validation, sanitization, bounds checks, authentication, authorization, constant-time operations); logging, metrics, and audit behavior that others depend on; public API contracts.

## 2. Establish a correctness oracle before changing code

| Situation | Oracle |
|---|---|
| Good tests exist | Run them before (must pass) and after. |
| Thin tests | Write **characterization tests**: record outputs of the current code on representative and edge inputs (golden files), then require equality after the change. |
| A rewrite or algorithm swap | **Differential test**: keep the old implementation and compare old vs new on many generated inputs, including empty, single, duplicate, extreme, and adversarial cases. Property-based testing frameworks fit well. |
| Numeric code | Define the tolerance first (see section 3), then compare with that tolerance. |
| Concurrent code | Race detector and stress runs (see section 4), plus deterministic-output comparison. |

## 3. Numerical correctness

- Floating-point addition is not associative. Parallel reductions, SIMD, changed loop order, fused multiply-add, and fast-math flags can change the last bits or more.
- State the policy before optimizing: **bitwise identical**, or **within tolerance** (absolute and/or relative, justified by the domain). Use a library comparison with explicit tolerances, not exact equality, when approximate is allowed.
- Any change that can alter results beyond the agreed policy is AMBER at minimum (precision change) and is **rejected** if it violates a stated requirement.
- Lower precision (float16, bfloat16, int8 quantization), approximate algorithms, and relaxed math are semantic changes. Never apply them as "free" speedups. See [risk-classification](risk-classification.md).
- Test with ill-conditioned inputs, very large and very small magnitudes, NaN and infinity, and signed zeros where relevant.

## 4. Concurrency correctness

- Run available race detectors (ThreadSanitizer, `go test -race`, language equivalents) on the changed code. They find races; they are not timing tools, so benchmark without them.
- Check for deadlocks, lost wakeups, ordering assumptions, and shared mutable state introduced by parallelism.
- Verify output determinism where it was deterministic before.

## 5. Security and reliability

Never remove or weaken input validation, bounds checks, authentication or authorization, rate limits, timeouts, retries with backoff, or constant-time comparisons for speed. If one of these is the bottleneck, that is a RED discussion with the owner, not a silent change. See [risk-classification](risk-classification.md).

## 6. Caching correctness

Every input that changes the result must be part of the cache key (tenant, user, locale, permissions, feature flags, versions). State the staleness window and the invalidation path. Never cache what must be fresh (balances, permissions, inventory at checkout). See [patterns/caching](../patterns/caching.md).

## 7. Tests are not the thing to change

If an optimization requires editing, skipping, or deleting a test to pass, treat it as a failed change. Only update a test when the test encoded a bug, and then explain it explicitly and separately.

## 8. Rejection protocol (faster but different)

When a candidate is faster but behavior differs:

1. **Stop.** Do not keep it, merge it, or "fix the test".
2. **Reproduce** the difference with the smallest failing input.
3. **Explain** in plain terms what changed (for example: "the cached version returns stale data after an update", "the parallel sum differs in the 9th digit", "the early exit skips the final validation").
4. **Preserve the original** implementation; revert the change.
5. **Offer a safe alternative** if one exists (a narrower optimization, an opt-in flag, a tolerance proposal for approval), clearly marked with its tier.
6. **Record** it in the ledger as rejected, with the failing input.

## 9. Evidence to attach to a kept change

Tests run and their result; oracle used (golden, differential, tolerance); race or sanitizer runs if relevant; before/after benchmark with spread; the tier and any approval. If any item was not done, say so in the report.
