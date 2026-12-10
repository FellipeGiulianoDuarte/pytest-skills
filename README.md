# pytest-skills

**Agent skills that bring a Python project's pytest suite, names, and duplication up to a written standard.** Each skill reads the code, runs pytest, and does the work on a local branch. You review the result. Nothing is pushed and no pull request is opened.

Works with Claude Code, Cursor, Codex, and any agent that reads `SKILL.md`.

Inspired by and adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) (MIT, Copyright (c) 2026 Marek Kirejczyk). This repository is not affiliated with that project. The TypeScript and Vitest skills stay upstream; these are the pytest counterparts, plus a scoped mutation skill upstream does not ship. See [NOTICE](NOTICE) and [LICENSE](LICENSE).

## Skills

| Skill | What it does |
| --- | --- |
| [`/refactor-tests`](skills/refactor-tests/SKILL.md) | Rewrites the tests of a file, class, or branch to the rules for their type, covers every named case, and pushes each test to the fastest level that can still prove it. |
| [`/self-documented-code`](skills/self-documented-code/SKILL.md) | Renames a scope so each name explains itself and each concept has one name, keeps comments only for why, and updates the glossary. |
| [`/dont-repeat-yourself`](skills/dont-repeat-yourself/SKILL.md) | Gives each concept that was implemented more than once a single tested implementation. Identical copies are extracted. Differences and high-stakes code are asked, not silently merged. |
| [`/mutation-test`](skills/mutation-test/SKILL.md) | Runs mutmut on one module and the tests that cover it, then reports every survivor. Production code is not edited to make the score prettier. |
| [`/make-code-readable-again`](skills/make-code-readable-again/SKILL.md) | Runs refactor-tests, dont-repeat-yourself, and self-documented-code, in that order, until a round changes nothing. |

`/mutation-test` is a check. It is not part of the readability loop. The composer may recommend it when tests were rewritten.

Video, slides, eval-report, and pull-request workflow skills are out of scope here. Those live in the upstream repository.

## Install

**Claude Code**, all five skills:

```bash
claude plugin marketplace add FellipeGiulianoDuarte/pytest-skills
claude plugin install pytest-skills@fellipe-duarte
```

**Cursor, Codex, and other agents**, one skill at a time:

```bash
npx skills add FellipeGiulianoDuarte/pytest-skills --skill refactor-tests
```

Details, scopes, and the Codex notes: [docs/installation.md](docs/installation.md).

## Ten-line overlay

Skills read a project overlay so a private repository can plug in its own commands without forking these files. Copy [examples/overlay.minimal.yaml](examples/overlay.minimal.yaml) to `pytest-skills.yaml` at the repository root:

```yaml
commands:
  checks: "ruff check ."
  tests: "pytest {path}"
  suite: "pytest"
glossary: GLOSSARY.md
tests:
  runner: pytest
  durations_flag: "--durations=20"
  speed_budgets_ms:
    pure_function: 5
```

The same settings can live in `[tool.pytest-skills]` in `pyproject.toml`, or in a `## Pytest skills` YAML block in `AGENTS.md`. With no overlay, the skills detect `make` / `pytest` / `ruff` and say so in the report. The full schema is [docs/overlay.md](docs/overlay.md).

Then:

```text
/refactor-tests tests/test_pricing.py
/refactor-tests pr 123
/refactor-tests worst offenders
```

## What a skill will not do

- It runs only when you invoke it.
- It does not push, open a pull request, or merge.
- It does not change runtime behaviour. A bug is pinned with a passing test of today's behaviour and a skipped test of the intended behaviour.
- It does not add the first browser suite to a project that has none.
- It does not leave mutated source in the working tree.

## Example

[examples/sample-orders](examples/sample-orders) is a tiny package whose tests already follow the type-file shapes. It is not a product. `pytest examples/sample-orders` runs it.

## Development

```bash
pip install -r requirements-dev.txt
ruff check .
python scripts/validate_plugin.py
pytest
python evals/run_ab.py --smoke
```

The A/B harness and its latest numbers are in [evals/](evals/README.md).
