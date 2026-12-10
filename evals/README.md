# Evaluations

Each skill has at least three cases under [cases/](cases/). A case is the eval shape from Anthropic's skill guide: a query, a fixture, and the behaviour that should hold. [fixtures/](fixtures/) are small pytest projects. `heldout/` is not copied into the agent workspace. The grader runs it afterwards.

[graders.py](graders.py) scores an edited workspace with scripts: the suite passes, held-out behaviour still holds, a bug is pinned rather than fixed, wall time drops, duplicate bodies match the expected count, external names stay, the glossary is updated, mutmut's source is unchanged, and a `--write-tests` run raises the kill rate. Duplicate detection compares a normalized AST: parameter names are positional and docstrings are ignored, so renaming `amount` to `amount_cents` still counts as the same implementation. A logic edit does not. There is no LLM rubric in the default grade.

[run_ab.py](run_ab.py) prepares a fresh copy and a prompt per arm. `with_skill` includes the skill files. `without_skill` gets the same user request and the same operational rules (edit only this directory, do not push). The harness does not answer either arm itself.

```bash
python evals/run_ab.py --smoke
python evals/run_ab.py --prepare-all --runs 2 --out /tmp/ab
# run an agent on each /tmp/ab/<case>/<arm>/run-<n> using PROMPT.txt
python evals/run_ab.py --grade-dir /tmp/ab --agent cursor-task --model grok-4.7
python evals/run_ab.py --aggregate evals/results/raw
```

`--agent-cmd` is intentionally not a hidden simulator. To drive a headless agent, point your own command at `PROMPT.txt` and the `workspace` directory, then grade.

Latest numbers, including how the arms were run: [results/benchmark.md](results/benchmark.md).
