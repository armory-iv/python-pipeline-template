# Python Pipeline Template — Design Spec

**Date:** 2026-04-15  
**Status:** Approved

---

## Overview

A cookiecutter template for general-purpose Python automation pipelines. The generated project exposes a `click` CLI entrypoint, renders output with `rich`, and includes a launchd-based local scheduler for macOS. Internally, pipelines are composed of typed, swappable components following a consistent protocol-based pattern.

This template is intentionally unopinionated about I/O — it stubs the pipeline with a minimal working example and leaves extension to the user.

---

## Cookiecutter Variables

| Variable | Default | Notes |
|---|---|---|
| `project_name` | `""` | Required; validated in post-gen hook |
| `project_slug` | auto-derived | `name.lower().replace(' ', '-').replace('_', '-')` |
| `description` | `"A Python pipeline"` | |
| `author_name` | `"Your Name"` | |
| `author_email` | `"you@example.com"` | |
| `github_username` | `"your-github-username"` | Used in launchd plist label |
| `python_version` | `"3.13"` | |
| `cron_schedule` | `"0 9 * * 1-5"` | 9am weekdays; parsed by post-gen hook into launchd `StartCalendarInterval` |

---

## Repository Layout

```
python-pipeline-template/
  cookiecutter.json
  hooks/
    post_gen_project.py
  {{cookiecutter.project_slug}}/
    ...generated project...
```

---

## Generated Project Layout

```
{{cookiecutter.project_slug}}/
  src/
    __init__.py
    pipeline.py              # click entrypoint
    config.py                # pydantic-settings, reads .env
    console.py               # rich Console singleton
    components/
      __init__.py
      filter/
        __init__.py          # filter(data, fns=_DEFAULT)
        protocol.py          # FilterFn Protocol
        basic.py             # basic_filter stub
      transform/
        __init__.py          # transform(data, fns=_DEFAULT)
        protocol.py          # TransformFn Protocol
        basic.py             # basic_transform stub
  tests/
    __init__.py
    conftest.py
    pipeline_test.py
    components/
      __init__.py
      filter/
        __init__.py
        basic_test.py
      transform/
        __init__.py
        basic_test.py
  scheduler/
    com.{{cookiecutter.github_username}}.{{cookiecutter.project_slug}}.plist
  .claude/
    agents/
      code-reviewer.md
      debugger.md
      security-auditor.md
      test-runner.md
    commands/
      commit.md
      pr.md
      refactor.md
    skills/
      lint-error-fixer.md
    settings.json
  .cursor/
    agents/  (same as .claude/agents/)
    commands/  (same as .claude/commands/)
    rules/
      general.mdc
      python-style.mdc
      testing.mdc
    skills/
      lint-error-fixer/SKILL.md
    hooks.json
  .vscode/
    launch.json
    settings.json
    tasks.json
  .github/
    dependabot.yml
    templates/
      ISSUE_TEMPLATE/bug_report.md
      PULL_REQUEST_TEMPLATE.md
    workflows/
      test.yaml
      release.yaml
      dependabot-auto-merge.yml
      dependabot-auto-update.yml
  .gitignore
  .cursorignore
  .cursorindexingignore
  .dockerignore
  .pre-commit-config.yaml
  pyproject.toml
  justfile
  CLAUDE.md
  CHANGELOG.md
  LICENSE.md
  README.md
  data/.gitkeep
  assets/.gitkeep
```

---

## Component Pattern

Every component under `src/components/` follows a strict three-file structure:

### `protocol.py`
Defines a `Protocol` class specifying the callable signature all implementations must satisfy.

```python
# src/components/filter/protocol.py
from typing import Protocol, Any

class FilterFn(Protocol):
    def __call__(self, data: Any) -> Any: ...
```

### `basic.py`
One or more concrete implementations matching the protocol. These are the stub demonstrations.

```python
# src/components/filter/basic.py
from typing import Any

def basic_filter(data: Any) -> Any:
    """Identity filter — returns data unchanged."""
    return data
```

### `__init__.py`
Exports an orchestrator function (same name as the component directory). Accepts `data` and an optional `fns` sequence defaulting to `_DEFAULT`. Applies each function sequentially — the output of one becomes the input of the next.

```python
# src/components/filter/__init__.py
from collections.abc import Sequence
from typing import Any

from src.components.filter.basic import basic_filter
from src.components.filter.protocol import FilterFn

_DEFAULT: Sequence[FilterFn] = [basic_filter]

def filter(data: Any, fns: Sequence[FilterFn] = _DEFAULT) -> Any:
    for fn in fns:
        data = fn(data)
    return data
```

**Usage in `pipeline.py`:**
```python
from src.components.filter import filter
from src.components.transform import transform

result = transform(filter(raw))
```

**To add a new implementation:** create a new `.py` file in the component directory implementing a function that matches the protocol, then add it to `_DEFAULT` or pass it explicitly.

**To add a new component:** create a new directory under `src/components/` with the same three-file structure.

---

## CLI Design (`pipeline.py`)

Entry point registered in `pyproject.toml` as `pipeline = "src.pipeline:cli"`.

```
pipeline run [OPTIONS]
  --input   PATH or URL   Optional input source
  --output  PATH          Optional output destination
  --dry-run               Log what would happen; no side effects
```

The stub implementation:
1. Prints a Rich panel confirming pipeline start (with resolved options)
2. Calls `filter(data)` → `transform(data)` on a placeholder value
3. Prints a Rich panel confirming completion
4. Respects `--dry-run` by skipping any write/side-effect calls

---

## Scheduling (launchd)

### Plist

Located at `scheduler/com.{{cookiecutter.github_username}}.{{cookiecutter.project_slug}}.plist`.

The post-gen hook parses `cron_schedule` (5-field cron syntax) and converts it to a launchd `StartCalendarInterval` dict. Supported: specific values and `*` (any). Not supported: ranges (`1-5` in minute/hour fields), step values (`*/2`), lists (`1,3,5`). Weekday ranges like `1-5` in field 5 (day-of-week) are supported as a special case via multiple `StartCalendarInterval` entries. Stdout/stderr are logged to `~/Library/Logs/{{cookiecutter.project_slug}}/`.

The plist invokes `uv run pipeline run` from the project directory using an absolute path set at generation time.

### `justfile` scheduling commands

| Command | Action |
|---|---|
| `just schedule` | Copy plist to `~/Library/LaunchAgents/`, run `launchctl load` |
| `just unschedule` | `launchctl unload`, remove plist from `~/Library/LaunchAgents/` |
| `just schedule-status` | `launchctl list \| grep {{cookiecutter.project_slug}}` |
| `just logs` | `tail -f ~/Library/Logs/{{cookiecutter.project_slug}}/stdout.log` |

---

## `justfile` Commands

| Command | Action |
|---|---|
| `just install` | `uv sync --all-groups` |
| `just run` | `uv run pipeline run` |
| `just lint` | `uv run pre-commit run --all-files` |
| `just test` | `uv run pytest tests/ -v --cov=src --cov-report=term-missing` |
| `just coverage` | `uv run coverage run -m pytest tests/ -v --cov=src --cov-report=html` |
| `just version-check` | `uv run cz bump --dry-run --yes \|\| [ $? -eq 21 ]` |
| `just schedule` | Install and load launchd plist |
| `just unschedule` | Unload and remove launchd plist |
| `just schedule-status` | Check if job is loaded |
| `just logs` | Tail stdout log |

---

## Dependencies

### Runtime
```toml
dependencies = [
    "click>=8.1.0",
    "rich>=14.0.0",
    "pydantic-settings>=2.13.0",
]
```

### Dev / Test
```toml
[dependency-groups]
test = [
    "pytest>=9.0.2",
    "pytest-mock>=3.15.1",
    "hypothesis>=6.151.6",
    "pytest-cov>=7.0.0",
]
dev = [
    { include-group = "test" },
    "ruff>=0.15.0",
    "pre-commit>=4.5.1",
    "mypy>=1.19.1",
    "commitizen>=4.13.7",
]
```

---

## `CLAUDE.md` Rules

Extends the FastAPI template's CLAUDE.md with two new sections:

### CLI (applies to `src/pipeline.py`)
- This project uses `click` for CLI argument and option parsing
- The `cli` group is the entrypoint; subcommands are decorated with `@cli.command()`
- Pass click context or options explicitly into components — do not read from env inside components

### Components (applies to `src/components/**`)
- Each component lives in its own directory under `src/components/` with three files: `protocol.py`, `basic.py`, `__init__.py`
- `protocol.py` defines a `Protocol` class specifying the callable signature
- `basic.py` holds concrete implementations matching the protocol
- `__init__.py` exports an orchestrator function (named after the component) that applies a `fns` sequence sequentially, defaulting to `_DEFAULT`
- To add an implementation: create a new `.py` file matching the protocol, add to `_DEFAULT` or pass explicitly
- To add a component: create a new directory with the same three-file structure

---

## `post_gen_project.py` Hook Responsibilities

1. Validate `project_name` is non-empty
2. Parse `cron_schedule` into launchd `StartCalendarInterval` and write the final plist
3. Write MIT `LICENSE.md` with current year and author
4. `git init && git add .`
5. Print next steps:
   ```
   cd {{project_slug}}
   uv sync
   just lint
   just test
   just run
   # To schedule: just schedule
   ```

---

## Files Copied Verbatim from FastAPI Template

- `.claude/` (all files)
- `.cursor/` (all files)
- `.vscode/` (all files)
- `.github/workflows/test.yaml`, `release.yaml`, `dependabot-auto-merge.yml`, `dependabot-auto-update.yml`
- `.github/templates/` (PR + issue templates)
- `.github/dependabot.yml`
- `.gitignore`, `.cursorignore`, `.cursorindexingignore`, `.dockerignore`
- `CHANGELOG.md`
- `data/.gitkeep`, `assets/.gitkeep`

## Files Adapted from FastAPI Template

- `pyproject.toml` — updated deps, added `[project.scripts]`, removed FastAPI/HTTP deps
- `.pre-commit-config.yaml` — removed FastAPI mypy additional_dependencies
- `CLAUDE.md` — added CLI and Components sections, removed FastAPI references
- `justfile` — replaced server commands with pipeline + scheduling commands
- `hooks/post_gen_project.py` — added cron parsing, updated next-steps message
- `README.md` — pipeline-specific usage docs
