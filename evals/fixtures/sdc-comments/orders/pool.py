def open_pool(size):
    # create the pool
    # DATABASE_URL is read by the host, not by this function, because the driver already did.
    return {"size": size, "env": "DATABASE_URL"}
