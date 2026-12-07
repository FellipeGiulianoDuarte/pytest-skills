# Database round trips

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `round-trips.md` (MIT). The database is the project's, named by the overlay, not a particular embedded engine.

A **round trip** checks that a repository stores a value faithfully: write it through the repository, read it back, compare the whole value.

## Rules

1. **Short.** Build the value, write it, read it back, compare. The steps are visible in the test.
2. **Storage, not behaviour.** Filtering policy and state changes belong in the service, tested there with fakes. Mapping written in Python is extracted to a pure function and moved unchanged. Logic in SQL stays here, covered by its filter edges.
3. **Whole value.** The read-back equals the value written.
4. **One example per test.** Nullable columns all empty against all filled, an empty JSON column against a full one, a value at a type's edge.
5. **Isolated keys.** Every test writes its own ids, so order does not matter.
6. **The fake too.** When a repository has an in-memory fake, the same cases run against both, with `pytest.mark.parametrize` on the implementation. A case the fake fails is a fake to fix, not a case to skip.
7. **Use the overlay fixture.** `tests.db_fixture` is the fixture name. `tests.db_notes` says how the database is created. Do not invent a second database.

Locking is the exception to rule 2: a repository may read, change, and write under a lock because the lock is a storage guarantee. Any non-trivial decision under the lock is a pure function. Give each guarantee its own test.

## Cases

For each repository method, one test for each that applies:

- **Every shape of a stored item.**
- **Every way to read it back.**
- **A missing item.**
- **Every edge of a filter.** One item just inside, one just outside, one on the bound.
- **Every guarantee a lock makes.**

## Speed

**Budget: 50 ms per test** (`service_or_db_real`). Measure first. When setup is the cost, migrate once per session and clone or snapshot per test. Report the measured baseline when 50 ms is impossible on this fixture, and say what the cheaper setup would be. Do not mark the budget met.

Usual causes: migrations per test, more writes than the case needs, a sleep in a lock test.

## Naming

`test_<repository>_<entity>_round_trip_<example>`, for example `test_order_repository_round_trip_new_order`.

## Shape

```python
def test_order_repository_round_trip_new_order(db):
    repository = OrderRepository(db)
    repository.save(NEW_ORDER)
    assert repository.order(NEW_ORDER["id"]) == NEW_ORDER
```

`NEW_ORDER` carries an id no other test writes.
