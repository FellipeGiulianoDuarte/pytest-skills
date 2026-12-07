def line_total_cents(quantity, unit_cents, discount_code):
    total = quantity * unit_cents
    if discount_code == "HALF":
        total = total // 2
    if total < 0:
        total = 0
    return total
