#!/usr/bin/env python3
"""Run mutmut on one module and the tests that cover it, then restore the tree.

mutmut 3 reads its scope from ``[tool.mutmut]`` or ``setup.cfg``, not from a
``--paths`` flag, and it rejects a module whose import name starts with
``src.``. This script writes a run-only ``setup.cfg`` when the project has no
``[tool.mutmut]``, snapshots every file it touches, and deletes ``mutants/``
before it returns. It does not edit the module under test.

Exit status:
    0  report written
    2  mutmut is not installed
    3  the covering tests fail on unmutated code
    4  the source module changed and could not be restored
    5  an existing ``[tool.mutmut]`` would mutate more than the target
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

# Codes mutmut records in ``*.meta``. Kept here so the script can summarise a
# run without importing mutmut (importing it loads the project config).
STATUS_BY_EXIT_CODE = {
    1: "killed",
    3: "killed",
    0: "survived",
    5: "no tests",
    33: "no tests",
    34: "skipped",
    35: "suspicious",
    36: "timeout",
    37: "caught by type check",
    255: "timeout",
}

# One module does not need a worker per core. Two keeps the run short.
DEFAULT_MAX_CHILDREN = 2
# A single module that has not finished in three minutes is the wrong scope.
RUN_TIMEOUT_SECONDS = 180


class MutmutRunError(Exception):
    def __init__(self, message: str, status: int) -> None:
        super().__init__(message)
        self.status = status


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mutmut_executable() -> str | None:
    found = shutil.which("mutmut")
    if found:
        return found
    for candidate in (
        Path(sys.executable).with_name("mutmut"),
        Path.home() / ".local" / "bin" / "mutmut",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def module_import_name(module: str) -> str:
    name = module.removesuffix(".py").replace("\\", "/").replace("/", ".")
    if name.startswith("src."):
        raise MutmutRunError(
            "mutmut rejects a module whose name starts with 'src.'. "
            "Point the run at the package inside src (for example pkg/module.py) "
            "or a package that is not named src.",
            5,
        )
    return name


def tests_covering(root: Path, module: str) -> list[str]:
    """Test files that mention the module. The caller can pass an explicit list."""
    needle = module_import_name(module)
    stem = Path(module).stem
    found: list[str] = []
    for directory in (root / "tests", root / "test"):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("test_*.py")):
            text = path.read_text(encoding="utf-8", errors="replace")
            if needle in text or stem in text:
                found.append(str(path.relative_to(root)))
    return found


def existing_mutmut_table(root: Path) -> dict | None:
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return None
    data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    tool = data.get("tool")
    if isinstance(tool, dict) and isinstance(tool.get("mutmut"), dict):
        return tool["mutmut"]
    return None


def _scoped_to_module(table: dict, module: str) -> bool:
    module_path = Path(module)
    candidates = []
    for key in ("only_mutate", "source_paths", "paths_to_mutate"):
        value = table.get(key) or []
        if isinstance(value, str):
            value = [value]
        candidates.extend(str(item) for item in value)
    if not candidates:
        return False
    return all(Path(item) == module_path for item in candidates)


def render_setup_cfg(module: str, tests: list[str]) -> str:
    """A mutmut 3 ``setup.cfg`` that mutates one file and runs one test selection."""
    test_lines = "\n".join(f"    {test}" for test in tests)
    return (
        "[mutmut]\n"
        "source_paths =\n"
        f"    {module}\n"
        "only_mutate =\n"
        f"    {module}\n"
        "pytest_add_cli_args_test_selection =\n"
        f"{test_lines}\n"
        # A skill run is not a commit series. Git change detection would skip
        # the module when the fixture has no commits.
        "use_git_change_detection = false\n"
    )


def _merge_setup_cfg(existing: str, section: str) -> str:
    """Replace a ``[mutmut]`` section, or append one. Other sections stay."""
    lines = existing.splitlines(keepends=True)
    start = None
    for index, line in enumerate(lines):
        if line.strip() == "[mutmut]":
            start = index
            break
    if start is None:
        suffix = "" if existing.endswith("\n") or existing == "" else "\n"
        return existing + suffix + "\n" + section
    end = len(lines)
    for index in range(start + 1, len(lines)):
        stripped = lines[index].strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            end = index
            break
    return "".join(lines[:start]) + section + "\n" + "".join(lines[end:])


def summarise_meta(mutants_dir: Path) -> list[dict]:
    rows = []
    for meta_path in sorted(mutants_dir.rglob("*.meta")):
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        for mutant_id, exit_code in payload.get("exit_code_by_key", {}).items():
            status = STATUS_BY_EXIT_CODE.get(exit_code, "suspicious")
            rows.append({"id": mutant_id, "status": status, "exit_code": exit_code})
    return rows


def show_survivor(executable: str, root: Path, mutant_id: str) -> str:
    completed = subprocess.run(
        [executable, "show", mutant_id],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return (completed.stdout or completed.stderr).strip()


def run_scoped(root: Path, module: str, tests: list[str], report_path: Path, max_children: int) -> dict:
    root = root.resolve()
    module_path = root / module
    if not module_path.is_file():
        raise MutmutRunError(f"module not found: {module}", 5)
    module_import_name(module)
    executable = mutmut_executable()
    if executable is None:
        raise MutmutRunError(
            "mutmut is not installed. Add it as a dev dependency "
            "(pip install mutmut, or the path in mutation.dev_dependency) and re-run. "
            "The skill does not install it unless you asked to install it.",
            2,
        )
    if not tests:
        tests = tests_covering(root, module)
    if not tests:
        raise MutmutRunError(f"no tests mention {module_import_name(module)}. Pass --tests.", 5)

    table = existing_mutmut_table(root)
    if table is not None and not _scoped_to_module(table, module):
        raise MutmutRunError(
            "pyproject.toml already has [tool.mutmut] and it is not scoped to "
            f"{module}. Refusing to mutate a wider tree or to rewrite that table. "
            "Point source_paths and only_mutate at this module, or remove the table "
            "so this script can pass a run-only setup.cfg.",
            5,
        )

    source_bytes = module_path.read_bytes()
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    setup_path = root / "setup.cfg"
    snapshot = setup_path.read_bytes() if setup_path.exists() else None
    mutants_dir = root / "mutants"
    mutants_existed = mutants_dir.exists()
    wrote_config = table is None

    try:
        baseline = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", *tests],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=RUN_TIMEOUT_SECONDS,
        )
        if baseline.returncode != 0:
            raise MutmutRunError(
                "covering tests fail on unmutated code, so mutation was not started.\n"
                + baseline.stdout
                + baseline.stderr,
                3,
            )
        if wrote_config:
            section = render_setup_cfg(module, tests)
            if snapshot is None:
                setup_path.write_text(section, encoding="utf-8")
            else:
                setup_path.write_text(_merge_setup_cfg(snapshot.decode("utf-8"), section), encoding="utf-8")

        completed = subprocess.run(
            [executable, "run", "--max-children", str(max_children)],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            timeout=RUN_TIMEOUT_SECONDS,
        )
        if not mutants_dir.is_dir():
            raise MutmutRunError(
                "mutmut did not write a mutants/ directory.\n" + completed.stdout + completed.stderr,
                5,
            )
        rows = summarise_meta(mutants_dir)
        survivors = []
        for row in rows:
            if row["status"] != "survived":
                continue
            survivors.append({**row, "diff": show_survivor(executable, root, row["id"])})
        killed = sum(1 for row in rows if row["status"] == "killed")
        survived = len(survivors)
        considered = killed + survived
        report = {
            "module": module,
            "tests": tests,
            "killed": killed,
            "survived": survived,
            "total": len(rows),
            "kill_rate": (killed / considered) if considered else None,
            "results": rows,
            "survivors": survivors,
            "source_sha256": source_hash,
            "stdout_tail": completed.stdout[-2000:],
        }
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    except subprocess.TimeoutExpired as exc:
        raise MutmutRunError(
            f"mutmut exceeded {RUN_TIMEOUT_SECONDS}s. Scope the run to a smaller module.",
            5,
        ) from exc
    finally:
        if mutants_dir.exists() and not mutants_existed:
            shutil.rmtree(mutants_dir)
        if wrote_config:
            if snapshot is None:
                setup_path.unlink(missing_ok=True)
            else:
                setup_path.write_bytes(snapshot)
        # mutmut's copy lives under mutants/. The real module should be untouched;
        # write the snapshot back anyway so a crashed worker cannot leave a mutant.
        module_path.write_bytes(source_bytes)
        if sha256(module_path) != source_hash:
            raise MutmutRunError(
                f"{module} changed during the mutation run and could not be restored.",
                4,
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scope mutmut to one module and restore the tree.")
    parser.add_argument("module", help="Path of the module to mutate, relative to --root")
    parser.add_argument("--root", default=".", help="Project directory")
    parser.add_argument("--tests", action="append", default=[], help="Test file to select. Repeatable.")
    parser.add_argument("--report", default="mutation-report.json", help="Where to write the JSON report")
    parser.add_argument("--max-children", type=int, default=DEFAULT_MAX_CHILDREN)
    args = parser.parse_args(argv)
    try:
        report = run_scoped(
            Path(args.root),
            args.module,
            args.tests,
            Path(args.root) / args.report if not Path(args.report).is_absolute() else Path(args.report),
            args.max_children,
        )
    except MutmutRunError as exc:
        print(str(exc), file=sys.stderr)
        return exc.status
    print(
        f"{report['module']}: killed {report['killed']}, survived {report['survived']}, "
        f"kill rate {report['kill_rate']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
