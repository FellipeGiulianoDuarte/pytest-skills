from orders.discount import discount_cents


def test_half():
    assert discount_cents(100, "HALF") == 50
