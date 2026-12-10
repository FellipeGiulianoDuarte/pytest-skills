#!/usr/bin/env python3
"""Validate the Claude/Codex plugin manifest and each skill's frontmatter.

``claude plugin validate`` is the upstream check. This script covers the same
surface when that CLI is not installed: manifest shape, skill paths, required
frontmatter, the Codex invocation policy, and the one-level reference rule.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
RESERVED_NAME_WORDS = ("anthropic", "claude")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


def _load_json(path: Path, errors: list[str]) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{path}: {exc}")
        return None


def _frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("missing YAML frontmatter")
    raw, body = match.group(1), match.group(2)
    data: dict[str, str] = {}
    for line in raw.splitlines():
        if not line.strip():
            continue
        if ":" not in line:
            raise ValueError(f"frontmatter line is not 'key: value': {line}")
        key, _, value = line.partition(":")
        data[key.strip()] = value.strip().strip("'\"")
    return data, body


def _local_markdown_links(text: str) -> list[str]:
    links = []
    for target in LINK_RE.findall(text):
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        links.append(target.split("#", 1)[0])
    return links


def validate(root: Path) -> list[str]:
    """Return a list of problems. An empty list means the plugin is valid."""
    errors: list[str] = []
    plugin_path = root / ".claude-plugin" / "plugin.json"
    market_path = root / ".claude-plugin" / "marketplace.json"
    plugin = _load_json(plugin_path, errors)
    market = _load_json(market_path, errors)
    if plugin is None or market is None:
        return errors

    for key in ("name", "version", "description", "skills", "license"):
        if key not in plugin:
            errors.append(f"plugin.json missing {key}")
    name = str(plugin.get("name", ""))
    if not NAME_RE.match(name):
        errors.append(f"plugin.json name {name!r} must be lowercase letters, numbers, and hyphens")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(plugin.get("version", ""))):
        errors.append("plugin.json version must be MAJOR.MINOR.PATCH")
    if plugin.get("license") != "MIT":
        errors.append("plugin.json license must be MIT")

    skills = plugin.get("skills")
    if not isinstance(skills, list) or not skills:
        errors.append("plugin.json skills must be a non-empty list")
        skills = []

    market_name = market.get("name")
    if not isinstance(market_name, str) or not market_name:
        errors.append("marketplace.json missing name")
    plugins = market.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append("marketplace.json plugins must be a non-empty list")
    else:
        names = {item.get("name") for item in plugins if isinstance(item, dict)}
        if name and name not in names:
            errors.append(f"marketplace.json does not list plugin {name!r}")

    for entry in skills:
        if not isinstance(entry, str):
            errors.append(f"skill entry is not a string: {entry!r}")
            continue
        skill_dir = (root / entry).resolve()
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            errors.append(f"{entry}: SKILL.md not found")
            continue
        try:
            front, body = _frontmatter(skill_md)
        except (OSError, ValueError) as exc:
            errors.append(f"{skill_md}: {exc}")
            continue
        skill_name = front.get("name", "")
        if skill_name != skill_dir.name:
            errors.append(f"{skill_md}: name {skill_name!r} does not match directory {skill_dir.name!r}")
        if not NAME_RE.match(skill_name):
            errors.append(f"{skill_md}: name {skill_name!r} is not a valid skill name")
        if any(word in skill_name for word in RESERVED_NAME_WORDS):
            errors.append(f"{skill_md}: name contains a reserved word")
        description = front.get("description", "")
        if not description:
            errors.append(f"{skill_md}: description is empty")
        if len(description) > 1024:
            errors.append(f"{skill_md}: description is longer than 1024 characters")
        if "<" in description or ">" in description:
            errors.append(f"{skill_md}: description contains an XML tag")
        lowered = description.lower()
        if lowered.startswith("i ") or lowered.startswith("you ") or " you can " in lowered:
            errors.append(f"{skill_md}: description must stay in the third person")
        if front.get("disable-model-invocation") not in ("true", "True"):
            errors.append(f"{skill_md}: disable-model-invocation must be true")
        if len(body.splitlines()) > 500:
            errors.append(f"{skill_md}: body is longer than 500 lines")
        for line in body.splitlines():
            if "\\" in line and not line.rstrip().endswith("\\"):
                errors.append(f"{skill_md}: body contains a backslash path: {line.strip()}")
                break

        openai = skill_dir / "agents" / "openai.yaml"
        if not openai.is_file():
            errors.append(f"{skill_dir}: missing agents/openai.yaml")
        else:
            policy = openai.read_text(encoding="utf-8")
            if "allow_implicit_invocation: false" not in policy:
                errors.append(f"{openai}: allow_implicit_invocation must be false")

        linked: list[Path] = []
        for target in _local_markdown_links(body):
            path = (skill_dir / target).resolve()
            if not path.is_file():
                errors.append(f"{skill_md}: missing linked file {target}")
                continue
            if path.suffix == ".md":
                linked.append(path)
        linked_set = set(linked)
        for path in linked:
            try:
                nested_text = path.read_text(encoding="utf-8")
            except OSError as exc:
                errors.append(f"{path}: {exc}")
                continue
            for target in _local_markdown_links(nested_text):
                nested = (path.parent / target).resolve()
                if not nested.is_relative_to(skill_dir):
                    continue
                if nested.suffix == ".md" and nested.is_file() and nested not in linked_set and nested != skill_md:
                    errors.append(
                        f"{path.name} links to {target}, which is a second-level reference. "
                        "Link it from SKILL.md instead."
                    )
    return errors


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    errors = validate(root)
    if errors:
        print("\n".join(errors))
        return 1
    print("plugin manifest and skill frontmatter ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
