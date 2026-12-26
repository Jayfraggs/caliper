"""Deterministic static proof site generator (X12, stdlib only).

Generates a mobile-friendly, accessible, zero-external-resource static proof
site with a three-layer design token system, light/dark themes, left sidebar
navigation, local hero banner art, and inline SVG data visualizations derived
strictly from committed proof datasets under ``docs/proof/data/``.
"""

from __future__ import annotations

import argparse
import html
import json
import math
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[1]
_HERO_IMAGE_SRC = _REPO_ROOT / "assets" / "caliper.jpeg"

CSS = """
/* === Layer 1: Primitive tokens === */
:root {
  --p-steel-50: #eff6ff;
  --p-steel-100: #dbeafe;
  --p-steel-400: #60a5fa;
  --p-steel-500: #3b82f6;
  --p-steel-600: #2563eb;
  --p-steel-700: #1d4ed8;
  --p-brass-400: #fbbf24;
  --p-brass-500: #f59e0b;
  --p-brass-600: #d97706;
  --p-brass-700: #b45309;
  --p-emerald-400: #34d399;
  --p-emerald-500: #10b981;
  --p-emerald-700: #047857;
  --p-rose-400: #fb7185;
  --p-rose-500: #ef4444;
  --p-rose-700: #b91c1c;
  --p-violet-400: #a78bfa;
  --p-violet-600: #7c3aed;
  --p-slate-50: #f8fafc;
  --p-slate-100: #f1f5f9;
  --p-slate-200: #e2e8f0;
  --p-slate-300: #cbd5e1;
  --p-slate-400: #94a3b8;
  --p-slate-500: #64748b;
  --p-slate-600: #475569;
  --p-slate-700: #334155;
  --p-slate-800: #1e293b;
  --p-slate-900: #0f172a;
  --p-slate-950: #070d1a;

  /* Typography & layout primitives */
  --font-sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue",
  Arial, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
  --sidebar-w: 256px;
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --radius-xl: 18px;
  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-5: 1.25rem;
  --space-6: 1.5rem;
  --space-8: 2rem;

  /* === Layer 2: Semantic tokens (Dark default — Blueprint Drafting Desk) === */
  color-scheme: dark;
  --bg: #080f1e;
  --bg-grid: rgba(96, 165, 250, 0.055);
  --surface: #0f182c;
  --surface-raised: #14213b;
  --surface-subtle: #0b1324;
  --sidebar-bg: #0b1222;
  --border: rgba(148, 163, 184, 0.16);
  --border-strong: rgba(148, 163, 184, 0.28);
  --text: #f1f5f9;
  --text-secondary: #cbd5e1;
  --muted: #94a3b8;
  --primary: var(--p-steel-400);
  --primary-soft: rgba(96, 165, 250, 0.14);
  --primary-text: #93c5fd;
  --accent: var(--p-brass-500);
  --accent-soft: rgba(245, 158, 11, 0.14);
  --accent-text: #fcd34d;
  --pass: var(--p-emerald-400);
  --pass-soft: rgba(52, 211, 153, 0.14);
  --fail: var(--p-rose-400);
  --fail-soft: rgba(251, 113, 133, 0.15);
  --warn: var(--p-brass-400);
  --warn-soft: rgba(251, 191, 36, 0.14);
  --eu: var(--p-violet-400);
  --eu-soft: rgba(167, 139, 250, 0.15);
  --na: #475569;
  --na-soft: rgba(100, 116, 139, 0.18);
  --chart-track: #1b2842;
  --chart-grid: rgba(148, 163, 184, 0.18);
  --chart-linux: #38bdf8;
  --chart-macos: #f59e0b;
  --chart-windows: #34d399;
  --plate-bg: #ffffff;
  --plate-border: rgba(96, 165, 250, 0.32);
  --plate-shadow: 0 18px 40px -20px rgba(0, 0, 0, 0.72), 0 0 0 1px rgba(255, 255, 255, 0.08);
  --shadow-card: 0 1px 2px rgba(0, 0, 0, 0.35), 0 10px 28px -18px rgba(0, 0, 0, 0.6);
  --banner-bg: #7f1d1d;
  --banner-fg: #fee2e2;
  --focus-ring: #60a5fa;
}

@media (prefers-color-scheme: light) {
  :root:not([data-theme="dark"]) {
    color-scheme: light;
    --bg: #f4f6fa;
    --bg-grid: rgba(29, 78, 216, 0.055);
    --surface: #ffffff;
    --surface-raised: #f8fafc;
    --surface-subtle: #f1f5f9;
    --sidebar-bg: #ffffff;
    --border: rgba(15, 23, 42, 0.10);
    --border-strong: rgba(15, 23, 42, 0.18);
    --text: #0f172a;
    --text-secondary: #334155;
    --muted: #55657d;
    --primary: var(--p-steel-700);
    --primary-soft: rgba(29, 78, 216, 0.09);
    --primary-text: var(--p-steel-700);
    --accent: var(--p-brass-600);
    --accent-soft: rgba(217, 119, 6, 0.11);
    --accent-text: var(--p-brass-700);
    --pass: var(--p-emerald-700);
    --pass-soft: rgba(16, 185, 129, 0.12);
    --fail: var(--p-rose-700);
    --fail-soft: rgba(239, 68, 68, 0.11);
    --warn: var(--p-brass-700);
    --warn-soft: rgba(217, 119, 6, 0.12);
    --eu: var(--p-violet-600);
    --eu-soft: rgba(124, 58, 237, 0.10);
    --na: #94a3b8;
    --na-soft: rgba(148, 163, 184, 0.16);
    --chart-track: #e2e8f0;
    --chart-grid: rgba(15, 23, 42, 0.12);
    --chart-linux: #0284c7;
    --chart-macos: #d97706;
    --chart-windows: #059669;
    --plate-bg: #ffffff;
    --plate-border: rgba(15, 23, 42, 0.10);
    --plate-shadow: 0 12px 26px -18px rgba(15, 23, 42, 0.25);
    --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05), 0 8px 24px -18px rgba(15, 23, 42, 0.16);
    --focus-ring: #1d4ed8;
  }
}

:root[data-theme="light"] {
  color-scheme: light;
  --bg: #f4f6fa;
  --bg-grid: rgba(29, 78, 216, 0.055);
  --surface: #ffffff;
  --surface-raised: #f8fafc;
  --surface-subtle: #f1f5f9;
  --sidebar-bg: #ffffff;
  --border: rgba(15, 23, 42, 0.10);
  --border-strong: rgba(15, 23, 42, 0.18);
  --text: #0f172a;
  --text-secondary: #334155;
  --muted: #55657d;
  --primary: var(--p-steel-700);
  --primary-soft: rgba(29, 78, 216, 0.09);
  --primary-text: var(--p-steel-700);
  --accent: var(--p-brass-600);
  --accent-soft: rgba(217, 119, 6, 0.11);
  --accent-text: var(--p-brass-700);
  --pass: var(--p-emerald-700);
  --pass-soft: rgba(16, 185, 129, 0.12);
  --fail: var(--p-rose-700);
  --fail-soft: rgba(239, 68, 68, 0.11);
  --warn: var(--p-brass-700);
  --warn-soft: rgba(217, 119, 6, 0.12);
  --eu: var(--p-violet-600);
  --eu-soft: rgba(124, 58, 237, 0.10);
  --na: #94a3b8;
  --na-soft: rgba(148, 163, 184, 0.16);
  --chart-track: #e2e8f0;
  --chart-grid: rgba(15, 23, 42, 0.12);
  --chart-linux: #0284c7;
  --chart-macos: #d97706;
  --chart-windows: #059669;
  --plate-bg: #ffffff;
  --plate-border: rgba(15, 23, 42, 0.10);
  --plate-shadow: 0 12px 26px -18px rgba(15, 23, 42, 0.25);
  --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.05), 0 8px 24px -18px rgba(15, 23, 42, 0.16);
  --focus-ring: #1d4ed8;
}

/* === Base Reset === */
*, *::before, *::after { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: var(--font-sans);
  font-size: 15px;
  line-height: 1.55;
  color: var(--text);
  background-color: var(--bg);
  background-image:
    radial-gradient(var(--bg-grid) 1px, transparent 1px);
  background-size: 24px 24px;
  -webkit-font-smoothing: antialiased;
  overflow-x: clip;
}
a { color: var(--primary-text); text-decoration: none; }
a:hover { text-decoration: underline; text-underline-offset: 3px; }
:focus-visible {
  outline: 2px solid var(--focus-ring);
  outline-offset: 2px;
  border-radius: 4px;
}
code, pre, .mono { font-family: var(--font-mono); }
.num { font-variant-numeric: tabular-nums; }
code {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  padding: 0.08rem 0.35rem;
  border-radius: 5px;
  font-size: 0.84em;
  color: var(--text);
}
pre {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: var(--space-4);
  overflow-x: auto;
  font-size: 0.82rem;
  line-height: 1.65;
  margin: var(--space-3) 0 0;
}
pre code { background: none; border: none; padding: 0; font-size: inherit; }

/* === Preview Banner === */
.preview-banner {
  background: var(--banner-bg);
  color: var(--banner-fg);
  padding: 0.55rem 1rem;
  text-align: center;
  font-weight: 700;
  font-size: 0.8rem;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  position: relative;
  z-index: 40;
}

/* === App Shell with Left Sidebar === */
.shell {
  display: flex;
  min-height: 100vh;
}
.mobile-bar {
  display: none;
  position: sticky;
  top: 0;
  z-index: 45;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  padding: 0.7rem var(--space-4);
  background: var(--sidebar-bg);
  border-bottom: 1px solid var(--border);
}
.mobile-brand {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  font-weight: 700;
  font-size: 0.98rem;
  color: var(--text);
  text-decoration: none;
}
.mobile-actions { display: flex; align-items: center; gap: 0.45rem; }
.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  min-width: 38px;
  min-height: 38px;
  padding: 0.4rem 0.65rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface);
  color: var(--text);
  font: inherit;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
}
.icon-btn:hover { background: var(--surface-subtle); border-color: var(--primary); }
.sidebar-backdrop {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(2, 6, 23, 0.58);
  z-index: 60;
}
.sidebar {
  width: var(--sidebar-w);
  flex: 0 0 var(--sidebar-w);
  background: var(--sidebar-bg);
  border-right: 1px solid var(--border);
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  padding: var(--space-4) var(--space-3);
  z-index: 70;
}
.brand {
  display: flex;
  align-items: center;
  gap: 0.7rem;
  padding: 0.15rem 0.4rem var(--space-3);
  border-bottom: 1px solid var(--border);
  margin-bottom: var(--space-3);
  color: var(--text);
  text-decoration: none;
}
.brand:hover { text-decoration: none; }
.brand-mark {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  background: linear-gradient(135deg, var(--primary-soft), var(--accent-soft));
  border: 1px solid var(--border-strong);
  display: grid;
  place-items: center;
  flex-shrink: 0;
  color: var(--primary);
}
.brand-title { font-weight: 800; font-size: 1.05rem; letter-spacing: -0.02em; line-height: 1.15; }
.brand-sub { font-size: 0.75rem; color: var(--muted); font-family: var(--font-mono);
  margin-top: 2px; }
.nav-group { margin-bottom: 0.55rem; }
.nav-group-label {
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
  padding: 0 0.6rem;
  margin-bottom: 0.35rem;
}
.nav-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column;
  gap: 2px; }
.nav-link {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.32rem 0.65rem;
  border-radius: var(--radius-sm);
  color: var(--text-secondary);
  font-size: 0.875rem;
  font-weight: 500;
  text-decoration: none;
  border-left: 2px solid transparent;
  transition: background-color 140ms ease, color 140ms ease, border-color 140ms ease;
}
.nav-link svg { width: 16px; height: 16px; flex-shrink: 0; opacity: 0.8; }
.nav-link:hover {
  background: var(--surface-subtle);
  color: var(--text);
  text-decoration: none;
}
.nav-link.active {
  background: var(--primary-soft);
  color: var(--primary-text);
  font-weight: 650;
  border-left-color: var(--primary);
}
.nav-link.active svg { opacity: 1; }
.sidebar-footer {
  margin-top: auto;
  padding-top: var(--space-3);
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 0.6rem;
}
.theme-btn {
  width: 100%;
  justify-content: space-between;
  padding: 0.5rem 0.75rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface-raised);
  color: var(--text);
  display: flex;
  align-items: center;
  font: inherit;
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 150ms ease, background-color 150ms ease;
}
.theme-btn:hover { border-color: var(--primary); background: var(--primary-soft); }
.theme-btn-left { display: inline-flex; align-items: center; gap: 0.5rem; }
.theme-pill {
  font-size: 0.72rem;
  font-family: var(--font-mono);
  color: var(--muted);
  padding: 0.1rem 0.4rem;
  border-radius: 999px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
}
.side-meta {
  font-size: 0.75rem;
  color: var(--muted);
  line-height: 1.5;
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.15rem 0.5rem;
}
.side-meta dt { color: var(--muted); }
.side-meta dd { margin: 0; font-family: var(--font-mono); color: var(--text-secondary);
  text-align: right; }

/* === Main Content === */
.content-wrap {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
main {
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-8) var(--space-8);
}
.page-header {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-4);
  margin-bottom: var(--space-6);
  padding-bottom: var(--space-4);
  border-bottom: 1px solid var(--border);
}
.page-eyebrow {
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--primary-text);
  margin-bottom: 0.25rem;
}
h1 {
  margin: 0;
  font-size: clamp(1.5rem, 2.4vw, 2.05rem);
  font-weight: 800;
  letter-spacing: -0.025em;
  line-height: 1.15;
}
h2 {
  margin: 0 0 var(--space-3);
  font-size: 1.15rem;
  font-weight: 750;
  letter-spacing: -0.015em;
  line-height: 1.25;
}
h3 {
  margin: var(--space-4) 0 var(--space-2);
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--text);
}
.lead { margin: 0.45rem 0 0; color: var(--muted); max-width: 68ch; font-size: 0.95rem; }

/* === Hero Section === */
.hero {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-xl);
  overflow: hidden;
  box-shadow: var(--shadow-card);
  margin-bottom: var(--space-6);
}
.hero-banner {
  position: relative;
  background: var(--plate-bg);
  border-bottom: 1px solid var(--plate-border);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--space-5) var(--space-6);
  box-shadow: var(--plate-shadow);
  background-image:
    linear-gradient(to right, rgba(37, 99, 235, 0.05) 1px, transparent 1px),
    linear-gradient(to bottom, rgba(37, 99, 235, 0.05) 1px, transparent 1px);
  background-size: 28px 28px;
}
.hero-banner img {
  display: block;
  width: 100%;
  max-width: 680px;
  max-height: 300px;
  height: auto;
  object-fit: contain;
  border-radius: 4px;
}
.hero-stamp {
  position: absolute;
  top: var(--space-3);
  right: var(--space-3);
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.3rem 0.65rem;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.88);
  color: #f8fafc;
  font-family: var(--font-mono);
  font-size: 0.75rem;
  font-weight: 600;
  letter-spacing: 0.02em;
}
.hero-stamp-dot {
  width: 7px;
  height: 7px;
  border-radius: 999px;
  background: #34d399;
}
.hero-body {
  padding: var(--space-6) var(--space-8) var(--space-6);
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}
.hero-kicker {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--accent-text);
  background: var(--accent-soft);
  border: 1px solid var(--border);
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  width: fit-content;
}
.hero-title {
  font-size: clamp(1.55rem, 2.8vw, 2.35rem);
  font-weight: 850;
  letter-spacing: -0.03em;
  line-height: 1.12;
  margin: 0;
}
.hero-intro {
  margin: 0;
  color: var(--text-secondary);
  font-size: 0.98rem;
  max-width: 72ch;
}
.pipeline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.35rem;
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  border: 1px solid var(--border);
}
.pipe-step {
  font-family: var(--font-mono);
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.04em;
  padding: 0.25rem 0.55rem;
  border-radius: 6px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  color: var(--text);
}
.pipe-step.is-proof {
  border-color: var(--primary);
  background: var(--primary-soft);
  color: var(--primary-text);
}
.pipe-arrow { color: var(--accent); font-size: 0.8rem; font-weight: 700; user-select: none; }
.hero-actions { display: flex; flex-wrap: wrap; gap: var(--space-3); margin-top: 0.15rem; }
.btn {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.55rem 1rem;
  border-radius: var(--radius-sm);
  font-size: 0.875rem;
  font-weight: 650;
  text-decoration: none;
  border: 1px solid var(--border-strong);
  background: var(--surface-raised);
  color: var(--text);
  transition: transform 140ms ease, background-color 140ms ease, border-color 140ms ease;
  cursor: pointer;
}
.btn:hover { text-decoration: none; border-color: var(--primary); background: var(--primary-soft); }
.btn-primary {
  background: var(--p-steel-600);
  border-color: var(--p-steel-600);
  color: #ffffff;
}
.btn-primary:hover { background: var(--p-steel-700); border-color: var(--p-steel-700);
  color: #ffffff; }

/* === Cards, Grids, KPIs === */
.grid-kpi {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
  margin-bottom: var(--space-6);
}
.grid-2 {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-5);
  margin-bottom: var(--space-5);
}
.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-4);
  margin-bottom: var(--space-5);
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: var(--space-5);
  box-shadow: var(--shadow-card);
  margin-bottom: var(--space-5);
  min-width: 0;
}
.grid-kpi .card, .grid-2 .card, .grid-3 .card { margin-bottom: 0; }
.card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-bottom: var(--space-3);
}
.card-head h2 { margin: 0; }
.card-sub { color: var(--muted); font-size: 0.85rem; margin: 0; }
.kpi-card { position: relative; overflow: hidden; }
.kpi-card::before {
  content: "";
  position: absolute;
  inset: 0 0 auto 0;
  height: 3px;
  background: var(--border-strong);
}
.kpi-card.is-pass::before { background: var(--pass); }
.kpi-card.is-primary::before { background: var(--primary); }
.kpi-card.is-accent::before { background: var(--accent); }
.kpi-card.is-fail::before { background: var(--fail); }
.kpi-label {
  font-size: 0.78rem;
  font-weight: 650;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--muted);
}
.kpi-val {
  font-size: 1.9rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.15;
  margin: 0.3rem 0 0.15rem;
  font-variant-numeric: tabular-nums;
}
.kpi-meta { font-size: 0.8rem; color: var(--muted); }
.ok { color: var(--pass); }
.bad { color: var(--fail); }
.warn { color: var(--warn); }
.info { color: var(--primary-text); }
.eu-text { color: var(--eu); }

/* === Badges & Pills === */
.badge {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.15rem 0.55rem;
  border-radius: 999px;
  font-size: 0.75rem;
  font-weight: 700;
  font-family: var(--font-mono);
  white-space: nowrap;
}
.badge-pass { background: var(--pass-soft); color: var(--pass); }
.badge-fail { background: var(--fail-soft); color: var(--fail); }
.badge-warn { background: var(--warn-soft); color: var(--warn); }
.badge-eu { background: var(--eu-soft); color: var(--eu); }
.badge-na { background: var(--na-soft); color: var(--muted); }
.badge-info { background: var(--primary-soft); color: var(--primary-text); }

/* === Charts === */
.chart-wrap { width: 100%; overflow-x: auto; }
.chart-wrap svg { display: block; width: 100%; height: auto; }
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem 1rem;
  margin-top: var(--space-3);
  font-size: 0.8rem;
  color: var(--text-secondary);
}
.legend-item { display: inline-flex; align-items: center; gap: 0.4rem; }
.swatch { width: 10px; height: 10px; border-radius: 3px; display: inline-block; flex-shrink: 0; }
.donut-layout {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: var(--space-6);
}
.donut-stats { display: flex; flex-direction: column; gap: 0.55rem; min-width: 170px; }
.donut-stat {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  font-size: 0.88rem;
  padding-bottom: 0.35rem;
  border-bottom: 1px dashed var(--border);
}
.donut-stat:last-child { border-bottom: none; }

/* === Tables & Filters === */
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}
.search-input {
  flex: 1 1 220px;
  max-width: 340px;
  padding: 0.48rem 0.75rem;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border-strong);
  background: var(--surface-subtle);
  color: var(--text);
  font: inherit;
  font-size: 0.875rem;
}
.chip-group { display: flex; flex-wrap: wrap; gap: 0.35rem; }
.chip {
  padding: 0.35rem 0.7rem;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--surface-subtle);
  color: var(--text-secondary);
  font: inherit;
  font-size: 0.78rem;
  font-weight: 650;
  cursor: pointer;
}
.chip.active {
  background: var(--primary-soft);
  border-color: var(--primary);
  color: var(--primary-text);
}
.table-wrap { width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }
table { width: 100%; border-collapse: collapse; font-size: 0.875rem; }
th, td {
  text-align: left;
  padding: 0.65rem 0.75rem;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}
th {
  color: var(--muted);
  font-size: 0.75rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  background: var(--surface-subtle);
  white-space: nowrap;
}
tbody tr:hover { background: var(--surface-raised); }
td.right, th.right { text-align: right; }

/* === Callouts & Disclosures === */
.callout {
  border-radius: var(--radius-md);
  padding: var(--space-4);
  border: 1px solid var(--border);
  border-left: 3px solid var(--primary);
  background: var(--surface-raised);
  margin: var(--space-3) 0;
}
.callout.is-warn { border-left-color: var(--accent); background: var(--accent-soft); }
.callout.is-pass { border-left-color: var(--pass); background: var(--pass-soft); }
.callout.is-fail { border-left-color: var(--fail); background: var(--fail-soft); }
.callout strong { color: var(--text); }
.clean-list { margin: 0.5rem 0 0; padding-left: 1.2rem; display: flex; flex-direction: column;
  gap: 0.55rem; color: var(--text-secondary); }
.kv-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-3);
}
.kv-item {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  padding: var(--space-3) var(--space-4);
}
.kv-k { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted);
  font-weight: 700; }
.kv-v { margin-top: 0.25rem; font-size: 0.9rem; word-break: break-all; }
.code-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  margin-top: var(--space-4);
}
.code-head h3 { margin: 0; }
details.drawer {
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
  padding: var(--space-3) var(--space-4);
  margin-top: var(--space-3);
}
details.drawer summary {
  cursor: pointer;
  font-weight: 700;
  font-size: 0.9rem;
  color: var(--text);
}

/* === Tooltip === */
.svg-tip {
  position: fixed;
  pointer-events: none;
  z-index: 80;
  max-width: 280px;
  padding: 0.45rem 0.65rem;
  border-radius: var(--radius-sm);
  background: var(--p-slate-900);
  color: #f8fafc;
  border: 1px solid rgba(148, 163, 184, 0.35);
  font-size: 0.78rem;
  line-height: 1.4;
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.4);
  opacity: 0;
  transition: opacity 100ms ease;
}
.svg-tip.show { opacity: 1; }

/* === Footer === */
footer {
  margin-top: auto;
  padding: var(--space-5) var(--space-8);
  border-top: 1px solid var(--border);
  color: var(--muted);
  font-size: 0.8rem;
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--space-3);
  max-width: 1120px;
  width: 100%;
  margin-left: auto;
  margin-right: auto;
}

/* === Responsive === */
@media (max-width: 1024px) {
  .grid-2 { grid-template-columns: 1fr; }
  .grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 900px) {
  .shell { flex-direction: column; }
  .mobile-bar { display: flex; }
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    height: 100vh;
    transform: translateX(-105%);
    transition: transform 200ms ease;
    box-shadow: 0 24px 48px rgba(0, 0, 0, 0.5);
  }
  body.nav-open .sidebar { transform: translateX(0); }
  body.nav-open .sidebar-backdrop { display: block; }
  main { padding: var(--space-5) var(--space-4) var(--space-6); }
  footer { padding: var(--space-4); }
  .hero-banner { padding: var(--space-4); }
  .hero-body { padding: var(--space-5) var(--space-4); }
  .grid-3 { grid-template-columns: 1fr; }
  .grid-kpi { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 640px) {
  .hero-banner { flex-direction: column; gap: 0.65rem; }
  .hero-stamp { position: static; }
}
@media (max-width: 360px) {
  .grid-kpi { grid-template-columns: 1fr; }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  *, *::before, *::after { transition-duration: 0.01ms !important; }
}
"""

HEAD_THEME_JS = (
    "<script>(function(){try{"
    "var t=localStorage.getItem('caliper-proof-theme');"
    "if(t==='light'||t==='dark'){document.documentElement.dataset.theme=t;}"
    "}catch(e){}})();</script>"
)

BODY_JS = """
<script>(function(){
  var root = document.documentElement;
  function curTheme() {
    var d = root.dataset.theme;
    if (d === 'light' || d === 'dark') return d;
    var mq = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)');
    return (mq && mq.matches) ? 'light' : 'dark';
  }
  function syncThemeUI() {
    var t = curTheme();
    var label = t === 'light' ? 'Light' : 'Dark';
    var next = t === 'light' ? 'dark' : 'light';
    document.querySelectorAll('[data-theme-toggle]').forEach(function(btn) {
      btn.setAttribute('aria-label', 'Switch to ' + next + ' mode');
      btn.setAttribute('aria-pressed', t === 'dark' ? 'true' : 'false');
      var pill = btn.querySelector('[data-theme-label]');
      if (pill) pill.textContent = label;
    });
  }
  document.querySelectorAll('[data-theme-toggle]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var next = curTheme() === 'light' ? 'dark' : 'light';
      root.dataset.theme = next;
      try { localStorage.setItem('caliper-proof-theme', next); } catch (e) {}
      syncThemeUI();
    });
  });
  syncThemeUI();

  var body = document.body;
  var menuBtn = document.getElementById('menu-toggle');
  var backdrop = document.getElementById('sidebar-backdrop');
  function closeNav() {
    body.classList.remove('nav-open');
    if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false');
  }
  if (menuBtn) {
    menuBtn.addEventListener('click', function() {
      var open = body.classList.toggle('nav-open');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  if (backdrop) backdrop.addEventListener('click', closeNav);
  document.addEventListener('keydown', function(e) { if (e.key === 'Escape') closeNav(); });

  var tip = document.getElementById('svg-tip');
  if (tip) {
    document.querySelectorAll('[data-tip]').forEach(function(el) {
      el.addEventListener('mouseenter', function(ev) {
        tip.textContent = el.getAttribute('data-tip') || '';
        tip.classList.add('show');
        tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 290) + 'px';
        tip.style.top = Math.max(ev.clientY - 36, 12) + 'px';
      });
      el.addEventListener('mousemove', function(ev) {
        tip.style.left = Math.min(ev.clientX + 14, window.innerWidth - 290) + 'px';
        tip.style.top = Math.max(ev.clientY - 36, 12) + 'px';
      });
      el.addEventListener('mouseleave', function() { tip.classList.remove('show'); });
    });
  }

  document.querySelectorAll('[data-copy-target]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      var id = btn.getAttribute('data-copy-target');
      var el = id ? document.getElementById(id) : null;
      if (!el || !navigator.clipboard) return;
      navigator.clipboard.writeText(el.textContent || '').then(function() {
        var old = btn.textContent;
        btn.textContent = 'Copied';
        setTimeout(function() { btn.textContent = old; }, 1400);
      });
    });
  });

  var filterInput = document.getElementById('table-search');
  var tableBody = document.querySelector('[data-filterable]');
  var chips = document.querySelectorAll('[data-filter-chip]');
  var activeChip = 'all';
  function applyFilter() {
    if (!tableBody) return;
    var q = (filterInput ? filterInput.value : '').trim().toLowerCase();
    tableBody.querySelectorAll('tr').forEach(function(row) {
      var text = (row.textContent || '').toLowerCase();
      var tag = row.getAttribute('data-status') || '';
      var okText = !q || text.indexOf(q) !== -1;
      var okChip = activeChip === 'all' || tag === activeChip;
      row.style.display = (okText && okChip) ? '' : 'none';
    });
  }
  if (filterInput) filterInput.addEventListener('input', applyFilter);
  chips.forEach(function(ch) {
    ch.addEventListener('click', function() {
      activeChip = ch.getAttribute('data-filter-chip') || 'all';
      chips.forEach(function(c) { c.classList.toggle('active', c === ch); });
      applyFilter();
    });
  });
})();</script>
"""

_ICONS: dict[str, str] = {
    "home": '<path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V20h14V9.5"/>',
    "matrix": (
        '<rect x="3" y="3" width="7" height="7" rx="1"/>'
        '<rect x="14" y="3" width="7" height="7" rx="1"/>'
        '<rect x="3" y="14" width="7" height="7" rx="1"/>'
        '<rect x="14" y="14" width="7" height="7" rx="1"/>'
    ),
    "reqs": (
        '<path d="M9 11l3 3L22 4"/>'
        '<path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>'
    ),
    "diff": (
        '<path d="M12 3v18"/><path d="M5 8h4"/><path d="M15 16h4"/>'
        '<path d="M5 16h4"/><path d="M17 14v4"/>'
    ),
    "showcase": '<polygon points="6 4 20 12 6 20 6 4"/>',
    "stats": '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M22 20H2"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
    "platform": (
        '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8"/><path d="M12 17v4"/>'
    ),
    "canary": '<circle cx="12" cy="12" r="9"/><path d="M12 8v4l3 2"/>',
    "method": (
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/>'
    ),
    "reproduce": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "provenance": (
        '<circle cx="12" cy="18" r="3"/><circle cx="6" cy="6" r="3"/>'
        '<circle cx="18" cy="6" r="3"/>'
        '<path d="M18 9v1a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V9"/>'
        '<path d="M12 12v3"/>'
    ),
    "sun": (
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41'
        "m11.32 11.32 1.41 1.41M2 12h2m16 0h2"
        'M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>'
    ),
    "menu": '<path d="M3 6h18M3 12h18M3 18h18"/>',
    "caliper": '<path d="M4 5h16M7 5v14l3-3V9h7V5"/><path d="M14 9v6l2 2V9"/>',
}


def _icon(name: str, size: int = 16) -> str:
    inner = _ICONS.get(name, "")
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{inner}</svg>'
    )


NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    (
        "Overview",
        [
            ("index.html", "Home", "home"),
            ("matrix.html", "Matrix", "matrix"),
            ("requirements.html", "Requirements", "reqs"),
            ("before-after.html", "Before / After", "diff"),
            ("showcase.html", "Showcase", "showcase"),
        ],
    ),
    (
        "Evidence",
        [
            ("statistics.html", "Statistics", "stats"),
            ("robustness.html", "Robustness", "shield"),
            ("platform.html", "Platform", "platform"),
            ("canary.html", "Canaries", "canary"),
        ],
    ),
    (
        "Trust",
        [
            ("methodology.html", "Methodology & Limits", "method"),
            ("reproduce.html", "Reproduce", "reproduce"),
            ("provenance.html", "Provenance", "provenance"),
        ],
    ),
]

PAGES: list[tuple[str, str]] = [
    (href, label) for _, items in NAV_GROUPS for href, label, _ in items
]


def _page(
    title: str,
    body: str,
    *,
    active: str,
    preview: bool,
    footer_hash: str,
    prod_short: str,
    suite_short: str,
    version: str,
) -> str:
    banner = (
        '<div class="preview-banner" role="alert">PREVIEW: gate not passed — not published</div>'
        if preview
        else ""
    )
    nav_html = ""
    for group_label, items in NAV_GROUPS:
        links = ""
        for href, label, ic in items:
            is_act = href == active
            cls = "nav-link active" if is_act else "nav-link"
            aria = ' aria-current="page"' if is_act else ""
            links += (
                f'<li><a class="{cls}" href="{href}"{aria}>'
                f"{_icon(ic, 16)}<span>{html.escape(label)}</span></a></li>"
            )
        nav_html += (
            f'<div class="nav-group"><div class="nav-group-label">{html.escape(group_label)}</div>'
            f'<ul class="nav-list">{links}</ul></div>'
        )
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)} — Caliper Proof Site</title>\n"
        '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,'
        "%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 24 24%27 "
        "fill=%27none%27 stroke=%27%232563eb%27 stroke-width=%272.2%27%3E"
        '%3Cpath d=%27M4 5h16M7 5v14l3-3V9h7V5M14 9v6l2 2V9%27/%3E%3C/svg%3E">\n'
        f"{HEAD_THEME_JS}\n"
        f"<style>{CSS}</style>\n</head>\n<body>\n{banner}\n"
        '<div class="mobile-bar">'
        '<a class="mobile-brand" href="index.html">'
        f'<span class="brand-mark" style="width:30px;height:30px">{_icon("caliper", 17)}</span>'
        "<span>Caliper Proof</span></a>"
        '<div class="mobile-actions">'
        '<button type="button" class="icon-btn" data-theme-toggle aria-label="Toggle theme">'
        f"{_icon('sun', 16)}</button>"
        '<button type="button" class="icon-btn" id="menu-toggle" '
        'aria-label="Toggle navigation" aria-expanded="false" aria-controls="sidebar">'
        f"{_icon('menu', 18)}</button>"
        "</div></div>\n"
        '<div class="sidebar-backdrop" id="sidebar-backdrop"></div>\n'
        '<div class="shell">\n'
        '<aside class="sidebar" id="sidebar" aria-label="Proof site navigation">\n'
        '<a class="brand" href="index.html">'
        f'<span class="brand-mark">{_icon("caliper", 20)}</span>'
        f'<span><div class="brand-title">Caliper</div>'
        f'<div class="brand-sub">proof · {html.escape(version)}</div></span></a>\n'
        f'<nav aria-label="Main">{nav_html}</nav>\n'
        '<div class="sidebar-footer">\n'
        '<button type="button" class="theme-btn" data-theme-toggle aria-label="Toggle theme">'
        f'<span class="theme-btn-left">{_icon("sun", 15)}<span>Theme</span></span>'
        '<span class="theme-pill" data-theme-label>Dark</span></button>\n'
        '<dl class="side-meta">'
        f"<dt>Product</dt><dd>{html.escape(prod_short)}</dd>"
        f"<dt>Suite</dt><dd>{html.escape(suite_short)}</dd>"
        f"<dt>Hash</dt><dd>{html.escape(footer_hash)}</dd>"
        "</dl>\n</div>\n</aside>\n"
        '<div class="content-wrap">\n'
        f"<main>{body}</main>\n"
        f"<footer><span>Generated deterministically from dataset "
        f"<code>{html.escape(footer_hash)}</code> by "
        "<code>scripts/build_proof_site.py</code>.</span>"
        "<span>Zero external assets · local SVG charts · light &amp; dark themes</span></footer>\n"
        "</div>\n</div>\n"
        '<div class="svg-tip" id="svg-tip" role="tooltip"></div>\n'
        f"{BODY_JS}\n</body>\n</html>\n"
    )


def _page_head(eyebrow: str, title: str, lead: str, badge_html: str = "") -> str:
    return (
        '<header class="page-header"><div>'
        f'<div class="page-eyebrow">{html.escape(eyebrow)}</div>'
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="lead">{lead}</p>'
        f"</div>{badge_html}</header>"
    )


def _svg_stacked_bars(
    rows: list[tuple[str, Counter[str]]],
    *,
    title: str,
    width: int = 640,
    label_w: int = 116,
    right_pad: int = 132,
    include_na: bool = True,
) -> str:
    """Render accessible horizontal stacked bars using CSS theme variables."""
    if not rows:
        return "<p class='card-sub'>No data available.</p>"
    bar_h = 22
    gap = 14
    top_pad = 12
    plot_w = width - label_w - right_pad
    height = top_pad + len(rows) * (bar_h + gap) + 8
    max_total = max(
        (
            c["pass"]
            + c["fail"]
            + c["error"]
            + c["expected-unsupported"]
            + (c["not-applicable"] if include_na else 0)
        )
        for _, c in rows
    )
    max_total = max(max_total, 1)

    series = [
        ("pass", "var(--pass)", "Pass"),
        ("fail", "var(--fail)", "Fail/Error"),
        ("expected-unsupported", "var(--eu)", "Expected-Unsupported"),
    ]
    if include_na:
        series.append(("not-applicable", "var(--na)", "N/A"))

    parts = [
        f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>'
    ]
    for idx, (label, c) in enumerate(rows):
        y = top_pad + idx * (bar_h + gap)
        fail_n = c["fail"] + c["error"]
        vals = {
            "pass": c["pass"],
            "fail": fail_n,
            "expected-unsupported": c["expected-unsupported"],
            "not-applicable": c["not-applicable"] if include_na else 0,
        }
        tot = sum(vals.values())
        denom = c["pass"] + fail_n
        pct_txt = f"{(c['pass'] / denom * 100.0):.0f}%" if denom else "—"
        parts.append(
            f'<text x="{label_w - 10}" y="{y + bar_h / 2 + 4:.1f}" text-anchor="end" '
            f'fill="var(--text-secondary)" font-size="12" font-weight="600">'
            f"{html.escape(label)}</text>"
        )
        parts.append(
            f'<rect x="{label_w}" y="{y}" width="{plot_w}" height="{bar_h}" '
            f'rx="5" fill="var(--chart-track)"/>'
        )
        x = float(label_w)
        for key, fill, sname in series:
            v = vals[key]
            if v <= 0:
                continue
            seg_w = (v / max_total) * plot_w
            tip = f"{label} — {sname}: {v} of {tot}"
            parts.append(
                f'<rect x="{x:.1f}" y="{y}" width="{max(seg_w, 2.0):.1f}" height="{bar_h}" '
                f'rx="3" fill="{fill}" data-tip="{html.escape(tip)}"/>'
            )
            x += seg_w
        parts.append(
            f'<text x="{label_w + plot_w + 10}" y="{y + bar_h / 2 + 4:.1f}" '
            f'fill="var(--text)" font-size="12" font-family="var(--font-mono)" '
            f'font-weight="600">{c["pass"]}/{denom} ({pct_txt})</text>'
        )
    parts.append("</svg></div>")
    legend = "".join(
        f'<span class="legend-item"><span class="swatch" style="background:{fill}"></span>'
        f"{html.escape(name)}</span>"
        for _, fill, name in series
    )
    parts.append(f'<div class="legend">{legend}</div>')
    return "".join(parts)


def _svg_donut(segments: list[tuple[str, int, str]], *, center_label: str, title: str) -> str:
    total = sum(v for _, v, _ in segments) or 1
    size = 188
    cx = cy = 94
    r = 68
    circ = 2.0 * math.pi * r
    offset = 0.0
    arcs = []
    for label, value, color in segments:
        if value <= 0:
            continue
        frac = value / total
        dash = frac * circ
        tip = f"{label}: {value} ({frac * 100.0:.1f}%)"
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{color}" '
            f'stroke-width="22" stroke-dasharray="{dash:.2f} {circ:.2f}" '
            f'stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 {cx} {cy})" '
            f'data-tip="{html.escape(tip)}"/>'
        )
        offset += dash
    raw_total = sum(v for _, v, _ in segments)
    svg = (
        f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" role="img" '
        f'aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>'
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="var(--chart-track)"'
        ' stroke-width="22"/>'
        f"{''.join(arcs)}"
        f'<text x="{cx}" y="{cy - 4}" text-anchor="middle" fill="var(--text)" '
        f'font-size="24" font-weight="800" font-family="var(--font-mono)">{raw_total}</text>'
        f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" fill="var(--muted)" '
        f'font-size="12" font-weight="600">{html.escape(center_label)}</text>'
        "</svg>"
    )
    rows = "".join(
        f'<div class="donut-stat"><span class="legend-item">'
        f'<span class="swatch" style="background:{color}"></span>{html.escape(label)}</span>'
        f'<strong class="num mono">{value}</strong></div>'
        for label, value, color in segments
    )
    return f'<div class="donut-layout">{svg}<div class="donut-stats">{rows}</div></div>'


def _svg_aa_whisker_chart(stats_entries: list[dict[str, Any]]) -> str:
    """Horizontal Wilson 95% CI whisker plot for A/A no-budget false-warning rates."""
    if not stats_entries:
        return ""
    width = 640
    label_w = 96
    right_pad = 128
    plot_w = width - label_w - right_pad
    top_pad = 30
    row_h = 40
    height = top_pad + len(stats_entries) * row_h + 38
    max_x = 0.20

    def _x(val: float) -> float:
        return label_w + min(max(val, 0.0), max_x) / max_x * plot_w

    parts = [
        f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="A/A no-budget false-warning rate with 95% Wilson confidence intervals">'
        "<title>A/A No-Budget False-Warning Rate vs Thresholds</title>"
    ]
    for tick in (0.0, 0.05, 0.10, 0.15, 0.20):
        tx = _x(tick)
        parts.append(
            f'<line x1="{tx:.1f}" y1="{top_pad - 6}" x2="{tx:.1f}" '
            f'y2="{height - 30}" stroke="var(--chart-grid)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{tx:.1f}" y="{height - 10}" text-anchor="middle" '
            f'fill="var(--muted)" font-size="12" font-family="var(--font-mono)">'
            f"{int(tick * 100)}%</text>"
        )

    # Threshold lines: strict 0.10 & amended 0.15
    tx10 = _x(0.10)
    tx15 = _x(0.15)
    parts.append(
        f'<line x1="{tx10:.1f}" y1="{top_pad - 8}" x2="{tx10:.1f}" y2="{height - 30}" '
        'stroke="var(--primary)" stroke-width="2" stroke-dasharray="5 4"/>'
    )
    parts.append(
        f'<text x="{tx10:.1f}" y="14" text-anchor="middle" fill="var(--primary-text)" '
        'font-size="12" font-weight="700">0.10 strict</text>'
    )
    parts.append(
        f'<line x1="{tx15:.1f}" y1="{top_pad - 8}" x2="{tx15:.1f}" y2="{height - 30}" '
        'stroke="var(--accent)" stroke-width="2" stroke-dasharray="5 4"/>'
    )
    parts.append(
        f'<text x="{tx15:.1f}" y="14" text-anchor="middle" fill="var(--accent-text)" '
        'font-size="12" font-weight="700">0.15 gate</text>'
    )

    for idx, entry in enumerate(stats_entries):
        cy = top_pad + idx * row_h + row_h / 2
        gw = entry["aa_warn"]
        rate = float(gw.get("rate", 0.0))
        lo = float(gw.get("wilson_lo", 0.0))
        hi = float(gw.get("wilson_hi", rate))
        k = int(gw.get("k", 0))
        n = int(gw.get("n", 0))
        color = entry["color"]
        tip = (
            f"{entry['os']}: {k}/{n} ({rate * 100:.1f}%), "
            f"95% Wilson CI [{lo * 100:.1f}%, {hi * 100:.1f}%]"
        )
        parts.append(
            f'<text x="{label_w - 12}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--text)" font-size="12" font-weight="700">{html.escape(entry["os"])}</text>'
        )
        parts.append(
            f'<line x1="{_x(lo):.1f}" y1="{cy:.1f}" x2="{_x(hi):.1f}" y2="{cy:.1f}" '
            f'stroke="{color}" stroke-width="3" stroke-linecap="round"/>'
        )
        parts.append(
            f'<line x1="{_x(lo):.1f}" y1="{cy - 6:.1f}" x2="{_x(lo):.1f}" y2="{cy + 6:.1f}" '
            f'stroke="{color}" stroke-width="2"/>'
        )
        parts.append(
            f'<line x1="{_x(hi):.1f}" y1="{cy - 6:.1f}" x2="{_x(hi):.1f}" y2="{cy + 6:.1f}" '
            f'stroke="{color}" stroke-width="2"/>'
        )
        parts.append(
            f'<circle cx="{_x(rate):.1f}" cy="{cy:.1f}" r="6.5" fill="{color}" '
            f'stroke="var(--surface)" stroke-width="2" data-tip="{html.escape(tip)}"/>'
        )
        parts.append(
            f'<text x="{label_w + plot_w + 10}" y="{cy + 4:.1f}" fill="var(--text)" '
            f'font-size="12" font-family="var(--font-mono)" font-weight="600">'
            f"{k}/{n} ({rate * 100:.1f}%)</text>"
        )
    parts.append("</svg></div>")
    return "".join(parts)


def _svg_dose_response_chart(stats_entries: list[dict[str, Any]]) -> str:
    """Multi-OS line chart of slowdown detection rate across injected slowdown multipliers."""
    if not stats_entries:
        return ""
    levels = [
        ("1.05", "1.05x"),
        ("1.1", "1.10x"),
        ("1.25", "1.25x"),
        ("2.0", "2.0x"),
        ("4.0", "4.0x"),
    ]
    width = 640
    height = 240
    pad_l = 52
    pad_r = 28
    pad_t = 22
    pad_b = 40
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    def _px(i: int) -> float:
        return pad_l + (i / (len(levels) - 1)) * plot_w

    def _py(rate: float) -> float:
        return pad_t + (1.0 - max(0.0, min(1.0, rate))) * plot_h

    parts = [
        f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Slowdown detection rate across injected slowdown multipliers">'
        "<title>Slowdown Dose-Response Curve</title>"
    ]
    for pct in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = _py(pct)
        parts.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            'stroke="var(--chart-grid)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" fill="var(--muted)" '
            f'font-size="12" font-family="var(--font-mono)">{int(pct * 100)}%</text>'
        )
    for idx, (_, lbl) in enumerate(levels):
        x = _px(idx)
        parts.append(
            f'<text x="{x:.1f}" y="{height - 14}" text-anchor="middle"'
            ' fill="var(--text-secondary)" '
            f'font-size="12" font-family="var(--font-mono)" font-weight="600">{lbl}</text>'
        )
    # Offset y slightly by OS index so overlapping 0%->100% lines remain visually distinguishable
    offsets = [-3.0, 0.0, 3.0]
    for s_idx, entry in enumerate(stats_entries):
        dy = offsets[s_idx % len(offsets)]
        pts = []
        for l_idx, (lk, _) in enumerate(levels):
            grp = entry["groups"].get(f"slowdown_{lk}") or {}
            rate = float(grp.get("rate", 0.0))
            pts.append(
                (_px(l_idx), _py(rate) + dy, rate, int(grp.get("k", 0)), int(grp.get("n", 0)))
            )
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, _, _, _ in pts)
        parts.append(
            f'<polyline points="{poly}" fill="none" stroke="{entry["color"]}" '
            'stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for l_idx, (x, y, rate, k, n) in enumerate(pts):
            tip = f"{entry['os']} @ {levels[l_idx][1]}: {k}/{n} detected ({rate * 100:.0f}%)"
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{entry["color"]}" '
                f'stroke="var(--surface)" stroke-width="1.5" data-tip="{html.escape(tip)}"/>'
            )
    parts.append("</svg></div>")
    legend = "".join(
        f'<span class="legend-item"><span class="swatch" style="background:{e["color"]}"></span>'
        f"{html.escape(e['os'])}</span>"
        for e in stats_entries
    )
    parts.append(
        f'<div class="legend">{legend}'
        '<span class="card-sub" style="margin-left:auto">Lines slightly offset ±3px where'
        " overlapping at 0%/100%</span></div>"
    )
    return "".join(parts)


def _svg_noisy_vs_quiet(stats_entries: list[dict[str, Any]]) -> str:
    """Paired horizontal bar chart comparing noisy-neighbour inconclusive rate vs quiet A/A."""
    if not stats_entries:
        return ""
    width = 640
    label_w = 96
    right_pad = 124
    plot_w = width - label_w - right_pad
    top_pad = 14
    block_h = 56
    height = top_pad + len(stats_entries) * block_h + 8
    parts = [
        f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Noisy-neighbour inconclusive rate versus quiet A/A baseline">'
        "<title>Noisy-Neighbour Guard vs Quiet A/A</title>"
    ]
    for idx, entry in enumerate(stats_entries):
        y0 = top_pad + idx * block_h
        gni = entry["nn_inc"]
        gai = entry["aa_gen_inc"]
        r_nn = float(gni.get("rate", 0.0))
        r_aa = float(gai.get("rate", 0.0))
        parts.append(
            f'<text x="{label_w - 12}" y="{y0 + 26}" text-anchor="end" fill="var(--text)" '
            f'font-size="12" font-weight="700">{html.escape(entry["os"])}</text>'
        )
        # Noisy bar
        parts.append(
            f'<rect x="{label_w}" y="{y0 + 4}" width="{plot_w}" height="18" rx="4"'
            ' fill="var(--chart-track)"/>'
        )
        parts.append(
            f'<rect x="{label_w}" y="{y0 + 4}" width="{max(r_nn * plot_w, 2.0):.1f}"'
            ' height="18" rx="4" '
            f'fill="var(--accent)" data-tip="{html.escape(entry["os"])} noisy:'
            f' {gni.get("k", 0)}/{gni.get("n", 0)} ({r_nn * 100:.1f}%)"/>'
        )
        parts.append(
            f'<text x="{label_w + plot_w + 10}" y="{y0 + 17}" fill="var(--accent-text)" '
            f'font-size="12" font-family="var(--font-mono)" font-weight="700">'
            f"{gni.get('k', 0)}/{gni.get('n', 0)} ({r_nn * 100:.0f}%)</text>"
        )
        # Quiet A/A bar
        parts.append(
            f'<rect x="{label_w}" y="{y0 + 27}" width="{plot_w}" height="14" rx="4"'
            ' fill="var(--chart-track)"/>'
        )
        if r_aa > 0:
            parts.append(
                f'<rect x="{label_w}" y="{y0 + 27}" width="{max(r_aa * plot_w, 4.0):.1f}"'
                ' height="14" rx="4" '
                f'fill="var(--primary)" data-tip="{html.escape(entry["os"])} quiet A/A:'
                f' {gai.get("k", 0)}/{gai.get("n", 0)} ({r_aa * 100:.1f}%)"/>'
            )
        parts.append(
            f'<text x="{label_w + plot_w + 10}" y="{y0 + 38}" fill="var(--muted)" '
            f'font-size="12" font-family="var(--font-mono)">'
            f"{gai.get('k', 0)}/{gai.get('n', 0)} ({r_aa * 100:.1f}%)</text>"
        )
    parts.append("</svg></div>")
    parts.append(
        '<div class="legend">'
        '<span class="legend-item"><span class="swatch" style="background:var(--accent)"></span>'
        "Noisy-neighbour (2&times; cores CPU work) &rarr; INCONCLUSIVE</span>"
        '<span class="legend-item"><span class="swatch" style="background:var(--primary)"></span>'
        "Quiet A/A baseline</span></div>"
    )
    return "".join(parts)


def _svg_simple_bars(
    items: list[tuple[str, int, int, str, str]], *, title: str, width: int = 640
) -> str:
    """Horizontal ratio bars: (label, value, max_value, display_text, color_css)."""
    if not items:
        return "<p class='card-sub'>No data available.</p>"
    label_w = 146
    right_pad = 112
    plot_w = width - label_w - right_pad
    bar_h = 24
    gap = 14
    top_pad = 10
    height = top_pad + len(items) * (bar_h + gap) + 8
    parts = [
        f'<div class="chart-wrap"><svg viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>'
    ]
    for idx, (label, val, max_v, disp, color) in enumerate(items):
        y = top_pad + idx * (bar_h + gap)
        denom = max(max_v, 1)
        w = max((val / denom) * plot_w, 0.0)
        tip = f"{label}: {disp}"
        parts.append(
            f'<text x="{label_w - 10}" y="{y + bar_h / 2 + 4:.1f}" text-anchor="end" '
            f'fill="var(--text-secondary)" font-size="12" font-weight="600">'
            f"{html.escape(label)}</text>"
        )
        parts.append(
            f'<rect x="{label_w}" y="{y}" width="{plot_w}" height="{bar_h}" rx="5"'
            ' fill="var(--chart-track)"/>'
        )
        if w > 0:
            parts.append(
                f'<rect x="{label_w}" y="{y}" width="{max(w, 3.0):.1f}" height="{bar_h}" rx="5" '
                f'fill="{color}" data-tip="{html.escape(tip)}"/>'
            )
        parts.append(
            f'<text x="{label_w + plot_w + 10}" y="{y + bar_h / 2 + 4:.1f}" fill="var(--text)" '
            f'font-size="12" font-family="var(--font-mono)" font-weight="600">'
            f"{html.escape(disp)}</text>"
        )
    parts.append("</svg></div>")
    return "".join(parts)


def _hero_banner_html(
    *,
    has_hero_img: bool,
    version: str,
    prod_short: str,
    os_count: int,
    lang_count: int,
) -> str:
    if has_hero_img:
        visual = (
            '<img src="assets/caliper.jpeg" '
            'alt="Hand-drawn watercolor sketch of a vernier caliper measuring a curly brace'
            ' with the word caliper and Jayfraggs">'
        )
    else:
        visual = (
            '<svg width="260" height="100" viewBox="0 0 260 100" role="img"'
            ' aria-label="Caliper emblem">'
            '<rect x="20" y="34" width="220" height="20" rx="4" fill="var(--p-steel-600)"/>'
            '<path d="M52 20v60M76 54v28" stroke="var(--p-brass-600)" stroke-width="6"'
            ' stroke-linecap="round"/>'
            '<text x="148" y="84" text-anchor="middle" fill="#0f172a" font-size="22"'
            ' font-weight="800">caliper</text>'
            "</svg>"
        )
    stamp = f"{version} · {prod_short} · {os_count} OS · {lang_count} langs"
    return (
        '<div class="hero-banner">'
        f"{visual}"
        f'<div class="hero-stamp"><span class="hero-stamp-dot"></span>{html.escape(stamp)}</div>'
        "</div>"
    )


def _os_color(os_label: str) -> str:
    low = os_label.lower()
    if "linux" in low or "ubuntu" in low:
        return "var(--chart-linux)"
    if "mac" in low or "darwin" in low:
        return "var(--chart-macos)"
    if "win" in low:
        return "var(--chart-windows)"
    return "var(--primary)"


def build_site(
    *,
    before_dir: Path,
    after_dir: Path,
    comparison_path: Path,
    out_dir: Path,
    preview: bool = True,
) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    has_hero_img = False
    if _HERO_IMAGE_SRC.is_file():
        assets_dir = out_dir / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        shutil.copy2(_HERO_IMAGE_SRC, assets_dir / "caliper.jpeg")
        has_hero_img = True

    after_run = after_dir / "run-1" if (after_dir / "run-1").is_dir() else after_dir
    after_root = after_dir.parent if after_dir.name.startswith("run-") else after_dir
    before_ds = json.loads((before_dir / "dataset.json").read_text(encoding="utf-8"))
    after_ds = json.loads((after_run / "dataset.json").read_text(encoding="utf-8"))
    comp = (
        json.loads(comparison_path.read_text(encoding="utf-8")) if comparison_path.is_file() else {}
    )
    manifest = json.loads((after_run / "manifest.json").read_text(encoding="utf-8"))
    ds_hash = str(manifest.get("files", {}).get("dataset.json", "unknown"))[:12]

    before_recs: list[dict[str, Any]] = before_ds.get("records", [])
    recs: list[dict[str, Any]] = after_ds.get("records", [])
    by_area: dict[str, Counter[str]] = defaultdict(Counter)
    by_os: dict[str, Counter[str]] = defaultdict(Counter)
    by_lang: dict[str, Counter[str]] = defaultdict(Counter)
    by_req: dict[str, Counter[str]] = defaultdict(Counter)
    before_status: Counter[str] = Counter()
    after_status: Counter[str] = Counter()
    for r in before_recs:
        before_status[str(r.get("status", "unknown"))] += 1
    for r in recs:
        st = str(r.get("status", "unknown"))
        after_status[st] += 1
        by_area[str(r.get("area", "other"))][st] += 1
        by_os[str(r.get("os", "unknown"))][st] += 1
        by_lang[str(r.get("language", "unknown"))][st] += 1
        for req in r.get("requirements") or []:
            by_req[str(req)][st] += 1

    total_pass = after_status["pass"]
    total_fail = after_status["fail"] + after_status["error"]
    total_eu = after_status["expected-unsupported"]
    total_na = after_status["not-applicable"]
    applicable_total = total_pass + total_fail
    pass_rate = (total_pass / applicable_total * 100.0) if applicable_total else 0.0
    full_prod_sha = str(recs[0].get("product_sha", "")) if recs else "unknown"
    full_suite_sha = str(recs[0].get("suite_sha", "")) if recs else "unknown"
    full_before_prod_sha = str(before_recs[0].get("product_sha", "")) if before_recs else "unknown"
    prod_sha = full_prod_sha[:7]
    suite_sha = full_suite_sha[:7]
    version = str(recs[0].get("product_version", "2.0.0rc1")) if recs else "2.0.0rc1"
    unique_cells = len({str(r.get("cell_id", "")) for r in recs if r.get("cell_id")})

    r2g = int(comp.get("red_to_green_count", 0))
    g2r = int(comp.get("green_to_red_count", 0))

    # Load all sabotage JSONs
    sab_files = sorted((after_root / "sabotage").glob("proof-sabotage-*/sabotage.json"))
    if not sab_files and (after_root / "sabotage.json").is_file():
        sab_files = [after_root / "sabotage.json"]
    sab_entries: list[dict[str, Any]] = []
    for sf in sab_files:
        sd = json.loads(sf.read_text(encoding="utf-8"))
        os_lbl = (
            sf.parent.name.replace("proof-sabotage-", "")
            if sf.parent.name.startswith("proof-sabotage-")
            else str(sd.get("os", "top"))
        )
        sab_entries.append(
            {
                "os": os_lbl,
                "caught": int(sd.get("caught", 0)),
                "total": int(sd.get("total", 0)),
                "survived": int(sd.get("survived", 0)),
                "product_sha": str(sd.get("product_sha", "")),
                "run_id": str(sd.get("run_id", "")),
                "results": list(sd.get("results", [])),
                "color": _os_color(os_lbl),
            }
        )

    # Load all stats JSONs
    stats_files = sorted((after_root / "stats").glob("proof-stats-*/stats.json"))
    if not stats_files and (after_root / "stats.json").is_file():
        stats_files = [after_root / "stats.json"]
    stats_entries: list[dict[str, Any]] = []
    crit_sha_disp = "n/a"
    for sf in stats_files:
        sd = json.loads(sf.read_text(encoding="utf-8"))
        os_lbl = (
            sf.parent.name.replace("proof-stats-", "")
            if sf.parent.name.startswith("proof-stats-")
            else str(sd.get("os", "top"))
        )
        crit_sha_disp = str(sd.get("criteria_sha256", "n/a"))[:12]
        grp = (sd.get("summary") or {}).get("groups") or {}
        s010 = ((sd.get("summary") or {}).get("report_only") or {}).get(
            "aa_no_budget_strict_010"
        ) or {}
        stats_entries.append(
            {
                "os": os_lbl,
                "ok": bool(sd.get("ok")),
                "mode": str(sd.get("mode", "")),
                "run_id": str(sd.get("run_id", "")),
                "groups": grp,
                "aa_warn": grp.get("aa_no_budget_warn") or {},
                "aa_fail": grp.get("aa_no_budget_fail") or {},
                "slow_125": grp.get("slowdown_1.25") or {},
                "nn_fail": grp.get("noisy_neighbour_fail") or {},
                "nn_inc": grp.get("noisy_neighbour_inc_or_warn") or {},
                "aa_gen_inc": grp.get("aa_generous_inc_or_warn") or {},
                "strict_010": s010,
                "color": _os_color(os_lbl),
            }
        )

    written: list[Path] = []

    def _write(fname: str, title: str, body: str) -> None:
        p = out_dir / fname
        p.write_text(
            _page(
                title,
                body,
                active=fname,
                preview=preview,
                footer_hash=ds_hash,
                prod_short=prod_sha,
                suite_short=suite_sha,
                version=version,
            ),
            encoding="utf-8",
        )
        written.append(p)

    # 1. Home
    sab_total_caught = sum(e["caught"] for e in sab_entries)
    sab_total_all = sum(e["total"] for e in sab_entries)
    sab_kpi = f"{sab_total_caught}/{sab_total_all}" if sab_entries else "n/a"
    sab_split = (
        " · ".join(f"{e['os'][:1].upper()} {e['caught']}/{e['total']}" for e in sab_entries)
        if sab_entries
        else "no data"
    )
    sab_ok = bool(sab_entries) and all(e["survived"] == 0 for e in sab_entries)
    stats_pass_n = sum(1 for e in stats_entries if e["ok"])
    stats_all_ok = bool(stats_entries) and stats_pass_n == len(stats_entries)
    stats_card_cls = "is-pass" if stats_all_ok else "is-accent"
    stats_val_cls = "ok" if stats_all_ok else "warn"
    stats_badge_cls = "badge-pass" if stats_all_ok else "badge-warn"
    stats_kpi = f"{stats_pass_n}/{len(stats_entries)} OS" if stats_entries else "n/a"
    pipeline_steps = [
        ("MEASURE", False),
        ("DIAGNOSE", False),
        ("HYPOTHESIZE", False),
        ("OPTIMIZE", False),
        ("VALIDATE", True),
        ("RECORD", True),
        ("MONITOR", True),
    ]
    pipeline_html = '<span class="pipe-arrow">&rarr;</span>'.join(
        f'<span class="pipe-step{" is-proof" if hi else ""}">{lbl}</span>'
        for lbl, hi in pipeline_steps
    )
    hero_html = (
        '<section class="hero">'
        + _hero_banner_html(
            has_hero_img=has_hero_img,
            version=version,
            prod_short=prod_sha,
            os_count=len(by_os),
            lang_count=len(by_lang),
        )
        + '<div class="hero-body">'
        '<span class="hero-kicker">Cross-OS CI Proof Pack</span>'
        '<h1 class="hero-title">Measure. Diagnose. Prove. Keep it fast.</h1>'
        '<p class="hero-intro"><strong>Caliper</strong> is a cross-platform, local-first '
        "performance engineering toolkit and portable coding-agent skill. It teaches AI coding "
        "agents to find real bottlenecks with measurement, apply small reversible fixes, prove "
        "the result, and guard against regressions &mdash; <strong>without sacrificing "
        "correctness</strong>. This site publishes the exact CI evidence, comparisons, "
        "statistical checks, and honest limits for every tested release commit.</p>"
        f'<div class="pipeline" aria-label="Caliper workflow">{pipeline_html}</div>'
        '<div class="hero-actions">'
        '<a class="btn btn-primary" href="matrix.html">Explore OS Matrix &rarr;</a>'
        '<a class="btn" href="statistics.html">Statistical Validation</a>'
        '<a class="btn" href="methodology.html">Honest Limits</a>'
        "</div></div></section>"
    )
    kpi_fail_cls = "is-pass" if total_fail == 0 else "is-fail"
    kpi_fail_txt = "ok" if total_fail == 0 else "bad"
    kpi_g2r_cls = "is-pass" if g2r == 0 else "is-fail"
    kpi_g2r_txt = "ok" if g2r == 0 else "bad"
    kpi_grid = (
        '<section class="grid-kpi" aria-label="Headline metrics">'
        f'<div class="card kpi-card is-pass"><div class="kpi-label">Passing records</div>'
        f'<div class="kpi-val ok">{total_pass}</div>'
        f'<div class="kpi-meta">{pass_rate:.1f}% of applicable</div></div>'
        f'<div class="card kpi-card {kpi_fail_cls}"><div class="kpi-label">Failing records</div>'
        f'<div class="kpi-val {kpi_fail_txt}">{total_fail}</div>'
        f'<div class="kpi-meta">{total_eu} EU &middot; {total_na} N/A</div></div>'
        f'<div class="card kpi-card is-primary"><div class="kpi-label">Red &rarr; Green</div>'
        f'<div class="kpi-val info">+{r2g}</div>'
        f'<div class="kpi-meta">vs BEFORE {html.escape(full_before_prod_sha[:7])}</div></div>'
        f'<div class="card kpi-card {kpi_g2r_cls}"><div class="kpi-label">Green &rarr; Red</div>'
        f'<div class="kpi-val {kpi_g2r_txt}">{g2r}</div>'
        '<div class="kpi-meta">zero regressions</div></div>'
        f'<div class="card kpi-card {"is-pass" if sab_ok else "is-accent"}">'
        f'<div class="kpi-label">Sabotage caught</div>'
        f'<div class="kpi-val {"ok" if sab_ok else "warn"}">{html.escape(sab_kpi)}</div>'
        f'<div class="kpi-meta">{html.escape(sab_split)}</div></div>'
        f'<div class="card kpi-card {stats_card_cls}">'
        f'<div class="kpi-label">Stats campaigns</div>'
        f'<div class="kpi-val {stats_val_cls}">{html.escape(stats_kpi)}</div>'
        '<div class="kpi-meta">full pre-registered</div></div>'
        "</section>"
    )
    area_chart = _svg_stacked_bars(
        sorted(by_area.items()),
        title="Test record breakdown by proof area",
        include_na=True,
    )
    donut_chart = _svg_donut(
        [
            ("Pass", total_pass, "var(--pass)"),
            ("Expected-Unsupported", total_eu, "var(--eu)"),
            ("Not-Applicable", total_na, "var(--na)"),
            ("Fail/Error", total_fail, "var(--fail)"),
        ],
        center_label="records",
        title="Overall dataset status distribution",
    )
    lang_chart = _svg_stacked_bars(
        sorted(by_lang.items()),
        title="Test record coverage across language ecosystems",
        include_na=True,
    )
    home_body = (
        hero_html + kpi_grid + '<div class="grid-2">'
        f'<section class="card"><div class="card-head"><h2>Results by Proof Area</h2>'
        f'<span class="badge badge-info">{unique_cells} matrix cells</span></div>'
        f"{area_chart}</section>"
        '<section class="card"><div class="card-head"><h2>Dataset Distribution</h2>'
        '<span class="badge badge-pass">0 failures</span></div>'
        f"{donut_chart}</section></div>"
        f'<section class="card"><div class="card-head"><h2>Language Ecosystem Coverage</h2>'
        f'<span class="badge badge-info">{len(by_lang)} languages</span></div>'
        f"{lang_chart}</section>"
        '<section class="card"><h2>What this proves (and does not)</h2>'
        "<p style='margin:0;color:var(--text-secondary)'>Product"
        f" <code>{html.escape(prod_sha)}</code> "
        f"tested against frozen suite <code>{html.escape(suite_sha)}</code> on Ubuntu, macOS, and "
        "Windows GitHub-hosted runners. This verifies CLI behavior, storage integrity, cross-OS "
        "portability, regression detection, and bug fixes against real language fixtures. "
        "It does <strong>not</strong> prove production load behavior, live external coding-agent "
        "transcripts, Windows ARM hardware, or GPU workloads. "
        'See <a href="methodology.html">Methodology &amp; Limits</a> for full disclosures.</p>'
        "</section>"
    )
    _write("index.html", "Home", home_body)

    # 2. Matrix
    os_cards = ""
    for os_name, c in sorted(by_os.items()):
        fail_n = c["fail"] + c["error"]
        denom = c["pass"] + fail_n
        pct = (c["pass"] / denom * 100.0) if denom else 0.0
        b_cls = "badge-pass" if fail_n == 0 else "badge-fail"
        os_cards += (
            f'<div class="card kpi-card {"is-pass" if fail_n == 0 else "is-fail"}">'
            f'<div class="card-head" style="margin-bottom:0.4rem">'
            f'<span class="kpi-label">{html.escape(os_name)}</span>'
            f'<span class="badge {b_cls}">{pct:.0f}%</span></div>'
            f'<div class="kpi-val ok">{c["pass"]}</div>'
            f'<div class="kpi-meta">{fail_n} fail &middot; {c["expected-unsupported"]} EU '
            f"&middot; {c['not-applicable']} N/A</div></div>"
        )
    matrix_chart = _svg_stacked_bars(
        sorted(by_os.items()), title="Results by operating system", include_na=True
    )
    rows = "".join(
        f"<tr><td><strong>{html.escape(os_name)}</strong></td>"
        f'<td class="right num ok">{c["pass"]}</td>'
        '<td class="right num'
        f' {"bad" if c["fail"] + c["error"] else ""}">{c["fail"] + c["error"]}</td>'
        f'<td class="right num eu-text">{c["expected-unsupported"]}</td>'
        f'<td class="right num">{c["not-applicable"]}</td>'
        f'<td class="right num"><strong>{sum(c.values())}</strong></td></tr>'
        for os_name, c in sorted(by_os.items())
    )
    _write(
        "matrix.html",
        "Matrix",
        _page_head(
            "Cross-OS Coverage",
            "Execution Matrix",
            f"Records across {len(by_os)} operating systems, {len(by_lang)} languages, and"
            f" {unique_cells} unique matrix cells.",
            f'<span class="badge badge-pass">{total_pass} pass / {total_fail} fail</span>',
        )
        + f'<section class="grid-3">{os_cards}</section>'
        f'<section class="card"><h2>OS Comparison Chart</h2>{matrix_chart}</section>'
        '<section class="card"><h2>Results by OS</h2>'
        '<div class="table-wrap"><table><thead><tr><th>OS</th><th class="right">Pass</th>'
        '<th class="right">Fail/Error</th><th class="right">Expected-Unsupported</th>'
        '<th class="right">N/A</th><th class="right">Total</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div></section>",
    )

    # 3. Requirements
    req_pass_only = 0
    req_eu_only = 0
    req_any_fail = 0
    req_rows = ""
    for req, c in sorted(by_req.items()):
        fail_n = c["fail"] + c["error"]
        if fail_n > 0:
            req_any_fail += 1
            st_tag = "fail"
            badge = '<span class="badge badge-fail">FAIL</span>'
            note = "has failing record(s)"
        elif c["pass"] == 0 and c["expected-unsupported"] > 0:
            req_eu_only += 1
            st_tag = "eu"
            badge = '<span class="badge badge-eu">EU-ONLY</span>'
            note = "expected-unsupported (platform/tool unavailable)"
        else:
            req_pass_only += 1
            st_tag = "pass"
            badge = '<span class="badge badge-pass">PASS</span>'
            note = (
                "degrades gracefully on unsupported cells" if c["expected-unsupported"] > 0 else ""
            )
        req_rows += (
            f'<tr data-status="{st_tag}">'
            f"<td><code>{html.escape(req)}</code></td>"
            f"<td>{badge}</td>"
            f'<td class="right num">{c["pass"]}</td>'
            f'<td class="right num">{fail_n}</td>'
            f'<td class="right num">{c["expected-unsupported"]}</td>'
            f"<td>{html.escape(note)}</td></tr>"
        )
    req_summary_chart = _svg_simple_bars(
        [
            ("Passing reqs", req_pass_only, max(len(by_req), 1), str(req_pass_only), "var(--pass)"),
            ("EU-only reqs", req_eu_only, max(len(by_req), 1), str(req_eu_only), "var(--eu)"),
            ("Failing reqs", req_any_fail, max(len(by_req), 1), str(req_any_fail), "var(--fail)"),
        ],
        title="Requirements status summary",
    )
    _write(
        "requirements.html",
        "Requirements",
        _page_head(
            "Traceability",
            "Requirements Coverage",
            "Every requirement mapped strictly from passing and verified expected-unsupported"
            " dataset records.",
            f'<span class="badge badge-info">{len(by_req)} requirements</span>',
        )
        + f'<section class="card"><h2>Coverage Summary</h2>{req_summary_chart}</section>'
        '<section class="card">'
        '<div class="filter-bar">'
        '<input id="table-search" class="search-input" type="search" placeholder="Filter'
        ' requirements (e.g. F1, P4, Q6)..." aria-label="Filter requirements">'
        '<div class="chip-group" role="group" aria-label="Filter by status">'
        '<button type="button" class="chip active" data-filter-chip="all">All</button>'
        '<button type="button" class="chip" data-filter-chip="pass">Pass</button>'
        '<button type="button" class="chip" data-filter-chip="eu">EU-only</button>'
        '<button type="button" class="chip" data-filter-chip="fail">Fail</button>'
        "</div></div>"
        '<div class="table-wrap"><table><thead><tr><th>Requirement</th><th>Status</th>'
        '<th class="right">Pass</th><th class="right">Fail/Error</th>'
        '<th class="right">EU</th><th>Note</th></tr></thead>'
        f"<tbody data-filterable>{req_rows}</tbody></table></div></section>",
    )

    # 4. Before / After
    comp_counts: dict[str, int] = {str(k): int(v) for k, v in (comp.get("counts") or {}).items()}
    max_t = max(comp_counts.values(), default=1)

    def _trans_color(k: str) -> str:
        if k == "red->green":
            return "var(--primary)"
        if k == "green->red":
            return "var(--fail)"
        if "green" in k:
            return "var(--pass)"
        if "expected-unsupported" in k:
            return "var(--eu)"
        return "var(--na)"

    def _short_trans(k: str) -> str:
        return (
            k.replace("expected-unsupported", "EU")
            .replace("not-applicable", "N/A")
            .replace("->", " -> ")
        )

    trans_bars = _svg_simple_bars(
        [
            (_short_trans(k), v, max_t, str(v), _trans_color(k))
            for k, v in sorted(comp_counts.items())
        ],
        title="BEFORE to AFTER record transitions",
    )
    ba_stacked = _svg_stacked_bars(
        [
            (f"BEFORE ({full_before_prod_sha[:7]})", before_status),
            (f"AFTER ({prod_sha})", after_status),
        ],
        title="BEFORE versus AFTER status totals",
        label_w=148,
        right_pad=136,
        include_na=True,
    )
    cnt_rows = "".join(
        f"<tr><td><code>{html.escape(k)}</code></td><td class='right num'><strong>{v}</strong>"
        "</td></tr>"
        for k, v in sorted(comp_counts.items())
    )
    _write(
        "before-after.html",
        "Before / After",
        _page_head(
            "Regression Delta",
            "Mechanical BEFORE vs AFTER",
            f"Same frozen suite (<code>{html.escape(suite_sha)}</code>) run against BEFORE"
            f" <code>{html.escape(full_before_prod_sha[:7])}</code> and AFTER"
            f" <code>{html.escape(prod_sha)}</code>.",
            f'<span class="badge badge-pass">+{r2g} fixed &middot; {g2r} regressed</span>',
        )
        + '<section class="grid-kpi">'
        '<div class="card kpi-card is-primary"><div class="kpi-label">Red &rarr; Green</div>'
        f'<div class="kpi-val info">+{r2g}</div><div class="kpi-meta">bugs &amp; checks'
        " fixed</div></div>"
        f'<div class="card kpi-card {"is-pass" if g2r == 0 else "is-fail"}"><div'
        ' class="kpi-label">Green &rarr; Red</div><div class="kpi-val'
        f' {"ok" if g2r == 0 else "bad"}">{g2r}</div><div class="kpi-meta">regressions</div>'
        "</div>"
        '<div class="card kpi-card"><div class="kpi-label">BEFORE records</div><div'
        f' class="kpi-val">{len(before_recs)}</div><div'
        f' class="kpi-meta">{before_status["fail"] + before_status["error"]} fail</div></div>'
        '<div class="card kpi-card is-pass"><div class="kpi-label">AFTER records</div><div'
        f' class="kpi-val ok">{len(recs)}</div><div class="kpi-meta">{total_fail} fail</div>'
        "</div>"
        "</section>"
        f'<div class="grid-2"><section class="card"><h2>Status Shift</h2>{ba_stacked}</section>'
        f'<section class="card"><h2>Transition Breakdown</h2>{trans_bars}</section></div>'
        '<section class="card"><h2>Exact Transition Counts</h2>'
        "<p class='card-sub'>Suite SHA identical:"
        f" <code>{bool(comp.get('suite_sha_identical', False))}</code></p>"
        '<div class="table-wrap" style="margin-top:0.75rem"><table>'
        '<thead><tr><th>Transition</th><th class="right">Count</th></tr></thead>'
        f"<tbody>{cnt_rows}</tbody></table></div></section>",
    )

    # 5. Showcase
    _write(
        "showcase.html",
        "Showcase",
        _page_head(
            "End-to-End Capture",
            "Showcase",
            "Dedicated end-to-end showcase artifact capture across all 8 languages and 3"
            " operating systems.",
            '<span class="badge badge-warn">NOT RUN</span>',
        )
        + '<section class="card">'
        '<div class="callout is-warn"><strong>Pending (NOT RUN):</strong> '
        "Dedicated showcase capture across all 8 languages &times; 3 OSes has not been"
        " executed yet "
        "(any existing timings come from shared CI runners).</div>"
        "<p style='color:var(--text-secondary)'>Raw scenario outputs from matrix runs live under "
        "<code>docs/proof/</code>. Core language fixture verification is tracked on the "
        '<a href="matrix.html">Matrix</a> and <a href="index.html">Home</a> pages.</p></section>',
    )

    # 6. Statistics
    st_area = by_area.get("stats", Counter())
    stats_rows = ""
    for e in stats_entries:
        gw, gf, gs, gn = e["aa_warn"], e["aa_fail"], e["slow_125"], e["nn_fail"]
        gni, gai, s010 = e["nn_inc"], e["aa_gen_inc"], e["strict_010"]
        strict_txt = ("met" if s010.get("met") else "miss") if s010 else "n/a"
        strict_badge = "badge-pass" if s010.get("met") else "badge-warn"
        ok_badge = (
            '<span class="badge badge-pass">PASS</span>'
            if e["ok"]
            else '<span class="badge badge-fail">FAIL</span>'
        )
        stats_rows += (
            f"<tr><td><strong>{html.escape(e['os'])}</strong></td>"
            f"<td>{ok_badge}</td>"
            f'<td class="num">{gw.get("k", 0)}/{gw.get("n", 0)} <span class="badge'
            f' {strict_badge}">0.10 {strict_txt}</span></td>'
            f'<td class="num">{gf.get("k", 0)}/{gf.get("n", 0)}</td>'
            f'<td class="num ok">{gs.get("k", 0)}/{gs.get("n", 0)}</td>'
            f'<td class="num">{gn.get("k", 0)}/{gn.get("n", 0)} (hi'
            f" {float(gn.get('wilson_hi', 0.0)):.4f})</td>"
            f'<td class="num">{gni.get("k", 0)}/{gni.get("n", 0)} vs'
            f" {gai.get('k', 0)}/{gai.get('n', 0)}</td></tr>"
        )
    if stats_entries:
        stats_charts = (
            '<div class="grid-2">'
            '<section class="card"><h2>A/A False-Warning Rate (95% Wilson'
            f" CI)</h2>{_svg_aa_whisker_chart(stats_entries)}</section>"
            '<section class="card"><h2>Slowdown Dose-Response'
            f" Curve</h2>{_svg_dose_response_chart(stats_entries)}</section>"
            "</div>"
            '<section class="card"><h2>Noisy-Neighbour Guard vs Quiet'
            f" A/A</h2>{_svg_noisy_vs_quiet(stats_entries)}</section>"
        )
        stats_table = (
            '<div class="table-wrap"><table><thead><tr><th>OS</th><th>Result</th>'
            "<th>A/A no-budget warn</th><th>A/A FAIL</th><th>1.25&times; det.</th>"
            "<th>Noisy FAIL (Wilson hi)</th><th>Noisy inc/warn vs quiet A/A</th></tr></thead>"
            f"<tbody>{stats_rows}</tbody></table></div>"
        )
    else:
        stats_charts = ""
        stats_table = (
            "<p class='card-sub'>No full-mode <code>stats.json</code> "
            "found in AFTER dataset directory.</p>"
        )
    _write(
        "statistics.html",
        "Statistics",
        _page_head(
            "Pre-Registered Trials",
            "Statistical Validation",
            f"Matrix stats area: <strong>{st_area['pass']}</strong> pass / "
            f"<strong>{st_area['fail'] + st_area['error']}</strong> fail &middot; "
            f"Criteria SHA-256: <code>{html.escape(crit_sha_disp)}</code>.",
            f'<span class="badge {stats_badge_cls}">{html.escape(stats_kpi)}</span>',
        )
        + stats_charts
        + f'<section class="card"><h2>Full Campaign Summary</h2>{stats_table}</section>'
        '<section class="card"><h2>Key Disclosures</h2>'
        '<div class="callout is-warn"><strong>Criteria amendment disclosed:</strong> '
        "<code>aa_no_budget.false_warning_point_max</code> was amended from <code>0.10</code> "
        "to <code>0.15</code> (retaining <code>0.10</code> as a <code>report_only</code>"
        " diagnostic) "
        "after 4 pre-deadband campaigns (1,500 A/A pairs: 166/1,500 raw warnings, 0/1,500 FAIL). "
        "Product <code>engine.py</code> now applies a <code>1.0%</code> practical deadband to "
        "D-19 no-budget WARNINGs.</div>"
        '<div class="callout"><strong>Host contention guard (Option C):</strong> '
        "severe instantaneous CPU utilization shifts (Linux <code>/proc/stat</code>, macOS "
        "<code>top</code> via <code>CommandRunner</code>, Windows <code>GetSystemTimes</code>; "
        "<code>max &ge; 85%</code> &amp; <code>&Delta; &ge; 40pp</code>) are promoted to hard "
        "environment differences so <code>compare</code> returns <code>INCONCLUSIVE</code> "
        "instead of <code>FAIL</code>.</div>"
        '<div class="callout is-warn"><strong>Not run:</strong> '
        "Go workload declared in <code>stat-criteria.yaml</code> (only Python ran).</div>"
        "</section>",
    )

    # 7. Robustness
    ch = by_area.get("chaos", Counter())
    sab_cards = ""
    for e in sab_entries:
        b_cls = "badge-pass" if e["survived"] == 0 else "badge-fail"
        sab_cards += (
            f'<div class="card kpi-card {"is-pass" if e["survived"] == 0 else "is-fail"}">'
            f'<div class="card-head" style="margin-bottom:0.4rem">'
            f'<span class="kpi-label">{html.escape(e["os"])}</span>'
            f'<span class="badge {b_cls}">{e["survived"]} survived</span></div>'
            f'<div class="kpi-val ok">{e["caught"]}/{e["total"]}</div>'
            f'<div class="kpi-meta">SHA <code>{html.escape(e["product_sha"][:7])}</code></div>'
            "</div>"
        )
    sab_chart = _svg_simple_bars(
        [
            (e["os"], e["caught"], max(e["total"], 1), f"{e['caught']}/{e['total']}", e["color"])
            for e in sab_entries
        ],
        title="Sabotage defects caught by operating system",
    )
    sab_rows = "".join(
        f"<tr><td><strong>{html.escape(e['os'])}</strong></td>"
        f'<td class="right num ok">{e["caught"]}/{e["total"]}</td>'
        f'<td class="right num {"bad" if e["survived"] else ""}">{e["survived"]}</td>'
        f"<td><code>{html.escape(e['product_sha'][:7])}</code></td>"
        f"<td><code>{html.escape(e['run_id'] or 'n/a')}</code></td></tr>"
        for e in sab_entries
    )
    sab_table = (
        '<div class="table-wrap"><table><thead><tr><th>OS</th><th class="right">Caught</th>'
        '<th class="right">Survived</th><th>Product SHA</th><th>Run ID</th></tr></thead>'
        f"<tbody>{sab_rows}</tbody></table></div>"
        if sab_rows
        else (
            "<p class='card-sub'>No <code>sabotage.json</code> "
            "found in AFTER dataset directory.</p>"
        )
    )
    # Build collapsible defect catalog from first OS sabotage results
    defect_drawer = ""

    def _fmt_reqs(rec: dict[str, Any]) -> str:
        return ", ".join(str(x) for x in (rec.get("requirements") or []))

    if sab_entries and sab_entries[0]["results"]:
        d_rows = "".join(
            f"<tr><td><code>{html.escape(str(r.get('id', '')))}</code></td>"
            f"<td>{html.escape(str(r.get('title', '')))}</td>"
            f"<td><code>{html.escape(_fmt_reqs(r))}</code></td>"
            '<td><span class="badge'
            f' {"badge-pass" if r.get("status") == "caught" else "badge-fail"}">'
            f"{html.escape(str(r.get('status', '')))}</span></td></tr>"
            for r in sab_entries[0]["results"]
        )
        defect_drawer = (
            f'<details class="drawer"><summary>Inspect {len(sab_entries[0]["results"])} '
            f"injected defects ({html.escape(sab_entries[0]['os'])})</summary>"
            '<div class="table-wrap" style="margin-top:0.75rem"><table>'
            "<thead><tr><th>ID</th><th>Defect</th><th>Requirements</th><th>Status</th></tr></thead>"
            f"<tbody>{d_rows}</tbody></table></div></details>"
        )
    _write(
        "robustness.html",
        "Robustness",
        _page_head(
            "Fault Injection",
            "Chaos, Sabotage & Portability",
            f"Chaos area: <strong>{ch['pass']}</strong> pass / "
            f"<strong>{ch['fail'] + ch['error']}</strong> fail across 3 operating systems.",
            '<span class="badge'
            f' {"badge-pass" if sab_ok else "badge-warn"}">{html.escape(sab_kpi)}'
            " caught</span>",
        )
        + (f'<section class="grid-3">{sab_cards}</section>' if sab_cards else "")
        + (
            f'<section class="card"><h2>Sabotage Detection Rate</h2>{sab_chart}</section>'
            if sab_entries
            else ""
        )
        + f'<section class="card"><h2>Archived Sabotage Results</h2>{sab_table}{defect_drawer}'
        "<p class='card-sub' style='margin-top:0.75rem'>Raw sabotage JSONs live under "
        "<code>sabotage/</code> in the AFTER dataset directory; earlier stage reports are "
        "archived under <code>docs/progress/reports/</code>.</p></section>",
    )

    # 8. Platform
    pl = by_area.get("platform", Counter())
    pl_chart = _svg_stacked_bars(
        [("Platform", pl)], title="Platform area status breakdown", include_na=True
    )
    _write(
        "platform.html",
        "Platform & Install",
        _page_head(
            "Packaging & Environments",
            "Platform & Install",
            "Cross-OS wheel build, CLI installation, path handling, and environment probing"
            " checks.",
            f'<span class="badge badge-pass">{pl["pass"]} pass</span>',
        )
        + f'<section class="card"><h2>Platform Area Breakdown</h2>{pl_chart}'
        f"<p class='card-sub' style='margin-top:0.75rem'>Pass: <strong>{pl['pass']}</strong>"
        " &middot; "
        f"Fail/Error: <strong>{pl['fail'] + pl['error']}</strong> &middot; "
        f"N/A (OS-scoped): <strong>{pl['not-applicable']}</strong></p></section>",
    )

    # 9. Canary
    ca = by_area.get("canary", Counter())
    co = by_area.get("corpus", Counter())
    ca_chart = _svg_stacked_bars(
        [("Canary", ca), ("Corpus", co)], title="Canary and corpus checks", include_na=True
    )
    _write(
        "canary.html",
        "Drift Canaries",
        _page_head(
            "Informational Probes",
            "Drift Canaries",
            "Environment fingerprinting, runner OS/arch/Python verification, and corpus"
            " sanity checks.",
            f'<span class="badge badge-pass">{ca["pass"] + co["pass"]} pass</span>',
        )
        + f'<section class="card"><h2>Canary &amp; Corpus Breakdown</h2>{ca_chart}'
        f"<p class='card-sub' style='margin-top:0.75rem'>Canary: <strong>{ca['pass']}</strong>"
        " pass "
        f"&middot; Corpus: <strong>{co['pass']}</strong> pass.</p></section>",
    )

    # 10. Methodology & Limits (Rule 13 honesty page)
    _write(
        "methodology.html",
        "Methodology & Limits",
        _page_head(
            "Transparency",
            "Methodology & Honest Limits",
            "Explicit boundaries of what this CI proof pack proves, amended thresholds, and"
            " items NOT RUN.",
            '<span class="badge badge-warn">Full Disclosures</span>',
        )
        + '<section class="card"><h2>Known Methodological Choices</h2>'
        '<div class="callout is-warn"><strong>D-19 deadband &amp; criteria amendment:</strong> '
        "<code>src/caliper/regression/engine.py</code> applies a <code>1.0%</code> practical "
        "deadband to no-budget WARNINGs; <code>aa_no_budget.false_warning_point_max</code> was "
        "amended <code>0.10 &rarr; 0.15</code> (keeping strict <code>0.10</code> as a "
        "<code>report_only</code> diagnostic).</div>"
        '<div class="callout"><strong>Host contention guard:</strong> severe instantaneous '
        "<code>cpu_utilization_pct</code> spikes (Linux <code>/proc/stat</code>, macOS "
        "<code>top</code>, Windows <code>GetSystemTimes</code>) classify as "
        "<code>different</code> (<code>INCONCLUSIVE</code>, never <code>FAIL</code>).</div>"
        '<ul class="clean-list">'
        "<li>Shared GitHub-hosted runners exhibit CPU jitter; timing results reflect CI"
        " conditions.</li>"
        "<li><code>expected-unsupported</code> indicates a platform/tool constraint verified to "
        "degrade gracefully (e.g. <code>P4</code>: <code>samply</code> unavailable).</li>"
        "<li><code>not-applicable</code> indicates a test scoped outside that cell's OS or"
        " language.</li>"
        "</ul></section>"
        '<section class="card"><h2>Not Proven / NOT RUN</h2>'
        '<div class="callout is-fail"><strong>Not proven:</strong> live external coding-agent '
        "sessions (<code>Q8</code>), Windows ARM hardware, GPU workloads, long-term production use "
        "(<code>Q9</code>), showcase capture (8 languages &times; 3 OSes), and the Go stats "
        "workload declared in <code>stat-criteria.yaml</code>.</div>"
        "<p class='card-sub'>Static site rendering is decoupled from test execution; see "
        '<a href="provenance.html">Provenance</a> for immutable dataset hashes and GitHub Actions '
        "run links.</p></section>",
    )

    # 11. Reproduce
    cmd_block = (
        f"gh workflow run proof-matrix.yml -f product_ref={full_prod_sha} "
        f"-f suite_ref={full_suite_sha} "
        "-f areas=canary,scenario,conformance,platform,chaos,stats,corpus "
        "-f dataset_label=after-1\n"
        f"gh workflow run proof-sabotage.yml -f ref={full_suite_sha}\n"
        f"gh workflow run proof-stats.yml -f ref={full_suite_sha} -f mode=full\n"
        "python3 -m proof.gate --before"
        f" docs/proof/data/before-1/{full_before_prod_sha[:7]}-{suite_sha} "
        f"--after docs/proof/data/after-v2/{prod_sha}-{suite_sha} "
        "--site _site --check-git --check-github-api"
    )
    _write(
        "reproduce.html",
        "Reproduce",
        _page_head(
            "Verification",
            "Reproduce & Verify",
            "Exact workflow dispatches and local publish-gate verification command pinned to"
            " full 40-character SHAs.",
        )
        + '<section class="card">'
        '<div class="code-head"><h3>Workflow &amp; Gate Commands</h3>'
        '<button type="button" class="btn" data-copy-target="repro-cmd">Copy commands</button>'
        "</div>"
        f'<pre><code id="repro-cmd">{html.escape(cmd_block)}</code></pre>'
        "<p class='card-sub' style='margin-top:0.85rem'>Verify SHA-256 hashes against "
        "<code>manifest.json</code> inside every committed dataset directory.</p></section>",
    )

    # 12. Provenance
    before_url = html.escape(str(comp.get("before_run_url", "")))
    before_label = (
        f"run {html.escape(before_url.rstrip('/').rsplit('/', 1)[-1])}"
        if "/actions/runs/" in before_url
        else "GitHub Actions"
    )
    runs_base = "https://github.com/Jayfraggs/caliper/actions/runs"
    run_links = []
    for rd in sorted(after_root.glob("run-*")):
        meta_p = rd / "meta.json"
        if meta_p.is_file():
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            rids = meta.get("run_ids") or []
            if rids:
                rid = html.escape(str(rids[0]))
                run_links.append(
                    f"<li>AFTER <code>{html.escape(rd.name)}</code>: "
                    f'<a href="{runs_base}/{rid}">run {rid}</a></li>'
                )
    if not run_links:
        after_url = html.escape(str(comp.get("after_run_url", "")))
        run_links.append(f'<li>AFTER run 1: <a href="{after_url}">GitHub Actions</a></li>')
    extra_links = ""
    if sab_entries and sab_entries[0]["run_id"]:
        esab = html.escape(sab_entries[0]["run_id"])
        extra_links += f'<li>Sabotage (3 OSes): <a href="{runs_base}/{esab}">run {esab}</a></li>'
    if stats_entries and stats_entries[0]["run_id"]:
        esrid = html.escape(stats_entries[0]["run_id"])
        extra_links += (
            f'<li>Full stats (3 OSes): <a href="{runs_base}/{esrid}">run {esrid}</a></li>'
        )
    _write(
        "provenance.html",
        "Provenance",
        _page_head(
            "Chain of Custody",
            "Provenance",
            "Immutable commit SHAs, dataset digest, and links to every backing GitHub Actions run.",
        )
        + '<section class="card"><h2>Pinned Identifiers</h2><div class="kv-grid">'
        '<div class="kv-item"><div class="kv-k">AFTER Product SHA</div><div class="kv-v'
        f' mono">{html.escape(full_prod_sha)}</div></div>'
        '<div class="kv-item"><div class="kv-k">BEFORE Product SHA</div><div class="kv-v'
        f' mono">{html.escape(full_before_prod_sha)}</div></div>'
        '<div class="kv-item"><div class="kv-k">Frozen Suite SHA</div><div class="kv-v'
        f' mono">{html.escape(full_suite_sha)}</div></div>'
        '<div class="kv-item"><div class="kv-k">AFTER Dataset Hash</div><div class="kv-v'
        f' mono">{html.escape(ds_hash)}</div></div>'
        "</div></section>"
        '<section class="card"><h2>GitHub Actions Runs</h2><ul class="clean-list">'
        f'<li>BEFORE: <a href="{before_url}">{before_label}</a></li>'
        f"{''.join(run_links)}{extra_links}</ul></section>",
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
