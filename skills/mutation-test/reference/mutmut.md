# mutmut, scoped to one module

## Contents

- What this run is for
- Why the script writes config
- Reading a survivor
- Equivalent mutants
- What not to leave behind

## What this run is for

Mutation testing changes the module in small ways and checks that the tests fail. A survivor is a change no test noticed. The full pytest suite still belongs to CI. This skill never starts a whole-tree run unless the user named the whole tree.

## Why the script writes config

Current mutmut reads `source_paths`, `only_mutate`, and `pytest_add_cli_args_test_selection` from `[tool.mutmut]` in `pyproject.toml` or from `[mutmut]` in `setup.cfg`. The `run` command takes mutant names, not a path. `scripts/run_mutmut.py` therefore:

1. Refuses a `[tool.mutmut]` table that is wider than the target module.
2. Otherwise writes a run-only `setup.cfg` section and deletes it afterwards.
3. Sets `use_git_change_detection = false` for that run, so a module with no commits is still mutated.
4. Reads `mutants/**/*.meta` for killed and survived, calls `mutmut show` for each survivor, then deletes `mutants/`.

Do not hand-edit that config into the project unless the project wants a permanent `[tool.mutmut]`. Prefer the project's existing table when it is already scoped to the module.

mutmut rejects a module whose dotted name starts with `src.`. A layout of `pkg/module.py` imported as `pkg.module` works. A top-level package that is itself named `src` does not.

## Reading a survivor

`mutation-report.json` has `killed`, `survived`, `kill_rate`, and `survivors[].diff`. The diff is a unified diff against the original module. Exit code 0 in mutmut's meta means the mutant survived. Exit code 1 or 3 means a test killed it.

## Equivalent mutants

Suggest a test when the diff can change an observable result: a different return value, a branch that skips a write, a comparison that flips.

Say the mutant does not matter when:

- the diff cannot change a value any caller can observe (an equivalent mutant)
- the branch is defensive against a state the type already forbids
- the code is generated

Do not delete the production branch to make an equivalent mutant disappear.

## What not to leave behind

No `mutants/` directory, no applied mutant in the source file, no `setup.cfg` section the script added. The script's source hash in the report is the check. If it does not match, stop and restore the file before doing anything else.
