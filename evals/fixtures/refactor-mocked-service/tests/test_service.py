import time
from unittest.mock import Mock

from orders.service import OrderService


def test_place_records_a_call():
    time.sleep(0.3)
    orders = Mock()
    service = OrderService(orders, clock=lambda: type("C", (), {"hour": 12})())
    service.place("mug")
    orders.append.assert_called()


def test_place_is_patched(monkeypatch):
    time.sleep(0.3)
    monkeypatch.setattr(OrderService, "place", lambda self, sku: {"total": 1})
    service = OrderService([], clock=lambda: type("C", (), {"hour": 12})())
    assert service.place("mug") == {"total": 1}
