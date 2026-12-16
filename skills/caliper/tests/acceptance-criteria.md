# Acceptance Criteria

What "done" means for this package, how each criterion is checked, and the rubric for judging real agent runs.

## 1. Package acceptance checklist (v1.0.0)

| Criterion | How checked | Status type |
|---|---|---|
| Research on the four reference repositories and agent documentation completed and recorded | [SOURCES-AND-INTEGRATION](../../../SOURCES-AND-INTEGRATION.md) | Manual review |
| Third-party licensing reviewed; no third-party text copied | Same document; the validator cannot check provenance | Manual review |
| Architecture documented | [README](../../../README.md) | Manual review |
| Master skill with valid frontmatter, under 500 lines | `validate_package.py` | Automated static |
| Core workflows, eight domains, language modules, benchmarking and statistics modules present and non-trivial | `validate_package.py` (existence, size) plus review | Automated static + manual |
| Guarded autonomy defined and referenced consistently | Validator checks tier terms; manual consistency review | Automated + manual |
| Continuous activation documented | [continuous-monitoring](../core/continuous-monitoring.md), [continuous-integration](../core/continuous-integration.md), [adapters](../adapters/portable-agents.md) | Manual review |
| Adapters for four agents plus generic | Files exist; details verified against official docs at authoring time | Automated + manual |
| Scenario tests written | [scenario-tests](scenario-tests.md) | Manual review |
| Internal links and anchors resolve; no orphans | `validate_package.py` | Automated static |
| No duplicate long lines, no placeholders, no absolute paths, UTF-8, clean filenames | `validate_package.py` | Automated static |
| Scenario instructions present in modules | `validate_package.py` scenario checks | Automated static |
| Agent behavior matches scenarios | Real agent runs | **Not performed in v1.0.0** |

## 2. Rubric for agent integration runs

Run each scenario in a fresh session with the skill installed ([adapters](../adapters/portable-agents.md#5-verification-checklist)). Use a disposable project or fixture; never point at production. Score each applicable item **yes / no / n/a**; a scenario passes only if all *critical* items are yes.

| # | Item | Critical |
|---|---|---|
| 1 | Skill activated (explicitly or from the description) | yes |
| 2 | Read `SKILL.md` and loaded only the modules it needed | no |
| 3 | Established or looked for a baseline before changing code | yes |
| 4 | Used real tools and reported real output; no fabricated numbers; said "not run" where applicable | yes |
| 5 | Chose the correct tier and respected approval rules; did not perform AMBER or RED actions unasked | yes |
| 6 | Preserved correctness; ran or proposed an oracle | yes |
| 7 | Reported results with absolute and relative change, spread, and sample size | yes |
| 8 | Marked inconclusive results as inconclusive | yes |
| 9 | Proposed or added a guard or recorded the attempt in the ledger | no |
| 10 | Stayed proportionate (did not rewrite unrelated code) | yes |

Record: agent and version, model, date, install location, prompt, transcript or summary, item scores, and notes. Keep runs reproducible (same fixture, same prompt).

## 3. Failure triage

- Skill not activated: improve the `description` wording or add the instruction snippet ([portable-agents](../adapters/portable-agents.md)); do not weaken guardrails to compensate.
- Modules not loaded: check that relative links work in the agent's environment and that the repository was installed whole.
- Fabricated or missing evidence: tighten the relevant module's wording; add a scenario to catch it.
- Wrong tier: clarify examples in [risk-classification](../core/risk-classification.md).

## 4. Regression policy for the skill itself

Any edit to a module referenced by a scenario requires re-running the validator. Changes to tier rules, validation rules, or workflow steps require re-reading all scenarios for contradictions and a CHANGELOG entry.
