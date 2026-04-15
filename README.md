# python-pipeline-template

A cookiecutter template for general-purpose Python automation pipelines.

## Features

- `click` CLI with `run` command and `--input`, `--output`, `--dry-run` options
- `rich` output rendering via a shared `Console` singleton
- Composable component architecture (`filter` → `transform`) with Protocol-based typing
- macOS launchd scheduler (`just schedule` / `just unschedule`)
- Full dev toolchain: uv, ruff, mypy, pre-commit, pytest, commitizen
- GitHub Actions CI: test on PR, auto-bump version on merge to main

## Requirements

- [cookiecutter](https://cookiecutter.readthedocs.io/) >= 2.0
- [uv](https://docs.astral.sh/uv/)
- [just](https://just.systems/)

## Usage

```bash
cookiecutter gh:your-github-username/python-pipeline-template
```

### Variables

| Variable | Default | Description |
|---|---|---|
| `project_name` | *(required)* | Human-readable project name |
| `project_slug` | auto-derived | Directory name and package name |
| `description` | `"A Python pipeline"` | Short project description |
| `author_name` | `"Your Name"` | |
| `author_email` | `"you@example.com"` | |
| `github_username` | `"your-github-username"` | Used in launchd plist label |
| `python_version` | `"3.13"` | |
| `cron_schedule` | `"0 9 * * 1-5"` | 5-field cron; when to run the pipeline |

### Cron schedule support

The `cron_schedule` supports specific integer values and `*`. Weekday ranges (e.g. `1-5`) expand to multiple launchd entries. Step values (`*/2`) and lists (`1,3`) are not supported.

## After Generation

```bash
cd <project-slug>
uv sync
just lint
just test
just run

# When ready to schedule:
just schedule
just schedule-status
just logs
```

## Adding a Component

See the generated project's `CLAUDE.md` for the three-file component pattern.
