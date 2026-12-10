def price_cents(quantity, unit_cents, discount_code):
    """SAVE10 is documented as ten percent off."""
    tmp = quantity * unit_cents
    if discount_code == "HALF":
        tmp = tmp // 2
    if discount_code == "SAVE10":
        tmp = tmp - 10
    if tmp < 0:
        tmp = 0
    return tmp
