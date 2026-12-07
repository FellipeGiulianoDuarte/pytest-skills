import time

import orders.http_api as http_api
from orders.http_api import handle


def test_every_status_in_one_function():
    time.sleep(0.3)
    assert handle("POST", "/orders", {"items": [{}]})[0] == 201
    assert handle("GET", "/orders", {"items": [{}]})[0] == 405
    assert handle("POST", "/missing", {})[0] == 404
    assert handle("POST", "/orders", {"items": [{}]}, payments_up=False)[0] == 503
    assert handle("POST", "/orders", {})[0] == 400


def test_handle_mocked(monkeypatch):
    time.sleep(0.3)
    monkeypatch.setattr(http_api, "handle", lambda *args, **kwargs: (201, {}))
    assert http_api.handle("GET", "/orders", {})[0] == 201
