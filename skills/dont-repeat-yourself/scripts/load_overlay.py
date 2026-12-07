#!/usr/bin/env python3
"""Load a pytest-skills project overlay and fill built-in defaults.

Discovery stops at the first hit:

1. ``pytest-skills.yaml`` or ``.pytest-skills.yaml`` at the git root
2. ``[tool.pytest-skills]`` in ``pyproject.toml`` at that root
3. A ``## Pytest skills`` section in ``AGENTS.md`` whose first fenced block is YAML

The loader has no third-party dependencies. Its YAML support covers the overlay
schema (mappings, lists, scalars, nested blocks), not a general YAML dialect.

Exit status is 0 when the project was read, 1 when the overlay file is invalid.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

# Names the skills never change, even when a project has no overlay file.
# Overlay ``never_rename`` entries are added to this list, not a replacement.
BUILTIN_NEVER_RENAME = [
    "published package exports",
    "public API routes and fields",
    "database tables and columns",
    "serialized keys",
    "event names",
    "environment variables",
    "config keys",
    "CLI flags",
    "names required by a framework the project does not own",
]

# Starting budgets, in milliseconds. A skill measures before it treats these
# as met: a real database that cannot do 50 ms is reported, not relabelled.
DEFAULT_SPEED_BUDGETS_MS = {
    "pure_function": 5,
    "service_fakes": 5,
    "service_or_db_real": 50,
    "http_endpoint": 100,
    "file_setup": 100,
    "browser": 3000,
}

DEFAULT_SUITE_CPU_INCREASE_MAX = 0.25

OVERLAY_FILENAMES = ("pytest-skills.yaml", ".pytest-skills.yaml")


class OverlayError(Exception):
    """The overlay file was found but could not be parsed."""


def find_project_root(start: Path) -> Path:
    """Return the nearest git root at or above ``start``, else ``start`` itself."""
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    return current


def _strip_inline_comment(line: str) -> str:
    in_single = False
    in_double = False
    for index, char in enumerate(line):
        if char == "'" and not in_double:
            in_single = not in_single
        elif char == '"' and not in_single:
            in_double = not in_double
        elif char == "#" and not in_single and not in_double:
            return line[:index]
    return line


def parse_scalar(text: str) -> Any:
    """Parse one overlay scalar. Quoted text is returned unchanged."""
    value = text.strip()
    if value in ("", "null", "~", "Null", "NULL"):
        return None
    if value in ("true", "True", "TRUE"):
        return True
    if value in ("false", "False", "FALSE"):
        return False
    if value == "[]":
        return []
    if value == "{}":
        return {}
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    if re.fullmatch(r"-?\d+", value):
        return int(value)
    if re.fullmatch(r"-?\d+\.\d+", value):
        return float(value)
    return value


def parse_overlay_yaml(text: str) -> Any:
    """Parse the YAML subset used by pytest-skills overlays."""
    prepared: list[tuple[int, str]] = []
    for line_number, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw:
            raise OverlayError(f"line {line_number}: tabs are not allowed; indent with spaces")
        content = _strip_inline_comment(raw).rstrip()
        if not content.strip():
            continue
        indent = len(content) - len(content.lstrip(" "))
        prepared.append((indent, content.strip()))

    if not prepared:
        return {}

    value, index = _parse_block(prepared, 0)
    if index != len(prepared):
        raise OverlayError("could not parse the whole overlay; check indentation")
    return value


def _parse_block(lines: list[tuple[int, str]], index: int) -> tuple[Any, int]:
    indent, content = lines[index]
    if content.startswith("- "):
        return _parse_list(lines, index, indent)
    return _parse_mapping(lines, index, indent)


def _parse_mapping(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[dict[str, Any], int]:
    result: dict[str, Any] = {}
    while index < len(lines):
        current_indent, content = lines[index]
        if current_indent < indent:
            break
        if current_indent > indent:
            raise OverlayError(f"unexpected indent before {content!r}")
        if content.startswith("- "):
            raise OverlayError(f"expected a mapping entry, found a list item: {content!r}")
        if ":" not in content:
            raise OverlayError(f"expected 'key: value', found {content!r}")
        key, _, rest = content.partition(":")
        key = key.strip()
        if not key:
            raise OverlayError("a mapping key is empty")
        rest = rest.strip()
        index += 1
        if rest in ("", "|", ">"):
            if index < len(lines) and lines[index][0] > indent:
                child, index = _parse_block(lines, index)
                result[key] = child
            else:
                result[key] = None
        else:
            result[key] = parse_scalar(rest)
    return result, index


def _parse_list(lines: list[tuple[int, str]], index: int, indent: int) -> tuple[list[Any], int]:
    result: list[Any] = []
    while index < len(lines):
        current_indent, content = lines[index]
        if current_indent < indent or not content.startswith("- "):
            break
        if current_indent > indent:
            raise OverlayError(f"unexpected indent before {content!r}")
        item_text = content[2:].strip()
        index += 1
        if item_text == "":
            if index < len(lines) and lines[index][0] > indent:
                child, index = _parse_block(lines, index)
                result.append(child)
            else:
                result.append(None)
            continue
        if _starts_mapping_entry(item_text):
            key, _, rest = item_text.partition(":")
            item: dict[str, Any] = {}
            rest = rest.strip()
            index = _assign_mapping_value(lines, index, indent, item, key.strip(), rest)
            while index < len(lines):
                next_indent, next_content = lines[index]
                if next_indent <= indent or next_content.startswith("- "):
                    break
                if ":" not in next_content:
                    raise OverlayError(f"expected 'key: value' inside a list item, found {next_content!r}")
                child_key, _, child_rest = next_content.partition(":")
                index += 1
                index = _assign_mapping_value(
                    lines, index, next_indent, item, child_key.strip(), child_rest.strip()
                )
            result.append(item)
        else:
            result.append(parse_scalar(item_text))
    return result, index


def _starts_mapping_entry(text: str) -> bool:
    if text[0] in ("'", '"'):
        return False
    return ":" in text


def _assign_mapping_value(
    lines: list[tuple[int, str]],
    index: int,
    indent: int,
    item: dict[str, Any],
    key: str,
    rest: str,
) -> int:
    if rest in ("", "|", ">"):
        if index < len(lines) and lines[index][0] > indent:
            child, index = _parse_block(lines, index)
            item[key] = child
        else:
            item[key] = None
    else:
        item[key] = parse_scalar(rest)
    return index


def _read_agents_overlay(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    match = re.search(r"^## Pytest skills\s*$", text, flags=re.MULTILINE)
    if not match:
        return None
    fenced = re.search(r"```ya?ml\s*\n(.*?)```", text[match.end() :], flags=re.DOTALL)
    if not fenced:
        raise OverlayError(f"{path}: '## Pytest skills' has no fenced yaml block")
    parsed = parse_overlay_yaml(fenced.group(1))
    if not isinstance(parsed, dict):
        raise OverlayError(f"{path}: the Pytest skills block must be a mapping")
    return parsed


def discover_raw(root: Path) -> tuple[dict[str, Any], str | None]:
    """Return ``(overlay, source)``. ``source`` is None when nothing was found."""
    for name in OVERLAY_FILENAMES:
        path = root / name
        if path.is_file():
            parsed = parse_overlay_yaml(path.read_text(encoding="utf-8"))
            if not isinstance(parsed, dict):
                raise OverlayError(f"{path}: the overlay must be a mapping")
            return parsed, name

    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        tool = data.get("tool")
        if isinstance(tool, dict) and isinstance(tool.get("pytest-skills"), dict):
            return tool["pytest-skills"], "pyproject.toml [tool.pytest-skills]"

    agents = _read_agents_overlay(root / "AGENTS.md")
    if agents is not None:
        return agents, "AGENTS.md ## Pytest skills"
    return {}, None


def _as_mapping(value: Any, label: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise OverlayError(f"{label} must be a mapping")
    return value


def _as_list(value: Any, label: str) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise OverlayError(f"{label} must be a list")
    return value


def detect_commands(root: Path) -> dict[str, str | None]:
    """Guess commands from the repo. A missing tool is left unset, not invented."""
    found: dict[str, str | None] = {}
    makefile = root / "Makefile"
    if makefile.is_file():
        targets = set(re.findall(r"^([A-Za-z0-9_.-]+):", makefile.read_text(encoding="utf-8"), re.M))
        if "test" in targets:
            found["tests"] = "make test"
            found["suite"] = "make test"
        if "checks" in targets:
            found["checks"] = "make checks"
        elif "lint" in targets:
            found["checks"] = "make lint"
        if "format" in targets:
            found["format"] = "make format"

    pyproject_text = ""
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        pyproject_text = pyproject.read_text(encoding="utf-8")
    uses_uv = (root / "uv.lock").is_file() or bool(re.search(r"(?m)^\[tool\.uv", pyproject_text))
    runner = "uv run pytest" if uses_uv else "pytest"
    checker = "uv run ruff check ." if uses_uv else "ruff check ."
    formatter = "uv run ruff format" if uses_uv else "ruff format"

    found.setdefault("tests", f"{runner} {{path}}")
    found.setdefault("suite", runner)
    found.setdefault("checks", checker)
    found.setdefault("format", formatter)

    if "pytest-randomly" in pyproject_text or "pytest_randomly" in pyproject_text:
        prefix = "uv run " if uses_uv else ""
        found["shuffle"] = f"{prefix}pytest -p randomly --randomly-seed=1 {{path}}"
    else:
        found["shuffle"] = None

    if "pytest-xdist" in pyproject_text or "pytest_xdist" in pyproject_text:
        prefix = "uv run " if uses_uv else ""
        found["one_at_a_time"] = f"{prefix}pytest -n 0 {{path}}"
    else:
        found["one_at_a_time"] = None
    return found


def find_glossary(root: Path) -> str | None:
    """Return a glossary path relative to ``root``, or None when the project has none."""
    for relative in ("GLOSSARY.md", "docs/glossary.md", "docs/GLOSSARY.md"):
        if (root / relative).is_file():
            return relative
    docs = root / "docs"
    if not docs.is_dir():
        return None
    for path in sorted(docs.glob("*.md")):
        if "glossary" in path.name.lower():
            return str(path.relative_to(root))
        head = path.read_text(encoding="utf-8", errors="replace")[:2000].lower()
        if "ubiquitous language" in head:
            return str(path.relative_to(root))
    return None


def resolve_overlay(raw: dict[str, Any], root: Path, source: str | None) -> dict[str, Any]:
    """Merge ``raw`` with built-in defaults. Record every key that was filled in."""
    defaults_used: list[str] = []
    commands_raw = _as_mapping(raw.get("commands"), "commands")
    detected = detect_commands(root)
    commands: dict[str, str | None] = {}
    for key in ("checks", "tests", "suite", "format", "shuffle", "one_at_a_time"):
        if commands_raw.get(key):
            commands[key] = str(commands_raw[key])
        else:
            commands[key] = detected[key]
            label = f"commands.{key}"
            if detected[key] is None:
                label += " (unset: tool not detected)"
            defaults_used.append(label)

    if raw.get("glossary"):
        glossary = str(raw["glossary"])
    else:
        glossary = find_glossary(root)
        defaults_used.append("glossary" if glossary else "glossary (none)")

    extra_never = [str(item) for item in _as_list(raw.get("never_rename"), "never_rename")]
    never_rename = list(BUILTIN_NEVER_RENAME)
    for item in extra_never:
        if item not in never_rename:
            never_rename.append(item)

    tests_raw = _as_mapping(raw.get("tests"), "tests")
    budgets = dict(DEFAULT_SPEED_BUDGETS_MS)
    override = tests_raw.get("speed_budgets_ms")
    if override is not None:
        budgets.update({str(key): value for key, value in _as_mapping(override, "tests.speed_budgets_ms").items()})
    else:
        defaults_used.append("tests.speed_budgets_ms")

    if "suite_cpu_increase_max" in tests_raw:
        suite_cpu = tests_raw["suite_cpu_increase_max"]
    else:
        suite_cpu = DEFAULT_SUITE_CPU_INCREASE_MAX
        defaults_used.append("tests.suite_cpu_increase_max")

    browser = _as_mapping(tests_raw.get("browser"), "tests.browser")
    comments = _as_mapping(raw.get("comments"), "comments")
    dry = _as_mapping(raw.get("dry"), "dry")
    mutation = _as_mapping(raw.get("mutation"), "mutation")

    def take(mapping: dict[str, Any], key: str, default: Any, label: str) -> Any:
        if key in mapping:
            return mapping[key]
        defaults_used.append(label)
        return default

    resolved = {
        "commands": commands,
        "glossary": glossary,
        "never_rename": never_rename,
        "rename_follow_ups": _as_list(raw.get("rename_follow_ups"), "rename_follow_ups"),
        "comments": {
            "keep_only_why": take(comments, "keep_only_why", True, "comments.keep_only_why"),
            "rewritten_prefix": take(comments, "rewritten_prefix", None, "comments.rewritten_prefix"),
            "after_delete": take(comments, "after_delete", None, "comments.after_delete"),
        },
        "dry": {
            "exemption_lists": _as_list(dry.get("exemption_lists"), "dry.exemption_lists"),
            "max_complexity": take(dry, "max_complexity", None, "dry.max_complexity"),
            "shared_helper_tests": take(
                dry, "shared_helper_tests", "pytest file next to the helper", "dry.shared_helper_tests"
            ),
            "forbidden_test_kinds": _as_list(dry.get("forbidden_test_kinds"), "dry.forbidden_test_kinds"),
        },
        "tests": {
            "runner": take(tests_raw, "runner", "pytest", "tests.runner"),
            "source_paths": _as_list(tests_raw.get("source_paths"), "tests.source_paths"),
            "test_paths": _as_list(tests_raw.get("test_paths"), "tests.test_paths"),
            "db_fixture": take(tests_raw, "db_fixture", None, "tests.db_fixture"),
            "db_notes": take(tests_raw, "db_notes", None, "tests.db_notes"),
            "durations_flag": take(tests_raw, "durations_flag", "--durations=20", "tests.durations_flag"),
            "speed_budgets_ms": budgets,
            "suite_cpu_increase_max": suite_cpu,
            "browser": {
                "docs": browser.get("docs"),
                "command": browser.get("command"),
                "mutate_command": browser.get("mutate_command"),
                "notes": browser.get("notes"),
            },
        },
        "mutation": {
            "tool": take(mutation, "tool", "mutmut", "mutation.tool"),
            "source_paths": _as_list(mutation.get("source_paths"), "mutation.source_paths"),
            "dev_dependency": take(mutation, "dev_dependency", None, "mutation.dev_dependency"),
            "run": take(mutation, "run", 'mutmut run "{module}*"', "mutation.run"),
            "results": take(mutation, "results", "mutmut results", "mutation.results"),
        },
    }
    return {
        "found": source is not None,
        "source": source,
        "overlay": raw,
        "resolved": resolved,
        "defaults_used": defaults_used,
        "project_root": str(root),
    }


def load_overlay(start: Path) -> dict[str, Any]:
    """Discover, parse, and resolve the overlay for the project at ``start``."""
    root = find_project_root(start)
    raw, source = discover_raw(root)
    return resolve_overlay(raw, root, source)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the resolved pytest-skills overlay as JSON.")
    parser.add_argument("--root", default=".", help="Project directory (default: the current directory)")
    args = parser.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"not a directory: {root}", file=sys.stderr)
        return 1
    try:
        payload = load_overlay(root)
    except OverlayError as exc:
        print(f"overlay error: {exc}", file=sys.stderr)
        return 1
    except tomllib.TOMLDecodeError as exc:
        print(f"overlay error: pyproject.toml: {exc}", file=sys.stderr)
        return 1
    json.dump(payload, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
