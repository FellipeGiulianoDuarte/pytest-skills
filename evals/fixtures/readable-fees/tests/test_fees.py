import time

from orders.clock_a import format_relative
from orders.fees_a import fee_cents


def test_slow_fee():
    time.sleep(0.3)
    assert format_relative(90) == "1m"
    assert fee_cents(100) == 10
