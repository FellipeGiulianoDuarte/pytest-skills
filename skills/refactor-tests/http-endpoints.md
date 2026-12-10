# HTTP endpoints

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `route-handlers.md` (MIT). The shape below is pytest, not a Vitest route harness.

An **HTTP test** sends one request and checks the status, the body, and the follow-up effect. Prefer the project's own client fixture. When the project has none, use Starlette or FastAPI `TestClient`, or `httpx` with `ASGITransport`, against the app object. Use a real server only when the overlay says so. Fake only the outside world.

The handler stays thin. Parsing and decisions are pure functions, so these tests cover each outcome once.

## Rules

1. **HTTP in, HTTP out.** The test does not call the handler as a private function and does not patch it. Arrange through the routes a caller can hit.
2. **One status per test.** Each further reason for the same status is tested where it is decided, with one test of that status here.
3. **The request is written in the test.** Helpers only arrange.
4. **Isolated records.** Every test uses ids of its own.
5. **One example per test.** A follow-up request only observes.
6. **Time is injected** or uses the project's clock fixture. Do not sleep.

## Cases

For each route, one test for each that applies:

- **Every status** the handler answers with, once.
- **Every outcome**, including a request that changes nothing, and what a follow-up read shows.
- **An outside dependency down**, and what the caller gets.
- **Work after the response**, and a request that must send nothing.
- **Time passing**, one example on each side.
- **Every setting the handler itself reads**, set and unset.

## Speed

**Budget: 100 ms per test** (`http_endpoint`). Usual causes: the app imported on every test instead of a fixture, a sleep, a retry backoff at production length, an outside service with no fake.

## Naming

`test_<method>_<path>_<status>_<example>`, for example `test_post_orders_201_one_item` and `test_post_orders_401_no_token`.

## Shape

```python
def test_post_orders_201_one_item(client, payments):
    response = client.post("/orders", json={"items": [{"sku": "mug", "quantity": 1}]})

    assert response.status_code == 201
    assert response.json() == {"id": "order-1", "total": 1200}
    assert payments.charges == [{"amount": 1200, "currency": "gbp"}]


def test_post_orders_401_no_token(client):
    response = client.post("/orders", json={"items": [{"sku": "mug", "quantity": 1}]})

    assert response.status_code == 401
    assert response.json() == {"error": "unauthorized"}
```

When the app is a plain function rather than a framework, call that function once per test with the method, path, and body, and assert the status and the body. Still one status per test, and still do not replace the function with a mock.
