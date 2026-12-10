---
name: dont-repeat-yourself
description: Finds concepts implemented more than once in a Python scope and gives each identical, non-critical copy one well-tested implementation. Behavioural differences and high-stakes code (money, auth, migrations, locking) are listed for a decision instead of changed. Use when the user runs /dont-repeat-yourself on a repository, pull request, path, or concept.
argument-hint: "[repository | pr <number|url|branch> | path | concept]"
disable-model-invocation: true
---

# Don't repeat yourself

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `dont-repeat-yourself` (MIT). Checks, tests, and extraction limits come from the project overlay.

Find every concept implemented more than once and give the safe copies one well-tested implementation. Arguments: `$ARGUMENTS`. If the agent does not fill that in, take them from the user's message.

The **scope** is what the user names. With no scope, use the whole repository. For a pull request, compare its new code with the whole repository: reuse a helper that already exists; extract when the pull request adds a second copy; report other copies outside the pull request and leave them.

## Non-negotiable

Phase 1 is unattended. These decide what you may change before anyone answers.

- **Extract only identical, non-critical copies.** Compare every branch. Any difference in boundaries, empty input, errors, or side effects means the cluster is Ask, not Extract.
- **High-stakes code is Ask even when the copies match.** Money, fees, tax, prices, auth, permissions, data migrations, and locking or concurrency stay as they are in phase 1, including when the copies are identical and the name or docstring says so. Do not extract them and do not unify them while nobody has answered. If an unattended run would delete one of those copies, undo it. The copies must still be there at the end.
- **Do not unify a behaviour difference.** Two auth checks that disagree (one strips whitespace, one does not) both stay. Report the difference. Do not pick a winner.
- **A pass-through wrapper is a duplicate.** Remove it and call the wrapped function.
- **Tests for a new helper are written before callers move**, in the place `dry.shared_helper_tests` describes. Honour `dry.forbidden_test_kinds`.
- **No push, no pull request.** One new local branch, unpushed, one commit per cluster.

## Checklist

- [ ] Overlay loaded, or the report says no overlay was found
- [ ] Baseline checks and tests passed before any edit
- [ ] Inventory written: one line of intent per function and notable block
- [ ] Each cluster marked Extract now, Ask, or Report only
- [ ] Extract now: tests first, then the helper, then every call site, then delete the copies
- [ ] Ask clusters left untouched and listed at the end
- [ ] Checks and tests still pass

## Overlay

```bash
python scripts/load_overlay.py --root <project>
```

Use `resolved.commands`. When a symbol is deleted, also remove it from every path in `dry.exemption_lists` in the same change. When `dry.max_complexity` is set, every function you touch stays at or below that cyclomatic complexity. If the only legal proof is a slower test kind the overlay forbids, say so and either use the allowed kind or move the logic to the layer the project tests with pytest. Full key list: [docs/overlay.md](../../docs/overlay.md).

## What counts as a duplicate

A **cluster** is two or more implementations of one concept, by intention, not by matching text. Inline blocks count.

- Non-trivial logic: two copies are enough.
- A one- or two-line expression: three or more copies.
- A pure pass-through wrapper is a duplicate of what it wraps.

Work inside one layer. Across layers, extract only pure functions, placed where the project's dependency rules allow. Other cross-layer duplication is report-only.

## Rules

1. **Semantics stay the same**, except where the user approves a unification in phase 2.
2. **Checks and tests pass** before you start. If they fail, stop.
3. **Callers' tests stay**, except shared helpers and a unification the user approved. Expected values stay written out in each test.
4. **External contracts keep working.** A replaced published helper stays as a thin export of the new one.

## Extractions

- A pure function when one is possible, named for the concept.
- In the nearest existing module for that subject. Never a new `utils` or `helpers` module.
- With its own pytest file, examples taken from every former call site, written before the call sites move.

## Phase 1

1. **Baseline** on a new branch. Stop if checks fail.
2. **Inventory.** One line of intent per function, type, and notable inline block.
3. **Cluster.** Sort each cluster:
   - **Extract now:** one concept, behaviour identical, not high-stakes.
   - **Ask:** any behavioural difference; copies that match but may be different concepts; anything high-stakes, even when identical.
   - **Report only:** cross-layer duplication that is not a shareable pure function.
4. **Extract in rounds.** One Extract now cluster per round: tests, shared code, call sites, delete the old copies. If a check goes red, undo the round and move the cluster to Ask.
5. **Move helpers** that are about the new module's subject into it, in a separate commit. A helper bound to a caller's private state stays.
6. **Sweep.** No Extract now copy remains.

## Phase 2

Present every Ask cluster in one batch, numbered, each with the call sites as `file:line`, the shared intention, every difference, the proposed signature, and a recommendation: unify (say which behaviour), keep the differences as options, or leave separate. Leave separate when keeping the differences would take more than two or three options.

Apply answers in the same session, one commit per cluster. A cluster with no answer stays as it is. When this skill is run unattended, stop after the list. Do not guess the answer.

## Report

- Clusters extracted, helpers moved, wrappers removed, copies deleted.
- Ask clusters left, with the differences.
- Report-only duplication, and copies outside a pull-request scope.
- Check results before and after.
