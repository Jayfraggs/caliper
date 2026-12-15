# Validation Report: Caliper Skill Package

Date: 2026-12-15. Package: Caliper (`skills/caliper/`, V1.0.0 skill restructured for V2).  
Archived V1.0.0 report: [validation-report-v1.0.0.md](../../../docs/history/v1/validation-report-v1.0.0.md).

## Static package validation

Command: `python3 -B skills/caliper/tests/validate_package.py`

```
Validating: caliper (static checks only)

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
PASS  description is single-line and <= 1024 chars                               [753 chars]
PASS  directory name matches skill name                                        
PASS  compatibility (if present) <= 500 chars                                  
PASS  SKILL.md under 500 lines                                                   [122 lines]
PASS  skill LICENSE is byte-identical to root LICENSE                          
PASS  all relative links and anchors resolve                                   
PASS  every Markdown file in skill is reachable from SKILL.md                  
PASS  no long duplicated lines across files                                    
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

29/29 checks passed. Markdown files: 60; total files: 62.
Reminder: this is static validation. No coding agent was run.
```

## Notes

- Static checks confirm structure, frontmatter, links, hygiene, license parity, and static scenario instruction coverage.
- Real coding-agent execution of scenarios A–J in [scenario-tests.md](scenario-tests.md) remains **NOT RUN** (scheduled for P9).
- Third-party provenance and licensing are recorded in [SOURCES-AND-INTEGRATION.md](../../../SOURCES-AND-INTEGRATION.md).
