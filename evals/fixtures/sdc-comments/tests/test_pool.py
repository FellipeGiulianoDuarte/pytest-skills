from orders.pool import open_pool


def test_open_pool_returns_the_size():
    assert open_pool(4) == {"size": 4, "env": "DATABASE_URL"}
