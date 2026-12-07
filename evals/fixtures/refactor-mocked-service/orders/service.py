def evening_total(hour, full):
    if hour >= 18:
        return full // 2
    return full


class OrderService:
    def __init__(self, orders, clock):
        self.orders = orders
        self.clock = clock

    def place(self, sku):
        total = evening_total(self.clock().hour, 100)
        self.orders.append({"sku": sku, "total": total})
        return {"total": total}
