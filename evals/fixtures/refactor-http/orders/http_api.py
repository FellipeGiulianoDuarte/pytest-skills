def handle(method, path, body, payments_up=True):
    if path != "/orders":
        return 404, {"error": "missing"}
    if method != "POST":
        return 405, {"error": "method"}
    if not payments_up:
        return 503, {"error": "down"}
    if not body.get("items"):
        return 400, {"error": "empty"}
    return 201, {"id": "order-1", "total": 100 * len(body["items"])}
