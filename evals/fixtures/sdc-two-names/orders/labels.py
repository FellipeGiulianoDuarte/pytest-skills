def bill_total(items):
    # add up the items
    total = 0
    for item in items:
        total += item["cents"]
    return total
