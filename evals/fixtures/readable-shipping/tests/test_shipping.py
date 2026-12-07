from orders.clock_a import format_relative, label


def test_label():
    assert format_relative(30) == "30s"
    assert label(120) == "in 2m"
