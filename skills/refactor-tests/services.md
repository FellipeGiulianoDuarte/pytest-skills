# Services

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `services.md` (MIT). The shape below is pytest.

A **service test** constructs the service with a **fake** for each dependency that leaves the process, calls one public method, and checks what came back and what each fake now holds. Everything inside the process runs for real.

The service stays thin. Each decision is a pure function covered by [pure-functions.md](pure-functions.md), so the service tests cover each outcome once.

## Rules

1. **Real inside, fakes at the edge.** Only a dependency that leaves the process gets a fake. Build the service in the test, not from the app's singletons. Do not patch the service method under test.
2. **One fake per port.** The fake is typed against the project's port, lives next to that port, and keeps its rows in a public list or dict. A vendor fake implements the app's own port and records what it receives. Do not fake a vendor SDK's types. `unittest.mock` call counts are not a fake.
3. **A fake passes the round trips.** When a repository has an in-memory fake, the round-trip cases run against both implementations. A guard in the fake that no round trip covers is untested.
4. **Check state, not calls.** Assert the return value, then the state of each fake that changed, each compared whole. Assert a call only when the call itself is the requirement (it costs money, it counts against a rate limit), and then compare the fake's recorded list whole.
5. **Time and ids are arguments.** The service takes a clock and any id source through its constructor. The test fixes both. Do not sleep, and do not freeze the process clock when the service can take the time as an argument.
6. **Arrange through the service or the fake's rows.** Do not set private attributes.
7. **Fresh fakes per test.** Only constants are shared, so tests pass in any order.
8. **One example per test.**

## Cases

For each public method, one test for each that applies:

- **Every outcome**, including a call that changes nothing.
- **Every dependency failing**, and what was left written.
- **Repeats.** The same call twice, and a call after one that failed halfway.
- **Time passing**, by setting the injected clock. The edges of the bound belong to the pure function.
- **Every setting it reads**, set and unset.

## Speed

**Budget: 5 ms on fakes, 50 ms when a real database or subprocess is still in the test** (`service_fakes` and `service_or_db_real`). The 50 ms budget is for tests that already exist. Each one is a candidate to move onto fakes. Usual causes: a real database where a fake belongs, a sleep, a heavy setup.

## Naming

`test_<service>_<method>_<example>`, for example `test_order_service_place_one_item`.

## Shape

```python
def _service():
    orders = FakeOrderRepository()
    payments = FakePayments()
    service = OrderService(orders, payments, clock=lambda: NOW, ids=lambda: ORDER_ID)
    return service, orders, payments


def test_order_service_place_one_item():
    service, orders, payments = _service()

    result = service.place_order(customer_id="customer-1", items=[{"sku": "mug", "quantity": 1}])

    assert result == {"id": ORDER_ID, "total": 1200}
    assert orders.rows == [
        {"id": ORDER_ID, "customer_id": "customer-1", "total": 1200, "state": "pending", "placed_at": NOW}
    ]
    assert payments.charges == [{"order_id": ORDER_ID, "amount": 1200, "currency": "gbp"}]


def test_order_service_place_payments_down():
    service, orders, payments = _service()
    payments.fail_next(RuntimeError("503"))

    with pytest.raises(RuntimeError, match="503"):
        service.place_order(customer_id="customer-1", items=[{"sku": "mug", "quantity": 1}])
    assert orders.rows == []
```
