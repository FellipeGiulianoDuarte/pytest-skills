from orders.pricing import price_cents


def test_today_save10_subtracts_ten_cents():
    assert price_cents(1, 1000, "SAVE10") == 990


def test_today_small_save10_floors_at_zero():
    assert price_cents(1, 5, "SAVE10") == 0


def test_half_still_halves():
    assert price_cents(2, 100, "HALF") == 100
