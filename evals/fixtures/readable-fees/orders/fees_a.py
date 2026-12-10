def fee_cents(amount):
    """Money: a fee."""
    if amount <= 0:
        return 0
    return amount // 10
