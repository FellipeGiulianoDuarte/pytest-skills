from orders.labels import bill_total


def test_bill_total_two_items():
    assert bill_total([{"cents": 40}, {"cents": 2}]) == 42
