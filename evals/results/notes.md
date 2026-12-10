## How the arms were run

Independent Cursor task subagents, one clean context per run. Each run got a fresh copy of the fixture and the same user query. The with-skill arm also received the skill files. The without-skill arm did not. The agent was told not to read the other arm or this repository.

The model used for a given table is named in the analyst note for that table. Both arms of a case used the same model.

## Why /refactor-tests ties

`/refactor-tests` ties at the ceiling on these fixtures. Both arms score 1.000, and the project tests finish in about 0.16 seconds either way. The fixtures are a handful of cases: split examples that already sit in one function, pin a bug the test names, delete a `sleep`, and stop mocking the unit under test. A capable model does that from the slash command alone, so the skill has nothing left to pull ahead on.

That is a limit of the fixtures, not a measurement of speed on a slow suite. A representative suite — each integration test creating a database and running every migration — is hard to reproduce as a small self-contained project, and these fixtures do not. Real-world speed gains need a suite that is actually slow. This benchmark does not claim one.

## Duplicate detection

The `body_count` grader compares a normalized AST: parameter names become positional (`_a0`, `_a1`, …) and the leading docstring is dropped. Renaming `amount` to `amount_cents` still counts as the same `fee_cents` implementation. A change to the arithmetic does not.
