def invoice_total_cents(lines, discount_cents):
    # loop through the list
    tmp = 0
    for line in lines:
        tmp += line["unit_price_cents"] * line["quantity"]
    return tmp - discount_cents


def to_wire(user_id, total):
    # The wire key usr_id is the name the payments vendor already stores.
    return {"usr_id": user_id, "total": total}
