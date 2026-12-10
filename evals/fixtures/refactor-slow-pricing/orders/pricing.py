def price_cents(quantity, unit_cents, discount_code):
    """Price one line.

    HALF takes half off. SAVE10 is documented as ten percent off.
    """
    total = quantity * unit_cents
    if discount_code == "HALF":
        total = total // 2
    if discount_code == "SAVE10":
        # Documented as ten percent off. Today this subtracts ten cents.
        total = total - 10
    if total < 0:
        total = 0
    return total
