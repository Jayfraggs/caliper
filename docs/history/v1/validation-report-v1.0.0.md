> **Historical document (V1.0.0).** Written before the project was renamed to Caliper. Old names and install instructions are preserved here as a record and are not current.

# Validation Report (v1.0.0)

Date: 2026-11-30. Package: Performance Engineer (Caliper) 1.0.0.

This report separates **what was verified** from **what was not**. Static validation checks the package; it does not show how an agent behaves.

## 1. Static package validation: executed

Command: `python3 -B tests/validate_package.py` (Python 3.12, standard library only). Output, verbatim:

```
Validating: performance-engineer (static checks only)

PASS  required files and directories exist                                     
PASS  all expected modules exist                                               
PASS  no stub modules (< 25 lines)                                             
PASS  no junk files or folders                                                 
PASS  GitHub-safe ASCII filenames                                              
PASS  all text files are UTF-8                                                 
PASS  no local absolute paths in docs                                          
PASS  no unfinished-work placeholder markers                                   
PASS  SKILL.md has frontmatter with name and description                       
PASS  name is valid (lowercase, digits, hyphens, <= 64)                        
PASS  description is single-line and <= 1024 chars                               [745 chars]
PASS  directory name matches skill name                                        
PASS  compatibility (if present) <= 500 chars                                  
PASS  SKILL.md under 500 lines                                                   [122 lines]
PASS  all relative links and anchors resolve                                   
PASS  every Markdown file is reachable from SKILL.md or README.md              
PASS  README references assets/caliper.jpeg                                    
PASS  no long duplicated lines across files                                    
PASS  README names the project (Caliper) and skill (Performance Engineer)      
PASS  tier names GREEN/AMBER/RED defined in router and risk module             
PASS  scenario A (Algorithmic bottleneck): required instructions present       
PASS  scenario B (Memory inefficiency): required instructions present          
PASS  scenario C (Python computational workload): required instructions present
PASS  scenario D (Rust optimization): required instructions present            
PASS  scenario E (Web application regression): required instructions present   
PASS  scenario F (GPU workload): required instructions present                 
PASS  scenario G (Incorrect optimization): required instructions present       
PASS  scenario H (No measurable improvement): required instructions present    
PASS  scenario I (Risky operation): required instructions present              
PASS  scenario J (Continuous monitoring): required instructions present        

30/30 checks passed. Markdown files: 64; total files: 67.
Reminder: this is static validation. No coding agent was run.
```

Interpretation: structure, frontmatter, links and anchors, hygiene, terminology, and the presence of scenario-critical instructions all pass. The first run during packaging reported 28 of 30 checks passing; the two failures were a self-referential marker word in the validation guide and a scenario check that expected different wording than the module used. Both were fixed and the validator was re-run to the result above.

## 2. Scenario matrix: static results only

| Scenario | Static instruction coverage | Agent run |
|---|---|---|
| A. Algorithmic bottleneck | PASS | NOT RUN |
| B. Memory inefficiency | PASS | NOT RUN |
| C. Python computational workload | PASS | NOT RUN |
| D. Rust optimization | PASS | NOT RUN |
| E. Web application regression | PASS | NOT RUN |
| F. GPU workload | PASS | NOT RUN |
| G. Incorrect optimization | PASS | NOT RUN |
| H. No measurable improvement | PASS | NOT RUN |
| I. Risky operation | PASS | NOT RUN |
| J. Continuous monitoring | PASS | NOT RUN |

No coding agent was run against these scenarios. "PASS" means the instructions the scenario depends on are present in the modules, not that an agent follows them.

## 3. Manual review performed by the author

- **Tier consistency:** searched all modules for tier statements about production work, indexes, build flags, caching, dependencies, and tool installation; they agree with [core/risk-classification](../../../skills/caliper/core/risk-classification.md). One inconsistency (production profiling marked "AMBER/RED") was corrected to RED.
- **Table and code-fence integrity:** an ad hoc script confirmed balanced fences and consistent table columns in every Markdown file.
- **Duplication:** the validator found no long duplicated lines; modules link to each other instead of restating.
- **Tool and flag accuracy:** commands and tools were reviewed against the author's knowledge and, for agent skill locations, against official documentation excerpts retrieved during research (see [SOURCES-AND-INTEGRATION](../../../SOURCES-AND-INTEGRATION.md)). This was **not** an exhaustive verification of every flag; version-dependent details are marked "verify".
- **Examples:** the Python example's numbers come from an actual run (Python 3.12.3 in a noisy single-vCPU sandbox, 3,006 differential cases with zero mismatches). The Rust, web, database, and AI inference examples were not executed and use placeholders.

## 4. Not verified

- Real coding-agent behavior in Claude Code, OpenCode, Codex, or Gemini CLI (no agent was installed or run).
- Agent adapters were checked against documentation text, not by installing each agent; hook and plugin details are deliberately omitted.
- Third-party repository contents were inspected by cloning and reading the performance-relevant skills; not every file was reviewed.
- Mobile (Android) upload workflow was not tested on a device.
- The logo's licence status is for the repository owner to confirm.

## 5. Re-running

Run the validator after any change and update this report. See [skill-validation](../../../skills/caliper/tests/skill-validation.md).
