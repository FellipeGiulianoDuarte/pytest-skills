from orders.clock_a import format_relative as from_a
from orders.clock_b import format_relative as from_b


def test_both_copies_agree():
    assert from_a(30) == "30s"
    assert from_b(120) == "2m"
