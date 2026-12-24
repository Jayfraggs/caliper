"""Deterministic static proof site generator (X12, stdlib only).

Generates mobile-friendly, accessible, zero-JS, zero-external-resource HTML
pages strictly from committed proof datasets under `docs/proof/data/`.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

CSS = """
:root { --bg: #0f172a; --card: #1e293b; --text: #f1f5f9; --muted: #94a3b8;
        --green: #22c55e; --red: #ef4444; --amber: #f59e0b; --accent: #38bdf8; }
* { box-sizing: border-box; }
body { margin: 0; font-family: system-ui, -apple-system, sans-serif;
       background: var(--bg); color: var(--text); line-height: 1.5; }
header, main, footer { max-width: 1080px; margin: 0 auto; padding: 1rem; }
nav { display: flex; flex-wrap: wrap; gap: 0.5rem; margin-top: 0.5rem; }
nav a { color: var(--accent); text-decoration: none; font-size: 0.9rem;
        padding: 0.25rem 0.5rem; border: 1px solid #334155; border-radius: 6px; }
nav a:hover { background: var(--card); }
.banner { background: #7f1d1d; color: #fecaca; padding: 0.75rem 1rem;
          text-align: center; font-weight: 700; letter-spacing: 0.03em; }
.grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 0.75rem; }
.card { background: var(--card); border-radius: 10px; padding: 1rem; margin: 0.75rem 0; }
.kpi { font-size: 1.8rem; font-weight: 700; }
.ok { color: var(--green); } .bad { color: var(--red); } .warn { color: var(--amber); }
table { width: 100%; border-collapse: collapse; font-size: 0.9rem;
        overflow-x: auto; display: block; }
th, td { text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid #334155; }
th { color: var(--muted); }
code { background: #0b1220; padding: 0.1rem 0.35rem; border-radius: 4px; font-size: 0.85rem; }
footer { color: var(--muted); font-size: 0.85rem; border-top: 1px solid #334155; margin-top: 2rem; }
"""

PAGES = [
    ("index.html", "Home"),
    ("matrix.html", "Matrix"),
    ("requirements.html", "Requirements"),
    ("before-after.html", "Before / After"),
    ("showcase.html", "Showcase"),
    ("statistics.html", "Statistics"),
    ("robustness.html", "Robustness"),
    ("platform.html", "Platform"),
    ("canary.html", "Canaries"),
    ("methodology.html", "Methodology & Limits"),
    ("reproduce.html", "Reproduce"),
    ("provenance.html", "Provenance"),
]


def _page(title: str, body: str, *, preview: bool, footer_hash: str) -> str:
    banner = (
        '<div class="banner" role="alert">PREVIEW: gate not passed — not published</div>'
        if preview
        else ""
    )
    nav_links = "".join(f'<a href="{href}">{html.escape(label)}</a>' for href, label in PAGES)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)} — Caliper Proof Site</title>\n"
        f"<style>{CSS}</style>\n</head>\n<body>\n{banner}\n"
        f"<header><h1>Caliper Proof Site</h1><nav aria-label='Main'>{nav_links}</nav></header>\n"
        f"<main>{body}</main>\n"
        f"<footer>Generated from dataset <code>{html.escape(footer_hash)}</code> "
        "by <code>proof/site/build.py</code>.</footer>\n"
        "</body>\n</html>\n"
    )


def _svg_bar(label: str, passed: int, total: int) -> str:
    pct = (passed / total * 100.0) if total else 0.0
    width = round(pct * 2.4, 1)
    color = "#22c55e" if passed == total else ("#f59e0b" if pct >= 80 else "#ef4444")
    return (
        f'<div style="margin:0.4rem 0">'
        f"<div>{html.escape(label)}: {passed}/{total} ({pct:.1f}%)</div>"
        f'<svg width="240" height="14" role="img" aria-label="{html.escape(label)} {pct:.1f}%">'
        f'<rect width="240" height="14" rx="4" fill="#334155"/>'
        f'<rect width="{width}" height="14" rx="4" fill="{color}"/>'
        f"</svg></div>"
    )


def build_site(
    *,
    before_dir: Path,
    after_dir: Path,
    comparison_path: Path,
    out_dir: Path,
    preview: bool = True,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    after_run = after_dir / "run-1" if (after_dir / "run-1").is_dir() else after_dir
    before_ds = json.loads((before_dir / "dataset.json").read_text(encoding="utf-8"))
    after_ds = json.loads((after_run / "dataset.json").read_text(encoding="utf-8"))
    comp = (
        json.loads(comparison_path.read_text(encoding="utf-8")) if comparison_path.is_file() else {}
    )
    manifest = json.loads((after_run / "manifest.json").read_text(encoding="utf-8"))
    ds_hash = str(manifest.get("files", {}).get("dataset.json", "unknown"))[:12]

    recs: list[dict[str, Any]] = after_ds.get("records", [])
    by_area: dict[str, Counter[str]] = defaultdict(Counter)
    by_os: dict[str, Counter[str]] = defaultdict(Counter)
    by_req: dict[str, Counter[str]] = defaultdict(Counter)
    for r in recs:
        st = str(r.get("status", "unknown"))
        by_area[str(r.get("area", "other"))][st] += 1
        by_os[str(r.get("os", "unknown"))][st] += 1
        for req in r.get("requirements") or []:
            by_req[str(req)][st] += 1

    total_pass = sum(1 for r in recs if r.get("status") == "pass")
    total_fail = sum(1 for r in recs if r.get("status") in ("fail", "error"))
    prod_sha = str(recs[0].get("product_sha", ""))[:7] if recs else "unknown"
    suite_sha = str(recs[0].get("suite_sha", ""))[:7] if recs else "unknown"

    r2g = comp.get("red_to_green_count", 0)
    g2r = comp.get("green_to_red_count", 0)
    written: list[Path] = []

    def _write(fname: str, title: str, body: str) -> None:
        p = out_dir / fname
        p.write_text(_page(title, body, preview=preview, footer_hash=ds_hash), encoding="utf-8")
        written.append(p)

    # 1. Home
    area_bars = "".join(
        _svg_bar(area, c["pass"], c["pass"] + c["fail"] + c["error"])
        for area, c in sorted(by_area.items())
    )
    _write(
        "index.html",
        "Home",
        f'<section class="grid">'
        f'<div class="card"><div class="kpi ok">{total_pass}</div>Passing records</div>'
        f'<div class="card"><div class="kpi bad">{total_fail}</div>Failing records</div>'
        f'<div class="card"><div class="kpi ok">+{r2g}</div>Red &rarr; Green flips</div>'
        f'<div class="card"><div class="kpi">{g2r}</div>Green &rarr; Red flips</div>'
        f"</section>"
        f'<section class="card"><h2>What this proves (and does not)</h2>'
        f"<p>Product <code>{html.escape(prod_sha)}</code> tested against frozen suite "
        f"<code>{html.escape(suite_sha)}</code> on Ubuntu, macOS, and Windows "
        f"GitHub-hosted runners. This verifies CLI behavior, storage integrity, "
        f"cross-OS portability, and bug fixes against real language fixtures. "
        f"It does <strong>not</strong> prove production load behavior, "
        f"real external coding-agent transcripts, Windows ARM, or GPU workloads.</p>"
        f"{area_bars}</section>",
    )

    # 2. Matrix
    rows = "".join(
        f"<tr><td>{html.escape(os_name)}</td><td>{c['pass']}</td>"
        f"<td>{c['fail'] + c['error']}</td><td>{c['expected-unsupported']}</td>"
        f"<td>{c['not-applicable']}</td></tr>"
        for os_name, c in sorted(by_os.items())
    )
    _write(
        "matrix.html",
        "Matrix",
        '<section class="card"><h2>Results by OS</h2>'
        "<table><thead><tr><th>OS</th><th>Pass</th><th>Fail/Error</th>"
        "<th>Expected-Unsupported</th><th>N/A</th></tr></thead>"
        f"<tbody>{rows}</tbody></table></section>",
    )

    # 3. Requirements
    req_rows = "".join(
        f"<tr><td><code>{html.escape(req)}</code></td><td>{c['pass']}</td>"
        f"<td>{c['fail'] + c['error']}</td></tr>"
        for req, c in sorted(by_req.items())
    )
    _write(
        "requirements.html",
        "Requirements",
        '<section class="card"><h2>Requirements Coverage</h2>'
        "<table><thead><tr><th>Requirement</th><th>Pass</th><th>Fail/Error</th></tr></thead>"
        f"<tbody>{req_rows}</tbody></table></section>",
    )

    # 4. Before / After
    cnt_rows = "".join(
        f"<tr><td><code>{html.escape(k)}</code></td><td>{v}</td></tr>"
        for k, v in sorted(comp.get("counts", {}).items())
    )
    _write(
        "before-after.html",
        "Before / After",
        '<section class="card"><h2>Mechanical BEFORE vs AFTER</h2>'
        f"<p>BEFORE: <code>{len(before_ds.get('records', []))}</code> records | "
        f"AFTER: <code>{len(recs)}</code> records | Suite SHA identical: "
        f"<code>{comp.get('suite_sha_identical', False)}</code></p>"
        "<table><thead><tr><th>Transition</th><th>Count</th></tr></thead>"
        f"<tbody>{cnt_rows}</tbody></table></section>",
    )

    # 5. Showcase
    _write(
        "showcase.html",
        "Showcase",
        '<section class="card"><h2>End-to-End Showcase</h2>'
        "<p>Dedicated showcase artifact capture across all 8 languages &times; 3 OSes is "
        "<strong>pending</strong> (timings from shared runners). See <code>docs/proof/</code> "
        "for raw scenario outputs.</p></section>",
    )

    # 6. Statistics
    st = by_area.get("stats", Counter())
    _write(
        "statistics.html",
        "Statistics",
        '<section class="card"><h2>Statistical Validation</h2>'
        f"<p>Pre-registered criteria file committed before pilot execution. "
        f"Current stats area: <strong>{st['pass']}</strong> pass / "
        f"<strong>{st['fail'] + st['error']}</strong> fail.</p></section>",
    )

    # 7. Robustness
    ch = by_area.get("chaos", Counter())
    _write(
        "robustness.html",
        "Robustness",
        '<section class="card"><h2>Chaos, Sabotage & Portability</h2>'
        f"<p>Chaos area: <strong>{ch['pass']}</strong> pass / "
        f"<strong>{ch['fail'] + ch['error']}</strong> fail.</p>"
        "<p>Sabotage and cross-OS portability results are archived under "
        "<code>docs/progress/reports/</code>.</p></section>",
    )

    # 8. Platform
    pl = by_area.get("platform", Counter())
    _write(
        "platform.html",
        "Platform & Install",
        '<section class="card"><h2>Platform & Install</h2>'
        f"<p>Platform area: <strong>{pl['pass']}</strong> pass / "
        f"<strong>{pl['fail'] + pl['error']}</strong> fail.</p></section>",
    )

    # 9. Canary
    ca = by_area.get("canary", Counter())
    co = by_area.get("corpus", Counter())
    _write(
        "canary.html",
        "Drift Canaries",
        '<section class="card"><h2>Drift Canaries (Informational)</h2>'
        f"<p>Canary: <strong>{ca['pass']}</strong> pass | "
        f"Corpus: <strong>{co['pass']}</strong> pass.</p></section>",
    )

    # 10. Methodology & Limits (Rule 13 honesty page)
    _write(
        "methodology.html",
        "Methodology & Limits",
        '<section class="card"><h2>Methodology &amp; Honest Limits</h2>'
        "<ul>"
        "<li>Shared GitHub-hosted runners exhibit CPU jitter; "
        "timing results reflect CI conditions.</li>"
        "<li><strong>Not proven:</strong> live external coding-agent sessions, "
        "Windows ARM hardware, GPU workloads, long-term production use, and "
        "<code>not-implemented</code> features.</li>"
        "<li><code>expected-unsupported</code> indicates a platform/tool "
        "constraint verified to degrade gracefully.</li>"
        "<li><code>not-applicable</code> indicates a test scoped outside "
        "that cell's OS or language.</li>"
        "</ul></section>",
    )

    # 11. Reproduce
    _write(
        "reproduce.html",
        "Reproduce",
        '<section class="card"><h2>Reproduce &amp; Verify</h2>'
        "<pre><code>gh workflow run proof-matrix.yml -f product_ref=proof/x10 "
        "-f suite_ref=proof/suite-frozen -f dataset_label=after-1</code></pre>"
        "<p>Verify SHA-256 hashes against <code>manifest.json</code> inside "
        "every committed dataset directory.</p></section>",
    )

    # 12. Provenance
    before_url = html.escape(str(comp.get("before_run_url", "")))
    after_url = html.escape(str(comp.get("after_run_url", "")))
    _write(
        "provenance.html",
        "Provenance",
        '<section class="card"><h2>Provenance</h2>'
        f"<ul><li>Product SHA: <code>{html.escape(prod_sha)}</code></li>"
        f"<li>Suite SHA: <code>{html.escape(suite_sha)}</code></li>"
        f"<li>AFTER dataset hash: <code>{html.escape(ds_hash)}</code></li>"
        f'<li>BEFORE run: <a href="{before_url}">GitHub Actions</a></li>'
        f'<li>AFTER run 1: <a href="{after_url}">GitHub Actions</a></li>'
        "</ul></section>",
    )

    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build static Caliper proof site.")
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    files = build_site(
        before_dir=args.before,
        after_dir=args.after,
        comparison_path=args.comparison,
        out_dir=args.out,
        preview=args.preview,
    )
    print(f"Built {len(files)} pages in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
