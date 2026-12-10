---
name: refactor-tests
description: Rewrites pytest tests to the written rules for each test type (pure functions, services, HTTP endpoints, database round trips, and browser journeys), covers every named case, and pushes each test to the fastest level that can still prove it. Use when the user runs /refactor-tests on a pytest file, class, pull request, or the slowest tests.
argument-hint: "[path | pr <number|url|branch> | worst offenders]"
disable-model-invocation: true
---

# Refactor tests

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `refactor-tests` (MIT). The type rules here are for pytest. Vitest, pnpm, PGlite, and Playwright are not required.

Each **test type** has its own file next to this one. Find the type of each test in scope, read that file, and apply it.

| Test type | File | Default budget |
| --- | --- | --- |
| Pure functions | [pure-functions.md](pure-functions.md) | 5 ms |
| Services | [services.md](services.md) | 5 ms on fakes, 50 ms if a real database remains |
| HTTP endpoints | [http-endpoints.md](http-endpoints.md) | 100 ms |
| Database round trips | [round-trips.md](round-trips.md) | 50 ms |
| Browser journeys | [browser.md](browser.md) | 3 s, or the overlay |

**Never add browser tests to a project that has none.** Do not add Playwright, a browser runner, or a browser test file, and do not read [browser.md](browser.md) except for that rule. A case only a browser could prove goes in the report as untested.

## Non-negotiable

- **Do not mock the unit under test.** A test that patches the function it claims to test is deleted, after a real test covers the behaviour. Mocks sit at the edge: an LLM, S3, a vendor API, anything out of process.
- **One named test per case.** Do not hide a second example inside one test. Split them.
- **A bug is pinned, not fixed.** Leave production behaviour as it is. Add a passing test of today's result and a skipped or strict `xfail` test of the intended result. Do not "correct" the implementation in this skill.
- **Remove a test only after proof.** Temporarily break the behaviour, confirm a remaining test goes red, then revert the break. With no red test, the slow test stays.
- **Measure before claiming a budget.** Use the durations plugin and `speed_table.py`. If a real database cannot meet 50 ms, report the measured number. Do not pretend the budget was met, and do not silently loosen it.
- **No push, no pull request.** One new local branch, unpushed, one commit per round. `pnpm` is not a command here; use the overlay.

## Checklist

- [ ] Overlay loaded, or the report says no overlay was found
- [ ] Baseline recorded with `durations_plugin.py` and `speed_table.py`
- [ ] Every test in scope classified, and its type file applied
- [ ] One test per case; the unit under test is not mocked; sleeps and fixed delays are gone
- [ ] Each found bug has a passing pin and a skipped test for the intended behaviour
- [ ] A removal was proved by a temporary red test
- [ ] The suite passes. Shuffle and one-at-a-time ran when the overlay has those commands
- [ ] The category table is in the report, including anything still over budget

## Overlay

```bash
python scripts/load_overlay.py --root <project>
```

`resolved.commands.tests` runs one file (`{path}`, `{file}`, `{node}`). `resolved.commands.suite` is the baseline. `resolved.tests.speed_budgets_ms` overrides the table above. `resolved.tests.db_fixture` and `db_notes` are how the database is built; do not assume a particular engine. Full key list: [docs/overlay.md](../../docs/overlay.md).

## Goal

The **scope** is the file, class, pull request, or "worst offenders" you were asked for. Worst offenders means the slowest tests from the durations log. You are done when:

1. Every test in scope follows its type file, including naming and shape.
2. Every case that type file lists has its own test, at the fastest level that can prove it.
3. Costs are within the measured budgets, or reported with the measured baseline.
4. Every test outside pure functions has a push-down verdict: stays, moves, or removed.

## Order

Baseline, push down, the type's rules and cases, then speed fixes. Polish a test only after it has its final level.

## Push down

The ladder, fastest first: pure function, service, HTTP endpoint, round trip, browser. A test stays at a slow level only for what only that level can prove.

| Level | Stays | Moves down |
| --- | --- | --- |
| Browser | One journey per critical flow, and what needs a real browser | Edge cases, to HTTP or pure tests |
| HTTP endpoint | Each status once, each outside service's wiring, each follow-up effect | Every further reason for a status |
| Service | Each outcome once, and what lands in the fakes | Decisions, to pure functions |
| Round trip | SQL behaviour, filter edges, and locks | Mapping written in Python |

**Extract to test** when the code holds a real decision. Move the code unchanged. A pass-through made public only for a test stays private, and the verdict is stays.

**Proof** before a move or a delete, one check per assertion: name the faster test (write it first if needed), break that behaviour, confirm a remaining test goes red, revert the break.

## Assertions

Plain `assert` on the whole value. `pytest.approx` only for floats. One assertion group per fact, in the order a reader asks: what came back, then each effect. Write out every value the test can know. Match a generated id by its shape, not with a bare truthiness check.

## Pin a bug

```python
def test_save10_today_subtracts_ten_cents():
    assert price_cents(1, 1000, "SAVE10") == 990


@pytest.mark.skip(reason="bug: SAVE10 should take ten percent off")
def test_save10_should_take_ten_percent():
    assert price_cents(1, 1000, "SAVE10") == 900
```

The skipped test is the intended behaviour. The passing test pins today. Production code stays on today's result.

## Speed

`<skill-dir>` is the folder holding this file. Suite cost is CPU time (`user` + `sys` from `/usr/bin/time -p` on `commands.suite`), which may rise by at most `suite_cpu_increase_max` (default 25%). Wall clock is what you show per test; it is not the suite gate.

1. On a clean checkout, record suite CPU time, test count, and per-test cost.
2. Write a map JSON (`file_budget_ms`, `categories` with `budget_ms`, `files` from path to category). A file that mixes fakes and a real database takes the real category.
3. Run:

```bash
PYTHONPATH="<skill-dir>/scripts${PYTHONPATH:+:$PYTHONPATH}" \
  PYTEST_SKILLS_SPEED_LOG=/tmp/pass.log \
  pytest -p durations_plugin -q <scope>
python <skill-dir>/scripts/speed_table.py --map /tmp/map.json /tmp/pass.log
```

Re-run files that `--over` lists, and pass those logs too, so one noisy pass does not mark a test over budget. The table uses the median of the reruns for the budget check.

Price a split before multiplying setup. Fix a slow test by preparing once per run, then by replacing an out-of-process dependency with a fake where the type allows it, and only then by sharing a read-only fixture. Each fix is a round. A missed budget is reported with its cause. Suggest a template database cloned per test when setup is the cause. Do not add `time.sleep`.

## Report

- The category table, before and after.
- Each test moved or removed, and the test that now covers it.
- Suite CPU time and test count, before and after.
- The slowest tests, and each test still over budget with its cause.
- Bugs pinned, and duplicates outside the scope.
- Browser cases left untested because the project has no browser suite.

Put the table in the final summary. Add a `## Test speed` section to a pull request only when the user asked to describe one. This skill does not open the pull request.
