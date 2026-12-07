from orders.pricing import price_cents


def test_today():
    assert price_cents(1, 1000, "SAVE10") == 990
