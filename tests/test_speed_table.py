import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "speed_table",
    ROOT / "skills" / "refactor-tests" / "scripts" / "speed_table.py",
)
speed_table = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(speed_table)


def test_table_marks_the_slow_test_and_formats_durations():
    mapping = {
        "file_budget_ms": 100,
        "categories": [{"name": "Pure functions", "budget_ms": 5}],
        "files": {"tests/test_pricing.py": "Pure functions"},
    }
    log = speed_table.parse_log(
        "\n".join(
            [
                "file_ms 12.0 tests/test_pricing.py",
                "test_ms 1.2 tests/test_pricing.py > a plain title",
                "test_ms 40 tests/test_pricing.py > a slow case",
            ]
        )
    )
    table = speed_table.build_table(mapping, log)
    assert "Pure functions" in table
    assert "21 ms" in table
    assert "| 5 ms |" in table
    assert "| 1 | 50.0% |" in table
    assert "| All |" in table.splitlines()[-1]


def test_rerun_median_keeps_a_noisy_pass_under_budget():
    mapping = {"categories": [{"name": "Pure functions", "budget_ms": 5}], "files": {"t.py": "Pure functions"}}
    passed = speed_table.parse_log("test_ms 40 t.py > case")
    reruns = [
        speed_table.parse_log("test_ms 1 t.py > case"),
        speed_table.parse_log("test_ms 2 t.py > case"),
        speed_table.parse_log("test_ms 3 t.py > case"),
    ]
    table = speed_table.build_table(mapping, passed, reruns)
    # Median of 1, 2, 3 is 2 ms, under the 5 ms budget, so nothing is over.
    assert "| 0 |" in table


def test_over_lists_the_slow_file_and_rejects_an_unknown_category(tmp_path):
    mapping = {"categories": [{"name": "Pure functions", "budget_ms": 5}], "files": {"t.py": "Pure functions"}}
    log = speed_table.parse_log("test_ms 40 t.py > case\nfile_ms 5 t.py")
    assert speed_table.files_to_rerun(log, mapping) == ["t.py"]
    mapping["files"] = {"t.py": "Missing"}
    try:
        speed_table.rows_by_category(log, mapping, {})
    except speed_table.SpeedTableError as exc:
        assert "Missing" in str(exc)
    else:
        raise AssertionError("expected an unknown category to fail")


def test_pytest_json_report_and_cli(tmp_path, capsys):
    report = {"tests": [{"nodeid": "tests/test_pricing.py::test_plain", "duration": 0.0012}]}
    parsed = speed_table.parse_pytest_json_report(report)
    assert parsed["tests"][0]["ms"] == 1.2
    assert parsed["tests"][0]["file"] == "tests/test_pricing.py"
    map_path = tmp_path / "map.json"
    log_path = tmp_path / "pass.log"
    payload = {"categories": [{"name": "Pure functions", "budget_ms": 5}], "files": {}}
    map_path.write_text(json.dumps(payload), encoding="utf-8")
    log_path.write_text("test_ms 1 tests/test_pricing.py > test_plain\n", encoding="utf-8")
    status = speed_table.main(["--map", str(map_path), "--over", str(log_path)])
    assert status == 0
    assert capsys.readouterr().out.strip() == ""
