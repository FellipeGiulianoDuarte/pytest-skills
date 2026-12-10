---
name: make-code-readable-again
description: Runs refactor-tests, dont-repeat-yourself, and self-documented-code on one Python scope, in that order, in rounds, until a round changes nothing. Use when the user runs /make-code-readable-again on a repository, pull request, path, or concept.
argument-hint: "[repository | pr <number|url|branch> | path | concept]"
disable-model-invocation: true
---

# Make code readable again

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `make-code-readable-again` (MIT). The three skills it runs are the pytest versions in this plugin.

Run the three readability skills on one scope, in order, until a round changes nothing. Arguments: `$ARGUMENTS`. If the agent does not fill that in, take them from the user's message.

The **scope** is what the user names. With no scope, use the whole repository. Every skill in a round gets this same scope.

`/mutation-test` is not in this loop. It is a check, not a readability rewrite. The report may recommend it for modules whose tests were rewritten.

## The round

Read and follow each skill in full. Do not skip a rule because this composer is short.

| Order | Skill | File |
| --- | --- | --- |
| 1 | `refactor-tests` | [../refactor-tests/SKILL.md](../refactor-tests/SKILL.md) |
| 2 | `dont-repeat-yourself` | [../dont-repeat-yourself/SKILL.md](../dont-repeat-yourself/SKILL.md) |
| 3 | `self-documented-code` | [../self-documented-code/SKILL.md](../self-documented-code/SKILL.md) |

When the round includes tests, also read the type file that applies, from the refactor-tests folder: [../refactor-tests/pure-functions.md](../refactor-tests/pure-functions.md), [../refactor-tests/services.md](../refactor-tests/services.md), [../refactor-tests/http-endpoints.md](../refactor-tests/http-endpoints.md), [../refactor-tests/round-trips.md](../refactor-tests/round-trips.md). Read [../refactor-tests/browser.md](../refactor-tests/browser.md) only when the project already has browser tests.

## Non-negotiable

These come from the three skills. They still hold when you are running all three:

- **Pin a bug. Do not fix it.** Passing test of today's behaviour, skipped test of the intended behaviour.
- **Do not mock the unit under test.** One named test per case. Remove sleeps.
- **Do not extract or unify high-stakes code** (money, fees, tax, prices, auth, permissions, migrations, locking) and do not unify a behaviour difference. Identical copies of a fee or a tax stay duplicated in an unattended run. List those as questions at the end of the round. If a round deleted one of those copies, put it back.
- **Extract identical, non-critical copies**, tests first. Remove pass-through wrappers.
- **The glossary term is the name.** External contracts, including ugly serialized keys and environment variables, stay. Delete narrative comments. Keep why comments. Do not change assertion values.
- **No push, no pull request.** One branch for the whole run, unpushed. Each skill's work is its own commits.

## Checklist

- [ ] Overlay loaded once, and every skill uses it
- [ ] Round 1: refactor-tests, then dont-repeat-yourself, then self-documented-code
- [ ] Green between skills. A skill starts only when checks and tests pass
- [ ] Questions from dont-repeat-yourself queued to the end of the round, not asked in the middle
- [ ] Stopped when a round changed nothing, and after three rounds at most
- [ ] Report includes each skill's headline numbers, and a mutation-test recommendation where tests were rewritten

## Stop

After each round, compare the scope with the round's start. Stop when a round changes nothing, and after **three rounds** at most. A second round is for helpers extracted in the first round whose tests and names that round never saw.

If checks fail before the first round, stop and report it.

## Report

- Per skill, per round: tests and speed before and after, clusters extracted, names renamed, comments deleted.
- Questions still waiting, if any.
- What still reads badly and why it was left (out of scope, external contract, behaviour change, high-stakes).
- Modules whose tests changed, as candidates for `/mutation-test`. Do not run it inside this skill.
