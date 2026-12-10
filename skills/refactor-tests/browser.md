# Browser tests

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `browser.md` (MIT). This file does not assume Playwright.

**If the project has no browser tests, stop.** Do not add a browser test, a browser dependency, or a browser config. Do not read the rest of this file. A case only a browser could prove goes in the report as untested.

If the project already has browser tests, follow `tests.browser.docs` and run `tests.browser.command`. Do not run a raw browser runner when the overlay names a wrapper. Repeated flakiness runs are optional and must follow `tests.browser.notes`.

## Rules

1. **Whole app, outside world faked.** Do not add this layer if it does not exist.
2. **What the user sees.** Find elements by role, then label, then text. Assertions stay in the test.
3. **One journey per test.** Edge cases move down to HTTP or pure tests.
4. **No fixed sleep.** Wait on the thing the user is waiting for.
5. **A retry is a failure to fix**, not a setting to raise.

## Cases

Only for a flow the project already covers:

- The flow once, to its outcome, including what is still there after a reload.
- One failure the user recovers from.
- What only a real browser proves for that flow.
- Signing in through the UI, once, if a test already does that.

## Speed

**Budget: 3 s per test**, or `speed_budgets_ms.browser`. Measure with the project's browser command. The suite's CPU-time gate still applies.

## Naming

Name who does what and the outcome: `test_customer_buys_a_mug`.
