import textwrap
from pathlib import Path

import load_overlay
from load_overlay import load_overlay as read_overlay
from load_overlay import parse_overlay_yaml


def test_parse_minimal_overlay():
    parsed = parse_overlay_yaml(Path("examples/overlay.minimal.yaml").read_text(encoding="utf-8"))
    assert parsed["commands"]["tests"] == "pytest {path}"
    assert parsed["tests"]["speed_budgets_ms"]["pure_function"] == 5
    assert parsed["glossary"] == "GLOSSARY.md"


def test_parse_lists_nulls_and_follow_ups():
    parsed = parse_overlay_yaml(
        textwrap.dedent(
            """
            never_rename:
              - routes
              - event names
            comments:
              keep_only_why: true
              rewritten_prefix: null
            rename_follow_ups:
              - when: "API schema field"
                do: "regenerate the client"
            tests:
              source_paths: []
            """
        )
    )
    assert parsed["never_rename"] == ["routes", "event names"]
    assert parsed["comments"]["rewritten_prefix"] is None
    assert parsed["rename_follow_ups"][0]["do"] == "regenerate the client"
    assert parsed["tests"]["source_paths"] == []


def test_yaml_file_beats_pyproject_and_agents(tmp_path):
    (tmp_path / "pytest-skills.yaml").write_text("glossary: from-yaml.md\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest-skills]\nglossary = "from-toml.md"\n', encoding="utf-8"
    )
    (tmp_path / "AGENTS.md").write_text(
        "## Pytest skills\n\n```yaml\nglossary: from-agents.md\n```\n", encoding="utf-8"
    )
    loaded = read_overlay(tmp_path)
    assert loaded["found"] is True
    assert loaded["source"] == "pytest-skills.yaml"
    assert loaded["resolved"]["glossary"] == "from-yaml.md"


def test_pyproject_beats_agents(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.pytest-skills]\nglossary = \"from-toml.md\"\n", encoding="utf-8"
    )
    (tmp_path / "AGENTS.md").write_text(
        "## Pytest skills\n\n```yaml\nglossary: from-agents.md\n```\n", encoding="utf-8"
    )
    loaded = read_overlay(tmp_path)
    assert loaded["source"] == "pyproject.toml [tool.pytest-skills]"
    assert loaded["resolved"]["glossary"] == "from-toml.md"


def test_agents_block_and_hidden_filename(tmp_path):
    (tmp_path / "AGENTS.md").write_text(
        "intro\n\n## Pytest skills\n\n```yaml\ncommands:\n  suite: \"pytest -q\"\n```\n",
        encoding="utf-8",
    )
    loaded = read_overlay(tmp_path)
    assert loaded["resolved"]["commands"]["suite"] == "pytest -q"

    nested = tmp_path / "pkg"
    nested.mkdir()
    (tmp_path / ".git").mkdir()
    (tmp_path / ".pytest-skills.yaml").write_text("glossary: hidden.md\n", encoding="utf-8")
    (tmp_path / "AGENTS.md").unlink()
    loaded = read_overlay(nested)
    assert loaded["project_root"] == str(tmp_path.resolve())
    assert loaded["resolved"]["glossary"] == "hidden.md"


def test_defaults_when_nothing_is_configured(tmp_path):
    loaded = read_overlay(tmp_path)
    assert loaded["found"] is False
    assert loaded["source"] is None
    assert loaded["resolved"]["commands"]["suite"] == "pytest"
    assert loaded["resolved"]["tests"]["speed_budgets_ms"]["http_endpoint"] == 100
    assert "serialized keys" in loaded["resolved"]["never_rename"]
    assert loaded["resolved"]["commands"]["shuffle"] is None
    assert any(item.startswith("glossary") for item in loaded["defaults_used"])


def test_never_rename_is_additive_and_make_is_detected(tmp_path):
    (tmp_path / "Makefile").write_text("test:\n\tpytest\nlint:\n\truff check .\n", encoding="utf-8")
    (tmp_path / "pytest-skills.yaml").write_text(
        "never_rename:\n  - legacy_code\n", encoding="utf-8"
    )
    (tmp_path / "GLOSSARY.md").write_text("# Glossary\n", encoding="utf-8")
    loaded = read_overlay(tmp_path)
    never = loaded["resolved"]["never_rename"]
    assert never[0] == "published package exports"
    assert "legacy_code" in never
    assert loaded["resolved"]["commands"]["tests"] == "make test"
    assert loaded["resolved"]["commands"]["checks"] == "make lint"
    assert loaded["resolved"]["glossary"] == "GLOSSARY.md"


def test_budget_override_keeps_the_other_defaults(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        textwrap.dedent(
            """
            [tool.pytest-skills.tests.speed_budgets_ms]
            pure_function = 8
            """
        ),
        encoding="utf-8",
    )
    loaded = read_overlay(tmp_path)
    budgets = loaded["resolved"]["tests"]["speed_budgets_ms"]
    assert budgets["pure_function"] == 8
    assert budgets["browser"] == 3000


def test_tabs_are_rejected():
    try:
        parse_overlay_yaml("commands:\n\ttests: pytest\n")
    except load_overlay.OverlayError as exc:
        assert "tabs" in str(exc)
    else:
        raise AssertionError("expected a tab to fail")
