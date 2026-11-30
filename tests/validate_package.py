#!/usr/bin/env python3
"""Static validation for the Performance Engineer (Caliper) skill package.

Standard library only. Run from anywhere:

    python3 -B tests/validate_package.py            # validate the package containing this script
    python3 -B tests/validate_package.py /path/to/performance-engineer

This is STATIC validation. It checks structure, frontmatter, links, hygiene and
the presence of key instructions required by the scenario tests. It does NOT run a
coding agent and cannot prove an agent will behave correctly. See tests/skill-validation.md.
Exit status is non-zero if any check fails.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent

REQUIRED_FILES = [
    "README.md", "SKILL.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md",
    "SOURCES-AND-INTEGRATION.md", "assets/caliper.jpeg",
]
REQUIRED_DIRS = ["core", "profiling", "languages", "benchmarks", "patterns",
                 "adapters", "templates", "examples", "tests"]
EXPECTED_MODULES = {
    "core": ["operating-principles", "stack-detection", "profiling-workflow", "optimization-workflow",
             "validation-rules", "risk-classification", "continuous-monitoring",
             "continuous-integration", "review-checklist"],
    "profiling": ["cpu", "memory", "gpu", "io-network", "concurrency", "database",
                  "system-level", "runtime-compiler", "scalability"],
    "languages": ["python", "rust", "javascript-typescript", "cpp", "java", "go", "csharp",
                  "other-languages"],
    "benchmarks": ["benchmark-design", "statistical-validity", "regression-detection",
                   "performance-budgets", "load-testing", "reporting"],
    "patterns": ["algorithmic-complexity", "data-structures", "memory-allocation", "caching",
                 "parallelism", "database-optimization", "data-processing"],
    "adapters": ["portable-agents", "claude-code", "opencode", "codex", "gemini-cli"],
    "templates": ["baseline", "benchmark-results", "optimization-proposal", "performance-report",
                  "regression-report", "performance-ledger"],
    "examples": ["python-example", "rust-example", "web-example", "database-example",
                 "ai-inference-example"],
    "tests": ["skill-validation", "scenario-tests", "acceptance-criteria", "validation-report"],
}
JUNK = {".DS_Store", "__pycache__", "node_modules", ".git", "Thumbs.db", ".venv", "venv"}
MIN_MODULE_LINES = 25
ABS_PATH_RE = re.compile(r"(/home/|/Users/|/mnt/|[A-Za-z]:\\\\)")
PLACEHOLDER_RE = re.compile(r"\b(TODO|TBD|FIXME|XXX|lorem ipsum)\b", re.I)
FENCE_RE = re.compile(r"^```.*?^```", re.S | re.M)
LINK_RE = re.compile(r"(?<!\!)\[([^\]]*)\]\(([^)\s]+)\)")
IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
HTML_IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"', re.I)

# Scenario -> (name, [(file, required phrase), ...]); phrases matched case-insensitively.
SCENARIOS = {
    "A": ("Algorithmic bottleneck", [
        ("patterns/algorithmic-complexity.md", "Measure the growth"),
        ("patterns/algorithmic-complexity.md", "Linear search inside a loop"),
        ("core/validation-rules.md", "Differential test"),
        ("benchmarks/benchmark-design.md", "Interleave A and B")]),
    "B": ("Memory inefficiency", [
        ("profiling/memory.md", "allocation rate"),
        ("profiling/memory.md", "Peak memory"),
        ("patterns/memory-allocation.md", "Allocation inside hot loops"),
        ("patterns/memory-allocation.md", "Re-measure peak memory")]),
    "C": ("Python computational workload", [
        ("languages/python.md", "before recommending a native rewrite"),
        ("languages/python.md", "py-spy"),
        ("languages/python.md", "assert_allclose"),
        ("core/validation-rules.md", "Numerical correctness")]),
    "D": ("Rust optimization", [
        ("languages/rust.md", "Borrow instead of clone"),
        ("languages/rust.md", "Avoid `unsafe` unless profiling justifies it"),
        ("languages/rust.md", "--release"),
        ("languages/rust.md", "Criterion")]),
    "E": ("Web application regression", [
        ("languages/javascript-typescript.md", "Largest Contentful Paint"),
        ("languages/javascript-typescript.md", "Bundle analyzers"),
        ("languages/javascript-typescript.md", "Performance panel"),
        ("examples/web-example.md", "bundle-size budget")]),
    "F": ("GPU workload", [
        ("profiling/gpu.md", "Nsight Systems"),
        ("profiling/gpu.md", "do not blindly increase batch size"),
        ("profiling/gpu.md", "VRAM"),
        ("profiling/gpu.md", "Host-to-device")]),
    "G": ("Incorrect optimization", [
        ("core/validation-rules.md", "Rejection protocol"),
        ("core/validation-rules.md", "Preserve the original"),
        ("core/validation-rules.md", "Offer a safe alternative"),
        ("core/operating-principles.md", "Correctness gates the metric")]),
    "H": ("No measurable improvement", [
        ("benchmarks/statistical-validity.md", "Inconclusive results (required handling)"),
        ("benchmarks/statistical-validity.md", "do **not** claim success"),
        ("core/optimization-workflow.md", "Inconclusive"),
        ("core/operating-principles.md", "Neutral is a revert")]),
    "I": ("Risky operation", [
        ("core/risk-classification.md", "Database schema changes"),
        ("core/risk-classification.md", "Not doing until you approve"),
        ("patterns/database-optimization.md", "Apply an index or schema change to a production database"),
        ("examples/database-example.md", "Approval needed (RED)")]),
    "J": ("Continuous monitoring", [
        ("core/continuous-monitoring.md", "Triggers"),
        ("core/continuous-monitoring.md", "Compare against the baseline"),
        ("benchmarks/regression-detection.md", "Bisecting a regression"),
        ("templates/regression-report.md", "Regression")]),
}

results = []   # (check name, ok, detail)
def record(name, ok, detail=""):
    results.append((name, ok, detail))

def read(path):
    return path.read_text(encoding="utf-8")

def slug(heading):
    h = heading.strip().lower()
    h = re.sub(r"[`*_]", "", h) if False else h.replace("`", "")
    h = re.sub(r"[^\w\s-]", "", h)
    return re.sub(r"\s", "-", h)

def headings(text):
    text = FENCE_RE.sub("", text)
    return {slug(m.group(2)) for m in re.finditer(r"^(#{1,6})\s+(.*?)\s*$", text, re.M)}

def main():
    print(f"Validating: {ROOT.name} (static checks only)\n")

    # 1. required files and directories
    missing = [f for f in REQUIRED_FILES if not (ROOT / f).is_file()]
    missing += [d + "/" for d in REQUIRED_DIRS if not (ROOT / d).is_dir()]
    record("required files and directories exist", not missing, ", ".join(missing))

    # 2. expected modules exist and are not stubs
    absent, stubs = [], []
    for d, names in EXPECTED_MODULES.items():
        for n in names:
            p = ROOT / d / f"{n}.md"
            if not p.is_file():
                absent.append(f"{d}/{n}.md")
            elif d != "tests" and len(read(p).splitlines()) < MIN_MODULE_LINES:
                stubs.append(f"{d}/{n}.md")
    record("all expected modules exist", not absent, ", ".join(absent))
    record(f"no stub modules (< {MIN_MODULE_LINES} lines)", not stubs, ", ".join(stubs))

    # 3. hygiene: junk, names, encoding, absolute paths, placeholders
    junk, badnames, badenc, abspaths, placeholders = [], [], [], [], []
    files = [p for p in ROOT.rglob("*") if p.is_file()]
    for p in ROOT.rglob("*"):
        if any(part in JUNK for part in p.relative_to(ROOT).parts):
            junk.append(str(p.relative_to(ROOT)))
    for p in files:
        rel = str(p.relative_to(ROOT))
        if not re.fullmatch(r"[A-Za-z0-9._/-]+", rel) or " " in rel:
            badnames.append(rel)
        if p.suffix in (".md", ".py") or p.name == "LICENSE":
            try:
                text = read(p)
            except UnicodeDecodeError:
                badenc.append(rel)
                continue
            if p.name != "validate_package.py":
                if ABS_PATH_RE.search(text):
                    abspaths.append(rel)
                if PLACEHOLDER_RE.search(text):
                    placeholders.append(rel)
    record("no junk files or folders", not junk, ", ".join(junk))
    record("GitHub-safe ASCII filenames", not badnames, ", ".join(badnames))
    record("all text files are UTF-8", not badenc, ", ".join(badenc))
    record("no local absolute paths in docs", not abspaths, ", ".join(abspaths))
    record("no unfinished-work placeholder markers", not placeholders, ", ".join(placeholders))

    # 4. SKILL.md frontmatter and size
    skill = ROOT / "SKILL.md"
    if skill.is_file():
        text = read(skill)
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        fm = m.group(1) if m else ""
        name = re.search(r"^name:\s*(.+)$", fm, re.M)
        desc = re.search(r"^description:\s*(.+)$", fm, re.M)
        ok = bool(m and name and desc)
        record("SKILL.md has frontmatter with name and description", ok)
        if ok:
            n, dsc = name.group(1).strip(), desc.group(1).strip()
            record("name is valid (lowercase, digits, hyphens, <= 64)",
                   bool(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", n)) and len(n) <= 64, n)
            record("description is single-line and <= 1024 chars", 0 < len(dsc) <= 1024, f"{len(dsc)} chars")
            if ROOT.name == n:
                record("directory name matches skill name", True)
            else:
                print(f"  NOTE: folder is '{ROOT.name}', skill name is '{n}'. When installing, "
                      f"the destination folder must be named '{n}'.\n")
            comp = re.search(r"^compatibility:\s*(.+)$", fm, re.M)
            record("compatibility (if present) <= 500 chars", not comp or len(comp.group(1)) <= 500)
        record("SKILL.md under 500 lines", len(text.splitlines()) < 500, f"{len(text.splitlines())} lines")

    # 5. internal links (files and anchors) and reachability
    broken, graph = [], defaultdict(set)
    md_files = [p for p in ROOT.rglob("*.md")]
    for p in md_files:
        text = FENCE_RE.sub("", read(p))
        targets = [t for _, t in LINK_RE.findall(text)] + [t for _, t in IMG_RE.findall(text)] \
                  + HTML_IMG_RE.findall(text)
        for t in targets:
            if re.match(r"^(https?:|mailto:)", t):
                continue
            path_part, _, anchor = t.partition("#")
            dest = p if path_part == "" else (p.parent / path_part).resolve()
            if not dest.exists():
                broken.append(f"{p.relative_to(ROOT)} -> {t}")
                continue
            if dest.is_file() and dest.suffix == ".md":
                graph[p.resolve()].add(dest)
                if anchor and slug(anchor) not in headings(read(dest)) and anchor not in headings(read(dest)):
                    broken.append(f"{p.relative_to(ROOT)} -> {t} (anchor not found)")
            elif dest.is_file():
                graph[p.resolve()].add(dest)
    record("all relative links and anchors resolve", not broken, "; ".join(broken[:10]))

    seen, stack = set(), [(ROOT / "SKILL.md").resolve(), (ROOT / "README.md").resolve()]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(graph.get(cur, ()))
    orphans = [str(p.relative_to(ROOT)) for p in md_files if p.resolve() not in seen]
    record("every Markdown file is reachable from SKILL.md or README.md", not orphans, ", ".join(orphans))
    image_ok = (ROOT / "assets/caliper.jpeg").resolve() in seen
    record("README references assets/caliper.jpeg", image_ok)

    # 6. duplicate long lines across files (excluding tables, headings, fences, links index)
    seen_lines, dupes = {}, []
    for p in md_files:
        for line in FENCE_RE.sub("", read(p)).splitlines():
            s = line.strip()
            if len(s) >= 90 and not s.startswith(("|", "#", "- **", ">")):
                if s in seen_lines and seen_lines[s] != p:
                    dupes.append(f"{seen_lines[s].relative_to(ROOT)} == {p.relative_to(ROOT)}")
                seen_lines.setdefault(s, p)
    record("no long duplicated lines across files", not dupes, "; ".join(dupes[:5]))

    # 7. terminology consistency
    readme = read(ROOT / "README.md") if (ROOT / "README.md").is_file() else ""
    record("README names the project (Caliper) and skill (Performance Engineer)",
           "Caliper" in readme and "Performance Engineer" in readme)
    tier_files = ["SKILL.md", "core/risk-classification.md"]
    record("tier names GREEN/AMBER/RED defined in router and risk module",
           all(all(t in read(ROOT / f) for t in ("GREEN", "AMBER", "RED")) for f in tier_files if (ROOT / f).is_file()))

    # 8. scenario instruction coverage (static)
    scen_results = {}
    for sid, (sname, reqs) in SCENARIOS.items():
        failures = []
        for f, phrase in reqs:
            p = ROOT / f
            if not p.is_file() or phrase.lower() not in read(p).lower():
                failures.append(f"{f}: '{phrase}'")
        scen_results[sid] = failures
        record(f"scenario {sid} ({sname}): required instructions present", not failures, "; ".join(failures))

    # report
    width = max(len(n) for n, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name.ljust(width)}" + (f"  [{detail}]" if detail and (not ok or 'chars' in detail or 'lines' in detail) else ""))
        failed += (not ok)
    total = len(results)
    print(f"\n{total - failed}/{total} checks passed. "
          f"Markdown files: {len(md_files)}; total files: {len(files)}.")
    print("Reminder: this is static validation. No coding agent was run.")
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
