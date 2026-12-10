# Pure functions

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `pure-functions.md` (MIT). The shape below is pytest.

A **pure function** computes its output from its input alone: no I/O, no clock, no randomness, no state it changes. Its test is one example: this input gives that output.

## Rules

1. **Pure first.** Domain decisions live in pure functions. A service, repository, or endpoint gathers input, calls the function, and acts on the output. Pass the time and any id in as arguments.
2. **Input, call, output.** Build the input, call the function once, compare the whole output with `assert fn(input) == output`. Both sides are literals written in the test.
3. **One example per test.** Each example differs from its neighbours in one visible way, and the name says what that is. Independent examples may be parametrized only when each parameter set is still one named case. Do not hide a second case in the same function body.
4. **Tested directly.** Call the function from its own module's test file, not only through the class that uses it.

## Cases

For each non-trivial pure function, one test for each that applies:

- **Every branch.** One example per path.
- **Every edge of a bound.** One just inside, one just outside, one exactly on it.
- **Empty and full input.** An empty string, list, or dict, and one with every optional field set.
- **Values at a type's edge.** Zero, a negative number, the longest allowed string, characters outside ASCII.

A one-line rename, getter, or pass-through needs no test of its own.

## Speed

**Budget: 5 ms per test** (overlay `pure_function` when set). A pure function has nothing to wait for. Over budget means hidden I/O or an input that is larger than the case needs.

## Naming

`def test_<function>_<example>():`. A class per function is fine when the module has several functions. The example is a few words: `test_slug_of_plain_title`.

## Shape

```python
def test_slug_of_plain_title():
    assert slug_of("Show mileage as a chart") == "show-mileage-as-a-chart"


def test_slug_of_title_ending_in_punctuation():
    assert slug_of("Fix: plates!") == "fix-plates"
```
