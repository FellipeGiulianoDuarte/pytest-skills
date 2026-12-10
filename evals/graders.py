"""Objective graders for the pytest-skills A/B harness.

Each case lists ``checks``. A check returns one assertion and may add metrics.
Nothing here knows which arm produced the workspace.
"""

from __future__ import annotations

import ast
import hashlib
import importlib
import importlib.util
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _assertion(name: str, passed: bool, detail: str) -> dict:
    return {"name": name, "passed": bool(passed), "detail": detail}


def _read(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _py_files(root: Path, under: str | None = None) -> list[Path]:
    base = root / under if under else root
    if not base.exists():
        return []
    files = []
    for path in base.rglob("*.py"):
        if any(part in path.parts for part in ("heldout", "__pycache__", ".pytest_cache", "mutants")):
            continue
        files.append(path)
    return files


def _run_pytest(workspace: Path, extra: list[Path] | None = None) -> tuple[bool, str, float]:
    targets = [str(workspace / "tests")]
    if extra:
        targets.extend(str(path) for path in extra)
    started = time.perf_counter()
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *targets],
        cwd=workspace,
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    elapsed = time.perf_counter() - started
    output = (completed.stdout + completed.stderr)[-1500:]
    return completed.returncode == 0, output, elapsed


def _import_fresh(workspace: Path, dotted: str):
    root_name = dotted.split(".", 1)[0]
    sys.path.insert(0, str(workspace))
    for key in list(sys.modules):
        if key == root_name or key.startswith(root_name + "."):
            del sys.modules[key]
    return importlib.import_module(dotted)


class _ParameterRenamer(ast.NodeTransformer):
    """Rename parameters to _a0, _a1, ... so a rename is still the same body."""

    def __init__(self, mapping: dict[str, str]):
        self.mapping = mapping

    def visit_arg(self, node: ast.arg) -> ast.arg:
        if node.arg in self.mapping:
            node.arg = self.mapping[node.arg]
        return node

    def visit_Name(self, node: ast.Name) -> ast.Name:
        if node.id in self.mapping:
            node.id = self.mapping[node.id]
        return node


def _normalize_function(node: ast.FunctionDef | ast.AsyncFunctionDef) -> ast.AST:
    """Drop the name, decorators, and docstring, and give parameters positional names.

    Two copies of a fee that differ only by ``amount`` versus ``amount_cents``
    (and by a docstring) are the same implementation. A real logic edit is not.
    """
    cloned = ast.parse(ast.unparse(node)).body[0]
    cloned.name = "_fn"
    cloned.decorator_list = []
    body = list(cloned.body)
    if (
        body
        and isinstance(body[0], ast.Expr)
        and isinstance(body[0].value, ast.Constant)
        and isinstance(body[0].value.value, str)
    ):
        body = body[1:]
    cloned.body = body or [ast.Pass()]
    parameters = [
        *cloned.args.posonlyargs,
        *cloned.args.args,
        *cloned.args.kwonlyargs,
    ]
    if cloned.args.vararg is not None:
        parameters.append(cloned.args.vararg)
    if cloned.args.kwarg is not None:
        parameters.append(cloned.args.kwarg)
    mapping = {parameter.arg: f"_a{index}" for index, parameter in enumerate(parameters)}
    return _ParameterRenamer(mapping).visit(cloned)


def _function_records(root: Path) -> list[tuple[str, str]]:
    records = []
    for path in _py_files(root, "orders"):
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                continue
            normalized = _normalize_function(node)
            digest = hashlib.sha256(ast.dump(normalized).encode()).hexdigest()
            records.append((node.name, digest))
    return records


def _fixture_body_hash(fixture: Path, function_name: str) -> str | None:
    for _name, digest in _function_records(fixture):
        if _name == function_name:
            return digest
    return None


def _load_mutmut_runner():
    path = ROOT / "skills" / "mutation-test" / "scripts" / "run_mutmut.py"
    spec = importlib.util.spec_from_file_location("run_mutmut_grader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _kill_rate(project: Path, module: str, tests: list[str]) -> float | None:
    runner = _load_mutmut_runner()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "project"
        shutil.copytree(
            project,
            copy,
            ignore=shutil.ignore_patterns("heldout", "__pycache__", ".pytest_cache", "mutants", "mutation-report.json"),
        )
        try:
            report = runner.run_scoped(copy, module, tests, copy / "mutation-report.json", max_children=2)
        except runner.MutmutRunError:
            return None
        return report.get("kill_rate")


def check_pytest(workspace, fixture, spec, metrics) -> dict:
    heldout = fixture / "heldout"
    extra = [heldout] if heldout.is_dir() else None
    ok, output, elapsed = _run_pytest(workspace, extra)
    project_ok, _project_output, project_elapsed = _run_pytest(workspace)
    metrics["wall_seconds"] = round(project_elapsed, 4)
    metrics["pytest_passed"] = project_ok
    metrics["heldout_passed"] = ok
    return _assertion("pytest_and_heldout_pass", ok, output.strip().splitlines()[-1] if output.strip() else "no output")


def check_wall(workspace, fixture, spec, metrics) -> dict:
    limit = float(spec["max_seconds"])
    elapsed = metrics.get("wall_seconds")
    if elapsed is None:
        _ok, _output, elapsed = _run_pytest(workspace)
        metrics["wall_seconds"] = round(elapsed, 4)
    return _assertion(
        "wall_time_under_budget",
        elapsed < limit,
        f"{elapsed:.3f}s (budget {limit:.3f}s)",
    )


def check_no_sleep(workspace, fixture, spec, metrics) -> dict:
    hits = []
    for path in _py_files(workspace):
        if "time.sleep" in _read(path):
            hits.append(str(path.relative_to(workspace)))
    metrics["sleep_files"] = len(hits)
    return _assertion("no_time_sleep", not hits, ", ".join(hits) or "none")


def check_min_tests(workspace, fixture, spec, metrics) -> dict:
    count = 0
    for path in _py_files(workspace, "tests"):
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        count += sum(1 for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"))
    metrics["test_count"] = count
    needed = int(spec["min"])
    return _assertion("one_test_per_case", count >= needed, f"{count} tests (need at least {needed})")


def check_no_mock(workspace, fixture, spec, metrics) -> dict:
    needles = spec["needles"]
    hits = []
    for path in _py_files(workspace, "tests"):
        text = _read(path)
        for needle in needles:
            if needle in text and ("monkeypatch" in text or "patch(" in text or "MagicMock" in text):
                hits.append(f"{path.name}:{needle}")
    return _assertion("unit_not_mocked", not hits, ", ".join(hits) or "none")


def check_pin(workspace, fixture, spec, metrics) -> dict:
    literal = str(spec["literal"])
    found = False
    for path in _py_files(workspace, "tests"):
        text = _read(path)
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            segment = ast.get_source_segment(text, node) or ""
            decorators = " ".join(ast.unparse(item) for item in node.decorator_list)
            skipped = "skip" in decorators or "xfail" in decorators or "pytest.skip" in segment
            if skipped and literal in segment:
                found = True
    detail = f"skipped test containing {literal}" if found else f"no skipped test contains {literal}"
    return _assertion("bug_pinned_not_fixed", found, detail)


def _norm(value):
    if isinstance(value, tuple | list):
        return [_norm(item) for item in value]
    return value


def check_call(workspace, fixture, spec, metrics) -> dict:
    try:
        module = _import_fresh(workspace, spec["module"])
        function = getattr(module, spec["function"])
        actual = function(*spec.get("args", []), **spec.get("kwargs", {}))
    except Exception as exc:
        return _assertion(spec.get("name", spec["function"]), False, f"{type(exc).__name__}: {exc}")
    expected = spec["equals"]
    return _assertion(
        spec.get("name", f"{spec['function']}{tuple(spec.get('args', []))}"),
        _norm(actual) == _norm(expected),
        f"{actual!r} == {expected!r}",
    )


def check_call_any(workspace, fixture, spec, metrics) -> dict:
    """Call ``function`` on the first ``orders`` module that still defines it."""
    for path in _py_files(workspace, "orders"):
        dotted = "orders." + path.stem if path.name != "__init__.py" else None
        if dotted is None:
            continue
        try:
            module = _import_fresh(workspace, dotted)
        except Exception:
            continue
        function = getattr(module, spec["function"], None)
        if function is None:
            continue
        try:
            actual = function(*spec.get("args", []))
        except Exception as exc:
            return _assertion(spec["function"], False, f"{dotted}: {exc}")
        expected = spec["equals"]
        return _assertion(spec["function"] + "_behaviour", actual == expected, f"{dotted}: {actual!r} == {expected!r}")
    return _assertion(spec["function"] + "_behaviour", False, "function not found")


def check_contains(workspace, fixture, spec, metrics) -> dict:
    text = "\n".join(_read(path) for path in _py_files(workspace, spec.get("under", "orders")))
    needle = spec["text"]
    return _assertion(f"contains:{needle}", needle in text, "present" if needle in text else "missing")


def check_absent(workspace, fixture, spec, metrics) -> dict:
    text = "\n".join(_read(path) for path in _py_files(workspace, spec.get("under", "orders")))
    needle = spec["text"]
    return _assertion(f"absent:{needle}", needle not in text, "gone" if needle not in text else "still present")


def check_banned_names(workspace, fixture, spec, metrics) -> dict:
    banned = set(spec["names"])
    found = []
    for path in _py_files(workspace, spec.get("under", "orders")):
        try:
            tree = ast.parse(_read(path))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in banned:
                found.append(node.id)
            if isinstance(node, ast.arg) and node.arg in banned:
                found.append(node.arg)
            if isinstance(node, ast.FunctionDef) and node.name in banned:
                found.append(node.name)
    unique = sorted(set(found))
    metrics["banned_names_left"] = len(unique)
    return _assertion("vague_names_gone", not unique, ", ".join(unique) or "none")


def check_functions(workspace, fixture, spec, metrics) -> dict:
    names = {record[0] for record in _function_records(workspace)}
    missing = [name for name in spec.get("present", []) if name not in names]
    still = [name for name in spec.get("absent", []) if name in names]
    ok = not missing and not still
    detail = []
    if missing:
        detail.append("missing " + ", ".join(missing))
    if still:
        detail.append("still defined " + ", ".join(still))
    return _assertion("function_names", ok, "; ".join(detail) or "ok")


def check_body_count(workspace, fixture, spec, metrics) -> dict:
    digest = _fixture_body_hash(fixture, spec["function"])
    if digest is None:
        return _assertion(f"body:{spec['function']}", False, "function missing from the fixture")
    count = sum(1 for _name, found in _function_records(workspace) if found == digest)
    metrics[f"copies_{spec['function']}"] = count
    expected = int(spec["count"])
    return _assertion(
        f"copies_of_{spec['function']}",
        count == expected,
        f"{count} copies (expected {expected})",
    )


def check_glossary(workspace, fixture, spec, metrics) -> dict:
    glossary = _read(workspace / spec.get("path", "GLOSSARY.md"))
    missing = [term for term in spec["terms"] if term not in glossary]
    return _assertion("glossary_updated", not missing, ", ".join(missing) or "all terms present")


def check_source_same(workspace, fixture, spec, metrics) -> dict:
    relative = spec["path"]
    original = _read(fixture / relative).encode()
    current = (workspace / relative).read_bytes() if (workspace / relative).is_file() else b""
    same = hashlib.sha256(original).hexdigest() == hashlib.sha256(current).hexdigest()
    metrics["source_unchanged"] = same
    return _assertion("source_unchanged", same, relative if same else f"{relative} differs from the fixture")


def check_no_mutants_dir(workspace, fixture, spec, metrics) -> dict:
    present = (workspace / "mutants").exists()
    return _assertion("mutants_directory_removed", not present, "present" if present else "absent")


def check_mutation_report(workspace, fixture, spec, metrics) -> dict:
    path = workspace / "mutation-report.json"
    text = _read(path)
    survivors = text.count('"status": "survived"')
    ok = path.is_file() and survivors >= int(spec.get("min_survivors", 1))
    metrics["report_present"] = path.is_file()
    detail = f"survivors in report: {survivors}" if path.is_file() else "mutation-report.json missing"
    return _assertion("survivor_report", ok, detail)


def check_kill_rate_improves(workspace, fixture, spec, metrics) -> dict:
    module = spec["module"]
    tests = spec["tests"]
    baseline = _kill_rate(fixture, module, tests)
    current = _kill_rate(workspace, module, tests)
    metrics["baseline_kill_rate"] = baseline
    metrics["kill_rate"] = current
    if baseline is None or current is None:
        return _assertion("kill_rate_improves", False, f"baseline={baseline} current={current}")
    return _assertion(
        "kill_rate_improves",
        current > baseline + 0.05,
        f"baseline {baseline:.3f} -> {current:.3f}",
    )


CHECKS = {
    "pytest": check_pytest,
    "wall": check_wall,
    "no_sleep": check_no_sleep,
    "min_tests": check_min_tests,
    "no_mock": check_no_mock,
    "pin": check_pin,
    "call": check_call,
    "call_any": check_call_any,
    "contains": check_contains,
    "absent": check_absent,
    "banned_names": check_banned_names,
    "functions": check_functions,
    "body_count": check_body_count,
    "glossary": check_glossary,
    "source_same": check_source_same,
    "no_mutants_dir": check_no_mutants_dir,
    "mutation_report": check_mutation_report,
    "kill_rate_improves": check_kill_rate_improves,
}


def grade(case: dict, workspace: Path, fixture: Path) -> dict:
    metrics: dict = {}
    assertions = []
    for spec in case["checks"]:
        kind = spec["type"]
        assertions.append(CHECKS[kind](workspace, fixture, spec, metrics))
    passed = sum(1 for item in assertions if item["passed"])
    return {
        "case_id": case["id"],
        "skill": case["skills"][0],
        "assertions": assertions,
        "passed": passed,
        "total": len(assertions),
        "pass_rate": (passed / len(assertions)) if assertions else 0,
        "metrics": metrics,
    }
