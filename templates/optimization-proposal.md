# Template: Optimization Proposal

Write this before making a non-trivial change, and always for AMBER and RED changes (where it doubles as the approval request). For trivial GREEN changes a two-line version is enough.

```markdown
# Optimization proposal: <short title>

## Problem
- Symptom and metric: <what is slow or large, measured how, with what number>
- Evidence: <profile or benchmark artifact, command, date> (evidence level: <E1 | E2 | E3 | E4>)
- Share of the resource owned by this code: <percent from profile>
- Upper bound on overall gain (Amdahl, 1/(1-p)): <value>

## Hypothesis
- Why the change should help (mechanism): <explanation>
- Metric expected to move and by roughly how much: <estimate, labeled as an estimate>
- What would falsify it: <observation that means the hypothesis is wrong>

## Proposed change
- Lever (highest level first): <eliminate work | algorithm | data structure | batching/caching | concurrency | implementation | build/runtime | rewrite>
- Scope: <files, functions>; diff size: <small | medium | large>
- Reversibility: <how to undo>

## Risk and tier
- Tier: <GREEN | AMBER | RED> because <reason from the classification procedure>
- Correctness risks: <behavior, precision, ordering, security, concurrency>
- Operational risks: <production, data, cost, portability>
- Maintenance cost: <added complexity>
- Alternatives at a lower tier: <options>

## Validation plan
- Correctness oracle: <tests | golden | differential | tolerance policy>
- Benchmark: <command, input, environment, runs, interleaving>
- Success criterion: <budget or threshold justified by requirement and measured noise>
- Guard to add: <benchmark | counter | budget | alert>

## Approval (AMBER and RED)
- Requested from: <person>
- Decision: <approved | declined | pending> on <date>, scope: <exactly what was approved>
```

## Notes

- If measurement is not yet possible, say so and label the expected gain an estimate.
- Declined proposals go in the [ledger](performance-ledger.md) so they are not re-proposed without new evidence.
- See [core/optimization-workflow](../core/optimization-workflow.md) and [core/risk-classification](../core/risk-classification.md).
