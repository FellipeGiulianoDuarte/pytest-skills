from orders.billing import invoice_total_cents, to_wire


def test_invoice_total_cents_one_line():
    assert invoice_total_cents([{"unit_price_cents": 100, "quantity": 2}], 10) == 190


def test_to_wire_keeps_the_vendor_key():
    assert to_wire("u-1", 190) == {"usr_id": "u-1", "total": 190}
