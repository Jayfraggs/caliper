# Installing Caliper

## Python Toolkit (`caliper-perf`)

Caliper requires **Python 3.11 or newer** (`typer>=0.12.5`, `pydantic>=2.5.3`, `pyyaml>=6.0.1`).

### From source (development)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
caliper --version
```

### From a built wheel

```bash
python -m build
pip install dist/caliper_perf-*.whl
caliper --version
```

> **Note on package name (D-05):** The PyPI distribution name is `caliper-perf` (because `caliper` is already taken on PyPI), while the Python import package and CLI command are `caliper`. Do not install both `caliper` and `caliper-perf` into the same environment, as their import package names may collide.

## Agent Skill (`skills/caliper/`)

The Markdown Agent Skill in [skills/caliper/](../skills/caliper/SKILL.md) has zero runtime dependencies and can be installed standalone by copying `skills/caliper/` into your coding agent's skills directory as `caliper/`. See [README.md](../README.md#installing-the-skill) for per-agent paths.
