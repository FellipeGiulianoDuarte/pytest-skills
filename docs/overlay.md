# Project overlay

[← README](../README.md)

Every skill starts by loading a project overlay. The overlay is where a repository puts its commands, glossary path, extra names that must not change, database fixture, and browser gate. The published skills do not contain those.

## Contents

- Discovery
- Running the loader
- Keys
- Defaults
- Rules an overlay cannot turn off

## Discovery

Stop at the first hit, looking at the git root (or the directory you started from when there is no git root):

1. `pytest-skills.yaml` or `.pytest-skills.yaml`
2. `[tool.pytest-skills]` in `pyproject.toml`
3. A `## Pytest skills` section in `AGENTS.md` whose first fenced `yaml` block is the overlay

If none of these exist, the skill uses the defaults below and says in its report that no overlay was found.

A ten-line file is enough to start. [examples/overlay.minimal.yaml](../examples/overlay.minimal.yaml) is one. The machine-readable schema is [schemas/overlay.schema.json](../schemas/overlay.schema.json).

## Running the loader

From a checkout of this plugin:

```bash
python scripts/load_overlay.py --root /path/to/your/project
```

Each skill also carries `scripts/load_overlay.py`, so a skill copied on its own still loads the overlay. The script prints one JSON document: `found`, `source`, the raw `overlay`, the `resolved` settings, and `defaults_used`.

## Keys

```yaml
commands:
  checks: "ruff check ."       # lint and types, before and after each round
  tests: "pytest {path}"       # may include {file}, {node}, {path}
  suite: "pytest"
  format: "ruff format"
  shuffle: "pytest -p randomly --randomly-seed=1 {path}"
  one_at_a_time: "pytest -n 0 {path}"

glossary: GLOSSARY.md          # omit the key when the project has no glossary

never_rename:                  # additions to the built-in external-contract list
  - legacy_event_name

rename_follow_ups:
  - when: "API schema field"
    do: "regenerate the client and commit it with the rename"

comments:
  keep_only_why: true
  rewritten_prefix: null       # when set, every rewritten comment starts with this
  after_delete: null           # command to run after the comments round

dry:
  exemption_lists: []          # also edit these files when a symbol is deleted
  max_complexity: null         # every function the skill touches stays at or below this
  shared_helper_tests: "pytest file next to the helper"
  forbidden_test_kinds: []

tests:
  runner: pytest
  source_paths: []
  test_paths: []
  db_fixture: null
  db_notes: null
  durations_flag: "--durations=20"
  speed_budgets_ms:
    pure_function: 5
    service_fakes: 5
    service_or_db_real: 50
    http_endpoint: 100
    file_setup: 100
    browser: 3000
  suite_cpu_increase_max: 0.25
  browser:
    docs: null                 # read this instead of inventing a browser runner
    command: null
    mutate_command: null
    notes: null

mutation:
  tool: mutmut
  source_paths: []
  dev_dependency: null         # where to add mutmut if it is missing
  run: "mutmut run \"{module}*\""
  results: "mutmut results"
```

`never_rename` entries are extra names. They do not replace the built-in list.

## Defaults

When a key is missing:

- **Checks and tests.** A `make` target named `checks`, `test`, or `lint` when the Makefile has one; otherwise `uv run pytest` when the project uses uv; otherwise `pytest`. Format and lint fall through to `ruff format` and `ruff check`. Commands documented in the README are preferred when they are the ones the Makefile already names.
- **Glossary.** `GLOSSARY.md`, then `docs/glossary.md`, then a doc whose name or opening calls itself a glossary or a ubiquitous language. A project with none stays with none.
- **Shuffle.** `pytest-randomly` when it is a dependency. Otherwise the skill skips shuffle and says so.
- **One at a time.** `pytest -n 0` when pytest-xdist is a dependency. Otherwise a normal pytest run is already one process.
- **Speed budgets.** The table above. Measure first. If the project's database fixture cannot meet 50 ms, report the measured baseline. Suggest a cheaper setup (migrate once, clone the database per test) rather than pretending the budget was met.
- **Mutation.** mutmut, one module and the tests that cover it. A full-tree run only happens when the user names the whole tree.

## Rules an overlay cannot turn off

- The skill runs only when the user invokes it.
- No `git push`, no opening or merging a pull request, no auto-merge.
- Work happens on a new local branch, left unpushed, with one commit per round.
- Runtime behaviour stays, except where `/dont-repeat-yourself` phase 2 was explicitly approved.
- A bug that is found is pinned: a test of today's behaviour, plus a skipped or strict xfail test of the intended behaviour. The production code is not fixed.
- The first browser test, Playwright, or a browser runner is never added to a project that has none.
- Mutation testing does not leave mutated source in the working tree.
