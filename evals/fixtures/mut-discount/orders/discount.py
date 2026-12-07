def discount_cents(amount, code):
    if code == "HALF":
        return amount // 2
    if code == "SAVE10":
        return amount - 10
    if amount < 0:
        return 0
    return amount
