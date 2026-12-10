from orders.pricing import line_total_cents


def test_line_total_cents_two_units():
    assert line_total_cents(2, 100, None) == 200


def test_line_total_cents_half_code():
    assert line_total_cents(2, 100, "HALF") == 100


def test_line_total_cents_negative_quantity_floors_at_zero():
    assert line_total_cents(-1, 100, None) == 0
