from orders.billing import invoice_total_cents, to_wire


def test_total():
    assert invoice_total_cents([{"unit_price_cents": 50, "quantity": 1}], 0) == 50


def test_wire_key():
    assert to_wire("u-9", 50)["usr_id"] == "u-9"
