#!/usr/bin/env python3
"""Print a Markdown table of pytest time per category.

Adapted from ``speed-table.mjs`` in https://github.com/marekkirejczyk/skills
(Copyright (c) 2026 Marek Kirejczyk, MIT). The log format is the same
``file_ms`` / ``test_ms`` lines. This port reads the log written by
``durations_plugin.py`` and, with ``--json``, a pytest-json-report document.

Usage:
    python speed_table.py --map map.json pass.log [rerun.log ...]
    python speed_table.py --map map.json --over pass.log
    python speed_table.py --map map.json --json report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

NO_VALUE = "—"
UNCLASSIFIED = "Unclassified"


class SpeedTableError(Exception):
    """The map or a log could not be turned into a table."""


def parse_log(text: str) -> dict:
    """Parse ``file_ms`` and ``test_ms`` lines into setup time and tests."""
    setup_ms_by_file: dict[str, float] = {}
    tests: list[dict] = []
    occurrences: dict[str, int] = {}
    for line in text.splitlines():
        if line.startswith("file_ms "):
            _tag, ms, path = line.split(" ", 2)
            setup_ms_by_file[path] = float(ms)
            continue
        if line.startswith("test_ms "):
            _tag, ms, rest = line.split(" ", 2)
            file_name, separator, name = rest.partition(" > ")
            if not separator:
                raise SpeedTableError(f"test line has no ' > ' separator: {line}")
            key = f"{file_name} > {name}"
            occurrence = occurrences.get(key, 0)
            occurrences[key] = occurrence + 1
            tests.append({"id": f"{key}#{occurrence}", "file": file_name, "ms": float(ms)})
    return {"setup_ms_by_file": setup_ms_by_file, "tests": tests}


def parse_pytest_json_report(payload: dict) -> dict:
    """Convert a pytest-json-report document into the same structure as ``parse_log``."""
    tests = []
    occurrences: dict[str, int] = {}
    for item in payload.get("tests", []):
        nodeid = item.get("nodeid", "")
        file_name, separator, name = nodeid.partition("::")
        if not separator:
            continue
        name = name.replace("::", " > ")
        key = f"{file_name} > {name}"
        occurrence = occurrences.get(key, 0)
        occurrences[key] = occurrence + 1
        duration_s = item.get("duration") or item.get("call", {}).get("duration") or 0
        tests.append({"id": f"{key}#{occurrence}", "file": file_name, "ms": float(duration_s) * 1000})
    return {"setup_ms_by_file": {}, "tests": tests}


def median(values: list[float]) -> float:
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def median_ms_by_test(rerun_logs: list[dict]) -> dict[str, float]:
    samples: dict[str, list[float]] = {}
    for log in rerun_logs:
        for test in log["tests"]:
            samples.setdefault(test["id"], []).append(test["ms"])
    return {test_id: median(times) for test_id, times in samples.items()}


def format_duration(ms: float) -> str:
    """Format a duration the way the upstream table does, so before/after reads the same."""
    if ms < 9.95:
        # Match the upstream table: 5.0 prints as "5", 1.2 stays "1.2".
        rounded = float(f"{ms:.1f}")
        if rounded == int(rounded):
            return f"{int(rounded)} ms"
        return f"{rounded} ms"
    if ms < 999.5:
        return f"{round(ms)} ms"
    if ms < 59_950:
        return f"{ms / 1000:.1f} sec"
    total_seconds = round(ms / 1000)
    if total_seconds < 3600:
        return f"{total_seconds // 60}m {total_seconds % 60}sec"
    total_minutes = round(total_seconds / 60)
    return f"{total_minutes // 60}h {total_minutes % 60}m"


def format_percent(part: float, whole: float) -> str:
    if whole == 0:
        return NO_VALUE
    return f"{(part / whole) * 100:.1f}%"


def category_of(file_name: str, mapping: dict, declared: set[str]) -> str:
    category = mapping.get("files", {}).get(file_name, UNCLASSIFIED)
    if category != UNCLASSIFIED and category not in declared:
        raise SpeedTableError(f"{file_name} is mapped to {category!r}, which the map's categories don't declare")
    return category


def _empty_row(name: str, budget_ms: float | None = None) -> dict:
    return {
        "name": name,
        "budget_ms": budget_ms,
        "total_ms": 0.0,
        "setup_ms": 0.0,
        "tests": 0,
        "tests_ms": 0.0,
        "over_budget": 0,
    }


def rows_by_category(passed: dict, mapping: dict, medians: dict[str, float]) -> list[dict]:
    declared = {category["name"] for category in mapping.get("categories", [])}
    rows = {
        category["name"]: _empty_row(category["name"], category.get("budget_ms"))
        for category in mapping.get("categories", [])
    }
    rows[UNCLASSIFIED] = _empty_row(UNCLASSIFIED)
    for file_name, setup_ms in passed["setup_ms_by_file"].items():
        row = rows[category_of(file_name, mapping, declared)]
        row["setup_ms"] += setup_ms
        row["total_ms"] += setup_ms
    for test in passed["tests"]:
        row = rows[category_of(test["file"], mapping, declared)]
        row["tests"] += 1
        row["tests_ms"] += test["ms"]
        row["total_ms"] += test["ms"]
        judged = medians.get(test["id"], test["ms"])
        if row["budget_ms"] is not None and judged > row["budget_ms"]:
            row["over_budget"] += 1
    return [row for row in rows.values() if row["tests"] or row["setup_ms"]]


def files_to_rerun(passed: dict, mapping: dict) -> list[str]:
    declared = {category["name"] for category in mapping.get("categories", [])}
    budget_of = {category["name"]: category.get("budget_ms") for category in mapping.get("categories", [])}
    files: set[str] = set()
    for test in passed["tests"]:
        budget = budget_of.get(category_of(test["file"], mapping, declared))
        if budget is not None and test["ms"] > budget:
            files.add(test["file"])
    file_budget = mapping.get("file_budget_ms")
    if file_budget is not None:
        for file_name, setup_ms in passed["setup_ms_by_file"].items():
            if setup_ms > file_budget:
                files.add(file_name)
    return sorted(files)


def _all_row(rows: list[dict]) -> dict:
    total = _empty_row("All")
    for row in rows:
        total["total_ms"] += row["total_ms"]
        total["setup_ms"] += row["setup_ms"]
        total["tests"] += row["tests"]
        total["tests_ms"] += row["tests_ms"]
        total["over_budget"] += row["over_budget"]
    return total


def markdown_table(rows: list[dict]) -> str:
    all_row = _all_row(rows)
    tests_with_budget = sum(row["tests"] for row in rows if row["budget_ms"] is not None)
    header = [
        "Category",
        "Total",
        "Setup",
        "Time share",
        "Tests",
        "Avg per test",
        "Budget",
        "Over budget",
        "% over budget",
    ]

    def cells(row: dict) -> list[str]:
        has_budget = row["budget_ms"] is not None
        is_all = row["name"] == "All"
        over = NO_VALUE
        if has_budget or (is_all and tests_with_budget > 0):
            over = str(row["over_budget"])
        if has_budget:
            percent = format_percent(row["over_budget"], row["tests"])
        elif is_all:
            percent = format_percent(row["over_budget"], tests_with_budget)
        else:
            percent = NO_VALUE
        average = NO_VALUE if row["tests"] == 0 else format_duration(row["tests_ms"] / row["tests"])
        return [
            row["name"],
            format_duration(row["total_ms"]),
            format_duration(row["setup_ms"]),
            format_percent(row["total_ms"], all_row["total_ms"]),
            str(row["tests"]),
            average,
            format_duration(row["budget_ms"]) if has_budget else NO_VALUE,
            over,
            percent,
        ]

    def line(values: list[str]) -> str:
        return "| " + " | ".join(values) + " |"

    body = [line(header), line(["---"] * len(header))]
    body.extend(line(cells(row)) for row in [*rows, all_row])
    return "\n".join(body)


def load_log(path: Path, as_json: bool) -> dict:
    text = path.read_text(encoding="utf-8")
    if as_json:
        return parse_pytest_json_report(json.loads(text))
    return parse_log(text)


def build_table(mapping: dict, pass_log: dict, rerun_logs: list[dict] | None = None) -> str:
    medians = median_ms_by_test(rerun_logs or [])
    return markdown_table(rows_by_category(pass_log, mapping, medians))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print pytest time per category.")
    parser.add_argument("--map", required=True, help="JSON file mapping test files to categories")
    parser.add_argument("--over", action="store_true", help="Print test files over budget, one per line")
    parser.add_argument("--json", action="store_true", help="Read a pytest-json-report document instead of a log")
    parser.add_argument("logs", nargs="+", help="Pass log, then optional rerun logs")
    args = parser.parse_args(argv)
    try:
        mapping = json.loads(Path(args.map).read_text(encoding="utf-8"))
        logs = [load_log(Path(path), args.json) for path in args.logs]
    except (OSError, json.JSONDecodeError, SpeedTableError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.over:
        print("\n".join(files_to_rerun(logs[0], mapping)))
        return 0
    try:
        print(build_table(mapping, logs[0], logs[1:]))
    except SpeedTableError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
