"""Derived Markdown and JSON report generation (L8)."""

from caliper.reporting.generator import (
    REPORT_SCHEMA_VERSION,
    ReportKind,
    generate_report,
    render_github_summary,
)

__all__ = [
    "REPORT_SCHEMA_VERSION",
    "ReportKind",
    "generate_report",
    "render_github_summary",
]
