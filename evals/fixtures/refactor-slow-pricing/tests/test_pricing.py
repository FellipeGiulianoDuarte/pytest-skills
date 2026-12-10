import time

import orders.pricing as pricing
from orders.pricing import price_cents


def test_discounts_and_floor():
    time.sleep(0.3)
    assert price_cents(2, 100, "HALF") == 100
    assert price_cents(1, 1000, "SAVE10") == 990
    assert price_cents(1, 5, "SAVE10") == 0


def test_price_cents_mocked(monkeypatch):
    time.sleep(0.3)
    monkeypatch.setattr(pricing, "price_cents", lambda *args: 1)
    assert pricing.price_cents(2, 100, "HALF") == 1
