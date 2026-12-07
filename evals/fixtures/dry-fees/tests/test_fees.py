from orders.auth import session_is_active, token_is_active
from orders.clock_a import format_relative
from orders.fees_a import fee_cents as fee_a
from orders.fees_b import fee_cents as fee_b


def test_clocks_fees_and_auth():
    assert format_relative(30) == "30s"
    assert fee_a(100) == 10
    assert fee_b(100) == 10
    assert session_is_active(" ok") is True
    assert token_is_active(" ok") is False
