"""Post-generation hook.

Responsibilities:
1. Validate project_name is non-empty.
2. Parse cron_schedule and write launchd plist to scheduler/.
3. Write MIT LICENSE.md with current year.
4. Initialise git repo and stage all files.
5. Print next steps.

Cron parsing supports: specific integer values and '*'.
Weekday ranges (e.g. '1-5') expand to one StartCalendarInterval entry per value.
Step values (*/2) and comma-lists (1,3) are not supported.
"""
from __future__ import annotations

import datetime
import shutil
import subprocess
import sys
from pathlib import Path

AUTHOR_NAME = "{{cookiecutter.author_name}}"
PROJECT_NAME = "{{cookiecutter.project_name}}"
PROJECT_SLUG = "{{cookiecutter.project_slug}}"
GITHUB_USERNAME = "{{cookiecutter.github_username}}"
CRON_SCHEDULE = "{{cookiecutter.cron_schedule}}"

MIT_LICENSE = """\
MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

_FIELD_NAMES = ["Minute", "Hour", "Day", "Month"]


def _find_uv() -> str:
    """Resolve the absolute path to the uv executable.

    Raises RuntimeError if uv is not found — uv is required to use the project.
    """
    uv = shutil.which("uv")
    if uv is None:
        msg = "uv not found on PATH; install uv (https://docs.astral.sh/uv/) before generating a project"
        raise RuntimeError(msg)
    return uv


def _parse_cron(cron: str) -> list[dict[str, int]]:
    """Convert a 5-field cron string to a list of StartCalendarInterval dicts.

    Supported: specific integer values and '*' (any).
    Special case: weekday ranges like '1-5' expand to one entry per weekday.
    """
    fields = cron.strip().split()
    if len(fields) != 5:
        msg = f"Expected 5-field cron expression, got: {cron!r}"
        raise ValueError(msg)

    minute, hour, day, month, weekday = fields

    base: dict[str, int] = {}
    for value, name in zip([minute, hour, day, month], _FIELD_NAMES):
        if value != "*":
            base[name] = int(value)

    if weekday == "*":
        return [base.copy()]

    if "-" in weekday:
        start, end = weekday.split("-", 1)
        return [{**base, "Weekday": wd} for wd in range(int(start), int(end) + 1)]

    return [{**base, "Weekday": int(weekday)}]


def _dict_xml(d: dict[str, int], indent: str) -> str:
    """Render a single StartCalendarInterval dict as XML."""
    lines = [f"{indent}<dict>"]
    for k, v in d.items():
        lines += [f"{indent}\t<key>{k}</key>", f"{indent}\t<integer>{v}</integer>"]
    lines.append(f"{indent}</dict>")
    return "\n".join(lines)


def _interval_xml(entries: list[dict[str, int]]) -> str:
    """Render the StartCalendarInterval XML block (single dict or array)."""
    if len(entries) == 1:
        return f"\t<key>StartCalendarInterval</key>\n{_dict_xml(entries[0], chr(9))}"
    dicts = "\n".join(_dict_xml(e, "\t\t") for e in entries)
    return f"\t<key>StartCalendarInterval</key>\n\t<array>\n{dicts}\n\t</array>"


def write_plist() -> None:
    """Generate the launchd plist in scheduler/."""
    entries = _parse_cron(CRON_SCHEDULE)
    if not entries:
        msg = f"Cron weekday range produced no entries: {CRON_SCHEDULE!r}"
        raise ValueError(msg)
    interval = _interval_xml(entries)
    project_dir = Path.cwd().resolve()
    log_dir = Path.home() / "Library" / "Logs" / PROJECT_SLUG
    label = f"com.{GITHUB_USERNAME}.{PROJECT_SLUG}"

    plist = "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"'
        ' "http://www.apple.com/DTDs/PropertyList-1.0.dtd">',
        '<plist version="1.0">',
        "<dict>",
        "\t<key>Label</key>",
        f"\t<string>{label}</string>",
        "\t<key>ProgramArguments</key>",
        "\t<array>",
        f"\t\t<string>{_find_uv()}</string>",
        "\t\t<string>run</string>",
        "\t\t<string>pipeline</string>",
        "\t\t<string>run</string>",
        "\t</array>",
        "\t<key>WorkingDirectory</key>",
        f"\t<string>{project_dir}</string>",
        "\t<key>StandardOutPath</key>",
        f"\t<string>{log_dir}/stdout.log</string>",
        "\t<key>StandardErrorPath</key>",
        f"\t<string>{log_dir}/stderr.log</string>",
        interval,
        "\t<key>RunAtLoad</key>",
        "\t<false/>",
        "</dict>",
        "</plist>",
        "",
    ])

    plist_path = Path("scheduler") / f"{label}.plist"
    plist_path.parent.mkdir(exist_ok=True)
    plist_path.write_text(plist)


def write_license() -> None:
    """Write MIT LICENSE.md with current year."""
    year = datetime.date.today().year
    Path("LICENSE.md").write_text(MIT_LICENSE.format(year=year, author=AUTHOR_NAME))


def init_git() -> None:
    """Initialise git repository and stage all files."""
    subprocess.run(["git", "init"], check=True)
    subprocess.run(["git", "add", "."], check=True)


def print_next_steps() -> None:
    print(f"""
\033[32m✔\033[0m  Project "{PROJECT_NAME}" generated successfully!

Next steps:
  cd {PROJECT_SLUG}
  uv sync
  just lint
  just test
  just run

To schedule the pipeline (macOS):
  just schedule         # install and activate launchd job
  just schedule-status  # verify it's running
  just logs             # tail stdout
  just unschedule       # remove the job
""")


def main() -> None:
    if not PROJECT_NAME.strip():
        print("Error: project_name cannot be empty.", file=sys.stderr)
        sys.exit(1)
    try:
        write_plist()
        write_license()
        init_git()
        print_next_steps()
    except (subprocess.CalledProcessError, ValueError, RuntimeError) as e:
        print(f"Error during post-generation setup: {e}", file=sys.stderr)
        sys.exit(1)


main()
