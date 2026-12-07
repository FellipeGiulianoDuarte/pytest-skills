---
name: mutation-test
description: Runs mutmut on one Python module and the tests that cover it, then reports each surviving mutant with a suggested test or a reason it does not matter. Does not edit production code unless the user passed --write-tests. Use when the user runs /mutation-test on a module or on the modules a branch changed.
argument-hint: "[module.py | pr <number|url|branch> | module.py --write-tests]"
disable-model-invocation: true
---

# Mutation test

Run mutmut on **one module** and the tests that cover it. Report every survivor. This skill does not replace `/refactor-tests`: that skill proves a removal by breaking behaviour by hand. This one asks the tool.

There is no upstream mutation skill. The scoped runner is `scripts/run_mutmut.py`. How mutmut is configured, and what an equivalent mutant is, is in [reference/mutmut.md](reference/mutmut.md). Read it before the first run on a project.

## Non-negotiable

- **A target is required.** `/mutation-test pkg/module.py`, or `/mutation-test pr` for modules the branch changed. With no target, stop and ask. Do not mutate the tree.
- **Do not edit the module to raise the score.** A survivor is a missing test or an equivalent mutant, not a licence to change production code.
- **Default is report-only.** Add tests only when the user passed `--write-tests` or asked to add tests after seeing the list.
- **The working tree comes back clean.** `run_mutmut.py` deletes `mutants/` and restores any config it wrote. Do not leave a mutant applied (`mutmut apply` is off limits).
- **Do not require a 100% kill rate.**
- **No push, no pull request.** When you add tests, they go on a new local branch, unpushed.
- **Do not install mutmut** unless the user asked to install it. If it is missing, the script exits 2 with the dependency line. Report that and stop.
- **A package named `src` is not a mutmut target.** mutmut rejects import names that start with `src.`. Use the package inside it.

## Checklist

- [ ] Explicit module (or the modules a `pr` argument changed)
- [ ] Overlay loaded, or the report says no overlay was found
- [ ] Covering tests pass on unmutated code
- [ ] `scripts/run_mutmut.py` ran, and `mutation-report.json` is still the file that script wrote
- [ ] `mutants/` is gone and the module's bytes match the pre-run hash
- [ ] Each survivor has its diff plus a suggested test or a reason it does not matter
- [ ] Production code was not edited, except tests when `--write-tests` was passed

## Overlay

```bash
python scripts/load_overlay.py --root <project>
```

`mutation.tool` stays mutmut for this skill. `mutation.dev_dependency` is where the project adds the dependency (report that path; do not edit it unless asked). When `tests.browser.mutate_command` is set, mention it in the report and do not reimplement that browser harness. Full key list: [docs/overlay.md](../../docs/overlay.md).

## Run

From the project root, with this skill's `scripts/` available:

```bash
python <skill-dir>/scripts/run_mutmut.py <module.py> --tests <test_file.py> --root .
```

Repeat `--tests` for every file that covers the module. Omit `--tests` only when the script can see the imports itself. The script writes `mutation-report.json`, restores the tree, and prints killed / survived / kill rate.

Leave that file as the script wrote it. Do not replace it with a summary. Each mutant object has a `status` of `survived` or `killed`. A hand-written report fails the skill. With `--write-tests`, add tests and run the script again so the file on disk is the script's last output.

If the project already has `[tool.mutmut]` scoped to this module, the script uses it. If that table points at a wider tree, the script exits 5 and you stop. Do not rewrite the table to force a run.

## Report

One row per survivor, from `mutation-report.json`:

- the mutant id
- the diff (`mutmut show` output, already in the report)
- either a suggested test that would kill it, or a reason it does not matter (equivalent mutant, defensive branch, generated code)

Also state the kill rate, the tests that were selected, and that the source hash matched after the run.

## Adding tests

Only with `--write-tests`, after the report exists, on the same unpushed branch:

1. For each survivor that matters, add a pytest that fails on that diff and passes on the original.
2. Do not change the module. Re-run `run_mutmut.py` and record the new kill rate.
3. Stop when the new tests pass on the original and the source hash is unchanged. Leftover equivalent mutants stay in the report with a reason.

## Pull request mode

`/mutation-test pr` lists Python modules the branch changes under the project's source paths, and runs the skill on each. It does not mutate tests, migrations, or files the overlay's mutation config excludes. A branch with no Python modules is a report, not a run.
