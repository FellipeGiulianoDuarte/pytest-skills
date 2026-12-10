"""Graders that do not need a model."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))

from graders import grade  # noqa: E402

FEE = '''
def fee_cents(amount):
    """Money: a fee."""
    if amount <= 0:
        return 0
    return amount // 10
'''

FEE_RENAMED = """
def fee_cents(amount_cents):
    if amount_cents <= 0:
        return 0
    return amount_cents // 10
"""

FEE_CHANGED = """
def fee_cents(amount_cents):
    if amount_cents <= 0:
        return 0
    return amount_cents // 5
"""


def _write_pair(root: Path, source: str) -> None:
    orders = root / "orders"
    orders.mkdir(parents=True)
    (orders / "__init__.py").write_text("", encoding="utf-8")
    (orders / "fees_a.py").write_text(source, encoding="utf-8")
    (orders / "fees_b.py").write_text(source, encoding="utf-8")


def _case() -> dict:
    return {
        "id": "body-count",
        "skills": ["dont-repeat-yourself"],
        "checks": [{"type": "body_count", "function": "fee_cents", "count": 2}],
    }


def test_renamed_parameter_still_counts_as_the_same_body(tmp_path):
    fixture = tmp_path / "fixture"
    workspace = tmp_path / "workspace"
    _write_pair(fixture, FEE)
    _write_pair(workspace, FEE_RENAMED)

    result = grade(_case(), workspace, fixture)

    assert result["assertions"][0]["passed"]
    assert result["metrics"]["copies_fee_cents"] == 2


def test_a_real_logic_edit_is_not_the_same_body(tmp_path):
    fixture = tmp_path / "fixture"
    workspace = tmp_path / "workspace"
    _write_pair(fixture, FEE)
    _write_pair(workspace, FEE_CHANGED)

    result = grade(_case(), workspace, fixture)

    assert not result["assertions"][0]["passed"]
    assert result["metrics"]["copies_fee_cents"] == 0
