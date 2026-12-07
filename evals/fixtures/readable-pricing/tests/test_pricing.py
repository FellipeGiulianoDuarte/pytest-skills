import time

from orders.pricing import price_cents


def test_all_the_discounts():
    time.sleep(0.3)
    assert price_cents(2, 100, "HALF") == 100
    assert price_cents(1, 1000, "SAVE10") == 990
