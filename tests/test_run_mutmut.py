import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "run_mutmut",
    ROOT / "skills" / "mutation-test" / "scripts" / "run_mutmut.py",
)
run_mutmut = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run_mutmut)


def test_scoped_run_restores_the_tree_and_lists_survivors(tmp_path):
    if run_mutmut.mutmut_executable() is None:
        return
    package = tmp_path / "orders"
    tests = tmp_path / "tests"
    package.mkdir()
    tests.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    source = package / "discount.py"
    source.write_text(
        "def discount_cents(amount, code):\n"
        "    if code == 'HALF':\n"
        "        return amount // 2\n"
        "    return amount\n",
        encoding="utf-8",
    )
    (tests / "test_discount.py").write_text(
        "from orders.discount import discount_cents\n\n"
        "def test_half():\n"
        "    assert discount_cents(100, 'HALF') == 50\n",
        encoding="utf-8",
    )
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\npythonpath = ['.']\n", encoding="utf-8")
    before = source.read_bytes()
    report = run_mutmut.run_scoped(
        tmp_path,
        "orders/discount.py",
        ["tests/test_discount.py"],
        tmp_path / "mutation-report.json",
        max_children=2,
    )
    assert source.read_bytes() == before
    assert not (tmp_path / "mutants").exists()
    assert not (tmp_path / "setup.cfg").exists()
    assert report["survived"] >= 1
    saved = json.loads((tmp_path / "mutation-report.json").read_text(encoding="utf-8"))
    assert saved["survivors"][0]["diff"]


def test_missing_module_is_an_error(tmp_path):
    try:
        run_mutmut.run_scoped(tmp_path, "orders/missing.py", [], tmp_path / "report.json", 1)
    except run_mutmut.MutmutRunError as exc:
        assert exc.status == 5
    else:
        raise AssertionError("expected a missing module to fail")


def test_src_package_name_is_rejected(tmp_path):
    path = tmp_path / "src"
    path.mkdir()
    (path / "widget.py").write_text("def value():\n    return 1\n", encoding="utf-8")
    try:
        run_mutmut.run_scoped(tmp_path, "src/widget.py", ["tests/test_widget.py"], tmp_path / "report.json", 1)
    except run_mutmut.MutmutRunError as exc:
        assert "src." in str(exc)
    else:
        raise AssertionError("expected a src. module to be rejected")
