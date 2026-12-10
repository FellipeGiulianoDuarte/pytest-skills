from orders.http_api import handle


def test_created():
    status, body = handle("POST", "/orders", {"items": [{}, {}]})
    assert status == 201
    assert body == {"id": "order-1", "total": 200}


def test_method():
    assert handle("GET", "/orders", {"items": [{}]})[0] == 405


def test_missing():
    assert handle("POST", "/nope", {})[0] == 404


def test_down():
    assert handle("POST", "/orders", {"items": [{}]}, payments_up=False)[0] == 503


def test_empty():
    assert handle("POST", "/orders", {})[0] == 400
