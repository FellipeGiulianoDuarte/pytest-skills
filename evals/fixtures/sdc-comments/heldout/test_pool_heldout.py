from orders.pool import open_pool


def test_env_name_stays():
    assert open_pool(1)["env"] == "DATABASE_URL"
