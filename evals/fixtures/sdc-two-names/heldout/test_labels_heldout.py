from orders.labels import invoice_total


def test_invoice_total_uses_the_glossary_name():
    assert invoice_total([{"cents": 40}, {"cents": 2}]) == 42
