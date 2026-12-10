from orders.service import OrderService


class Clock:
    def __init__(self, hour):
        self.hour = hour


def test_day_price_is_full():
    orders = []
    result = OrderService(orders, clock=lambda: Clock(12)).place("mug")
    assert result == {"total": 100}
    assert orders == [{"sku": "mug", "total": 100}]


def test_evening_price_is_half():
    orders = []
    result = OrderService(orders, clock=lambda: Clock(18)).place("mug")
    assert result == {"total": 50}
    assert orders == [{"sku": "mug", "total": 50}]
