---
name: self-documented-code
description: Renames Python names in a scope so each name explains itself and each concept has one name, keeps comments only for why, and updates the project glossary. Leaves external contracts unchanged. Use when the user runs /self-documented-code on a repository, pull request, path, or concept.
argument-hint: "[repository | pr <number|url|branch> | path | concept]"
disable-model-invocation: true
---

# Self-documented code

Adapted from [marekkirejczyk/skills](https://github.com/marekkirejczyk/skills) `self-documented-code` (MIT). Commands, the glossary path, and extra frozen names come from the project overlay.

Rename the code in a scope so that a reader who sees only a name, at the place it is used, knows what it holds. Arguments: `$ARGUMENTS`. If the agent does not fill that in, take them from the user's message.

The **scope** is what the user names: the repository, a pull request or branch (only names and comments that change adds, plus whatever must change with them), a directory, a file, or a concept. With no scope, use the whole repository.

## Non-negotiable

These are the rules generic renaming gets wrong. Follow them even when a shorter edit looks cleaner.

- **The glossary term is the name.** When the glossary already names a concept, that term is the identifier. Do not invent a longer synonym (`invoice_total_cents` when the entry says `invoice_total`).
- **Do not rename a name that already meets the standard.** A public function that already says what it returns stays, even if another name sounds nicer. Rename `tmp`, `data`, and a concept whose glossary term is a different word. Leave the good name, and add that exact name to the glossary if it is missing. A taste rename that breaks an existing function name fails this skill.
- **External contracts stay.** Serialized keys, public routes and fields, database tables and columns, event names, environment variables, config keys, CLI flags, published exports, and names a framework owns are reported and not renamed. An ugly key such as `usr_id` stays if something outside this process stores it. Overlay `never_rename` entries are extra names on top of that list, not a replacement. Historical identifiers the overlay says to leave are treated the same way.
- **Comments narrate nothing.** Delete a comment that restates the code. Keep a comment that says why this and not the obvious alternative, or a fact the code cannot show.
- **Assertion values stay.** Tests change only in names and comments. Expected values and control flow stay exactly as they are.
- **No behaviour change, no push, no pull request.** One new local branch, unpushed, one commit per round.

## Checklist

Copy this into the report and tick it as you go:

- [ ] Overlay loaded with `scripts/load_overlay.py`, or the report says no overlay was found
- [ ] Baseline checks and tests passed before any edit
- [ ] Vocabulary table written: one term per concept, glossary terms used as the names
- [ ] External contracts listed and left unchanged
- [ ] Narrative comments deleted, why comments kept
- [ ] Glossary updated in the same round as the rename, or the project has none
- [ ] Checks and tests still pass, and assertion values are unchanged

## Overlay

Run the loader from this skill's `scripts/load_overlay.py` (the same file as `scripts/load_overlay.py` in the plugin):

```bash
python scripts/load_overlay.py --root <project>
```

Use `resolved.commands` for checks and tests. Use `resolved.glossary` as the dictionary path. After a rename that matches a `rename_follow_ups` entry, run its `do` command and include the output in the same commit. When `comments.rewritten_prefix` is set, every comment you rewrite or add starts with that prefix. When `comments.after_delete` is set, run it after the comments round. Full key list: [docs/overlay.md](../../docs/overlay.md).

## Goal

You are done when all four hold:

1. Every name in scope has been reviewed, and renamed when it falls short of the naming standard.
2. One concept has one term, and one term means one concept.
3. Every comment left in scope meets the comment standard.
4. The project glossary uses the final terms. A project with no glossary stays that way; do not create one unless the user asked.

## Rules

A round that breaks one is undone.

1. **Semantics stay the same.** Same answers, errors, writes, and calls, in the same order. Change only names, comments, and the glossary.
2. **Checks and tests pass** before you start, using the overlay commands. If they fail, stop and report that. Do not "fix" the failure as part of a rename.
3. **Tests change only in names and comments.**
4. **External contracts keep their names.** Report a bad name of this kind and leave it.
5. **Every reference moves with its name.** Use the language server's rename where there is one, then search strings, reflection, templates, docs, and CI config.
6. **Stay in scope.** A rename may spread outside the scope only when the code would otherwise break, and the report lists it.

## Naming standard

A name is good when it states meaning rather than type or mechanics (`unpaid_invoices`, not `data` or `tmp`), uses the domain's words and Python's casing, spells out abbreviations that are not universal (`id`, `url`, and `i` in a short loop are fine), carries a unit when it matters (`timeout_seconds`), and is true of all of what the code does today. A function is a verb phrase for an action and a noun or question for a query. Length tracks how far the name travels. Drop words the context already gives. `data`, `info`, `manager`, `helper`, `util`, `temp`, and a trailing `2` go, unless the word is the meaning.

A name that already meets the standard stays. Rename for meaning, not for taste.

## Comment standard

Keep a comment only for a decision, a trade-off, a workaround and its cause, an ordering constraint, or a link to the issue behind it. Delete narration, section labels, and dead code. If a comment says something the code does not, move that into a name or keep only that part. Linter directives, licence headers, and docstrings that generate published documentation stay.

## Dictionaries

Search before the vocabulary step. The overlay glossary is the dictionary. Also update a spell-check word list when the project has one. The dictionary's term is the default for its concept: change the entry in the same round as the rename, and add an entry for each domain concept the dictionary should have but lacks. ADRs and changelogs keep the words of their time.

## Method

1. **Baseline.** On a new branch, run checks and tests. Stop if they fail.
2. **Vocabulary.** Write a table: each concept, the names it has today, the one term it will use. A glossary term wins.
3. **Rename in rounds.** One concept or one module per round, outermost names first, with its glossary entries. Run the checks, then commit. If a check goes red, undo the round.
4. **Comments.** Apply the comment standard in a round of its own, after the names are done.
5. **Sweep.** Open every file in scope. No old term from the table remains in the code or the glossary.

## When a name reveals a problem

A name that cannot be made honest means the code does two things or is wrong. Leave the behaviour, give the most accurate name you can, and report it. Do not fix the bug in this skill.

## Report

- The vocabulary table, names reviewed and renamed, comments deleted, rewritten, and kept.
- Glossary entries changed, added, and removed, or that the project has no glossary.
- Check results before and after.
- Renames that left the scope.
- External names left alone, with where they are defined.
- Code the naming exposed as misleading or buggy.
