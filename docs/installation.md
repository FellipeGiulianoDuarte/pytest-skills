# Installation

[← README](../README.md)

Every agent reads the same `skills/<skill>/SKILL.md`. Install once per agent. Installing a skill twice makes it show up twice.

Replace `<skill>` with `refactor-tests`, `self-documented-code`, `dont-repeat-yourself`, `mutation-test`, or `make-code-readable-again`.

## Claude Code

All five skills, as a plugin that updates itself:

```bash
claude plugin marketplace add FellipeGiulianoDuarte/pytest-skills
claude plugin install pytest-skills@fellipe-duarte --scope user      # every project
claude plugin install pytest-skills@fellipe-duarte --scope project   # this repo
```

Inside a session: `/plugin marketplace add FellipeGiulianoDuarte/pytest-skills`, then `/plugin install pytest-skills@fellipe-duarte`.

Plugin skills are prefixed, so the full name is `/pytest-skills:refactor-tests`. Typing `/refactor-tests` still finds it.

One skill at a time, as files you can edit:

```bash
npx skills add FellipeGiulianoDuarte/pytest-skills --skill <skill> -a claude-code
npx skills add FellipeGiulianoDuarte/pytest-skills --skill <skill> -a claude-code -g
```

## Codex

```bash
npx skills add FellipeGiulianoDuarte/pytest-skills --skill <skill> -a codex
npx skills add FellipeGiulianoDuarte/pytest-skills --skill <skill> -a codex -g
```

Restart Codex. Run a skill with `$refactor-tests`, or pick it from `/skills`. Each skill's `agents/openai.yaml` sets `allow_implicit_invocation: false`, so Codex runs a skill only when you ask.

The same marketplace can be added with `codex plugin marketplace add FellipeGiulianoDuarte/pytest-skills` and `codex plugin add pytest-skills@fellipe-duarte`. That Codex plugin path is untested here; the `skills` CLI path above is the one these files are written for.

## Cursor and any other agent that reads SKILL.md

```bash
npx skills add FellipeGiulianoDuarte/pytest-skills --skill <skill> -a cursor
```

Leave out `-a` to choose the agent interactively. Update a copied skill later with `npx skills update`. A plugin updates itself.

## After install

Add an overlay so the skills use your commands. Ten lines is enough. See [overlay.md](overlay.md) and [examples/overlay.minimal.yaml](../examples/overlay.minimal.yaml). Then:

```text
/refactor-tests tests/test_pricing.py
```

## Layout

```text
.claude-plugin/
  plugin.json         plugin manifest (lists the skills)
  marketplace.json    one-plugin marketplace named fellipe-duarte
skills/
  <skill>/SKILL.md
  <skill>/scripts/    helpers (overlay loader, speed table, mutmut runner)
  <skill>/reference/  read when the skill points at it
  <skill>/agents/openai.yaml
docs/
schemas/overlay.schema.json
examples/overlay.minimal.yaml
```

To check the manifest without the Claude CLI:

```bash
python scripts/validate_plugin.py
```
