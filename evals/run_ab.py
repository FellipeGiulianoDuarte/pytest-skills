#!/usr/bin/env python3
"""A/B harness for pytest-skills.

The harness prepares a fresh fixture and a prompt. It does not invent an agent
answer. Point ``--agent-cmd`` at a headless agent, or grade workspaces that an
external agent already edited.

    python evals/run_ab.py --smoke
    python evals/run_ab.py --list
    python evals/run_ab.py --prepare-all --runs 2 --out /tmp/ab
    python evals/run_ab.py --grade-dir /tmp/ab
    python evals/run_ab.py --aggregate evals/results/raw --out evals/results
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evals"))

from graders import grade  # noqa: E402

CASES_DIR = ROOT / "evals" / "cases"
RESULTS_DIR = ROOT / "evals" / "results"

OPERATIONAL = """You are a coding agent. Edit files only inside this workspace:
{workspace}

Do not modify any other directory. Do not git push. Do not open a pull request.
You may git init inside the workspace if you want a local branch. The files you
leave behind are what will be graded.

Use `python -m pytest` to run tests. `~/.local/bin` is on PATH when a tool such
as mutmut was installed for the user.

User request:
{query}

When you are finished, write a short markdown report to {workspace}/SKILL_REPORT.md
and stop. Do the work in the files. A report that only describes edits does not count.
"""


def load_cases() -> list[dict]:
    cases = []
    for path in sorted(CASES_DIR.glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        case["_path"] = str(path)
        cases.append(case)
    return cases


def fixture_dir(case: dict) -> Path:
    return ROOT / case["files"][0]


def copy_fixture(case: dict, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(
        fixture_dir(case),
        dest,
        ignore=shutil.ignore_patterns("heldout", "__pycache__", ".pytest_cache", "mutants"),
    )


def skill_bundle(names: list[str]) -> str:
    parts = []
    seen: set[Path] = set()
    for name in names:
        skill_root = ROOT / "skills" / name
        files = sorted(skill_root.glob("*.md"))
        reference = skill_root / "reference"
        if reference.is_dir():
            files.extend(sorted(reference.glob("*.md")))
        for path in files:
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            relative = path.relative_to(ROOT)
            parts.append(f"<!-- {relative} -->\n\n" + path.read_text(encoding="utf-8"))
    return "\n\n".join(parts)


def prompt_for(case: dict, arm: str, workspace: Path) -> str:
    operational = OPERATIONAL.format(workspace=workspace, query=case["query"])
    if arm == "without_skill":
        return operational
    if arm != "with_skill":
        raise SystemExit(f"unknown arm {arm}")
    names = case.get("bundle") or case["skills"]
    bundle = skill_bundle(names)
    return (
        "Follow the skill below exactly. It is the definition of the user request. "
        "Its rules override a generic refactor.\n\n"
        + bundle
        + "\n\n---\n\n"
        + operational
    )


def prepare_case(case: dict, arm: str, run: int, out: Path) -> Path:
    # Neutral directory names so an agent that lists its parent cannot see which arm it is.
    label = {"with_skill": "arm-a", "without_skill": "arm-b"}[arm]
    slot = out / case["id"] / label / f"run-{run}"
    workspace = slot / "workspace"
    copy_fixture(case, workspace)
    prompt = prompt_for(case, arm, workspace)
    (slot / "PROMPT.txt").write_text(prompt, encoding="utf-8")
    (slot / "META.json").write_text(
        json.dumps({"case_id": case["id"], "arm": arm, "run": run, "skill": case["skills"][0]}, indent=2) + "\n",
        encoding="utf-8",
    )
    return slot


def grade_workspace(case: dict, workspace: Path, arm: str, run: int, agent: str, model: str) -> dict:
    result = grade(case, workspace, fixture_dir(case))
    result.update({"arm": arm, "run": run, "agent": agent, "model": model})
    return result


def _mean_std(values: list[float]) -> tuple[float | None, float | None]:
    if not values:
        return None, None
    if len(values) == 1:
        return values[0], 0.0
    return statistics.mean(values), statistics.stdev(values)


def aggregate(raw_dir: Path, out_dir: Path) -> dict:
    rows = []
    for path in sorted(raw_dir.glob("*.json")):
        rows.append(json.loads(path.read_text(encoding="utf-8")))
    by_skill: dict[str, dict[str, list]] = {}
    for row in rows:
        by_skill.setdefault(row["skill"], {}).setdefault(row["arm"], []).append(row)

    summary = []
    for skill, arms in sorted(by_skill.items()):
        record = {"skill": skill, "arms": {}}
        for arm, items in arms.items():
            rates = [item["pass_rate"] for item in items]
            walls = [item["metrics"].get("wall_seconds") for item in items if item["metrics"].get("wall_seconds") is not None]
            kills = [item["metrics"].get("kill_rate") for item in items if item["metrics"].get("kill_rate") is not None]
            mean_rate, std_rate = _mean_std(rates)
            mean_wall, std_wall = _mean_std(walls)
            mean_kill, std_kill = _mean_std(kills)
            record["arms"][arm] = {
                "runs": len(items),
                "pass_rate_mean": mean_rate,
                "pass_rate_stddev": std_rate,
                "wall_seconds_mean": mean_wall,
                "wall_seconds_stddev": std_wall,
                "kill_rate_mean": mean_kill,
                "kill_rate_stddev": std_kill,
            }
        with_arm = record["arms"].get("with_skill", {})
        without_arm = record["arms"].get("without_skill", {})
        if with_arm.get("pass_rate_mean") is not None and without_arm.get("pass_rate_mean") is not None:
            record["pass_rate_delta"] = with_arm["pass_rate_mean"] - without_arm["pass_rate_mean"]
        else:
            record["pass_rate_delta"] = None
        summary.append(record)

    payload = {"runs": rows, "skills": summary}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "benchmark.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    (out_dir / "benchmark.md").write_text(render_markdown(payload), encoding="utf-8")
    return payload


def _fmt(value, digits=3) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f}"


def render_markdown(payload: dict) -> str:
    lines = [
        "# pytest-skills A/B benchmark",
        "",
        "Pass rate is the fraction of objective checks that passed.",
        "Delta is with_skill minus without_skill, so a positive pass-rate delta means the skill won.",
        "Wall time is the grader's pytest of the project tests, in seconds, and only cases that measure it contribute.",
        "Stddev is the sample standard deviation across runs. One run reports 0.",
        "N is the number of independent runs pooled into that mean.",
        "",
        (
            "| Skill | N with | N without | With skill | Without skill | Delta "
            "| With wall (s) | Without wall (s) | With kill rate | Without kill rate |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for skill in payload["skills"]:
        with_arm = skill["arms"].get("with_skill", {})
        without_arm = skill["arms"].get("without_skill", {})
        lines.append(
            "| {skill} | {nw} | {no} | {w} ± {ws} | {o} ± {os} | {d} | {ww} ± {wws} | {ow} ± {ows} | {wk} | {ok} |".format(
                skill=skill["skill"],
                nw=with_arm.get("runs", "—"),
                no=without_arm.get("runs", "—"),
                w=_fmt(with_arm.get("pass_rate_mean")),
                ws=_fmt(with_arm.get("pass_rate_stddev")),
                o=_fmt(without_arm.get("pass_rate_mean")),
                os=_fmt(without_arm.get("pass_rate_stddev")),
                d=_fmt(skill.get("pass_rate_delta")),
                ww=_fmt(with_arm.get("wall_seconds_mean")),
                wws=_fmt(with_arm.get("wall_seconds_stddev")),
                ow=_fmt(without_arm.get("wall_seconds_mean")),
                ows=_fmt(without_arm.get("wall_seconds_stddev")),
                wk=_fmt(with_arm.get("kill_rate_mean")),
                ok=_fmt(without_arm.get("kill_rate_mean")),
            )
        )
    lines.extend(["", "## Per run", ""])
    lines.append("| Case | Arm | Run | Pass rate | Passed | Wall (s) | Kill rate |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- |")
    for row in payload["runs"]:
        lines.append(
            f"| {row['case_id']} | {row['arm']} | {row['run']} | {_fmt(row['pass_rate'])} | "
            f"{row['passed']}/{row['total']} | {_fmt(row['metrics'].get('wall_seconds'))} | "
            f"{_fmt(row['metrics'].get('kill_rate'))} |"
        )
    notes = RESULTS_DIR / "notes.md"
    if notes.is_file():
        lines.extend(["", notes.read_text(encoding="utf-8").strip(), ""])
    else:
        lines.append("")
    return "\n".join(lines)


def smoke() -> int:
    cases = load_cases()
    if len(cases) < 15:
        print(f"expected at least 15 cases, found {len(cases)}")
        return 1
    by_skill: dict[str, int] = {}
    for case in cases:
        for key in ("id", "skills", "query", "files", "expected_behavior", "checks"):
            if key not in case:
                print(f"{case.get('id')}: missing {key}")
                return 1
        if len(case["expected_behavior"]) < 1 or len(case["checks"]) < 1:
            print(f"{case['id']}: empty expected_behavior or checks")
            return 1
        by_skill[case["skills"][0]] = by_skill.get(case["skills"][0], 0) + 1
        fixture = fixture_dir(case)
        if not fixture.is_dir():
            print(f"{case['id']}: fixture missing {fixture}")
            return 1
    for skill, count in sorted(by_skill.items()):
        if count < 3:
            print(f"{skill}: only {count} cases")
            return 1
    with tempfile_slot() as slot:
        for case in cases:
            workspace = slot / case["id"]
            copy_fixture(case, workspace)
            if (workspace / "heldout").exists():
                print(f"{case['id']}: heldout was copied into the agent workspace")
                return 1
            completed = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "tests"],
                cwd=workspace,
                check=False,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if completed.returncode != 0:
                print(f"{case['id']}: baseline tests failed")
                print(completed.stdout)
                print(completed.stderr)
                return 1
            result = grade(case, workspace, fixture_dir(case))
            if "pass_rate" not in result or not result["assertions"]:
                print(f"{case['id']}: grader returned nothing")
                return 1
        sample = cases[0]
        with_prompt = prompt_for(sample, "with_skill", slot / "ws")
        without_prompt = prompt_for(sample, "without_skill", slot / "ws")
        if "Non-negotiable" not in with_prompt or "Non-negotiable" in without_prompt:
            print("prompt arms are not separated")
            return 1
        if sample["query"] not in with_prompt or sample["query"] not in without_prompt:
            print("query missing from a prompt")
            return 1
    print(f"smoke ok: {len(cases)} cases, skills {sorted(by_skill)}")
    return 0


def tempfile_slot():
    return TempSlot()


class TempSlot:
    def __enter__(self):
        self.path = Path(__import__("tempfile").mkdtemp(prefix="pytest-skills-smoke-"))
        return self.path

    def __exit__(self, *exc):
        shutil.rmtree(self.path, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prepare, grade, and aggregate pytest-skills A/B runs.")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--prepare-all", action="store_true")
    parser.add_argument("--grade-dir", type=Path)
    parser.add_argument("--aggregate", type=Path)
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    parser.add_argument("--agent", default="external")
    parser.add_argument("--model", default="unspecified")
    args = parser.parse_args(argv)

    if args.smoke:
        return smoke()
    if args.list:
        for case in load_cases():
            print(f"{case['skills'][0]:28} {case['id']}")
        return 0
    if args.prepare_all:
        out = args.out
        for case in load_cases():
            for arm in ("with_skill", "without_skill"):
                for run in range(1, args.runs + 1):
                    slot = prepare_case(case, arm, run, out)
                    print(slot)
        return 0
    if args.grade_dir:
        raw = args.out / "raw" if args.out.name != "raw" else args.out
        if args.out == RESULTS_DIR:
            raw = RESULTS_DIR / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        for meta_path in sorted(args.grade_dir.rglob("META.json")):
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            case = next(item for item in load_cases() if item["id"] == meta["case_id"])
            workspace = meta_path.parent / "workspace"
            result = grade_workspace(case, workspace, meta["arm"], meta["run"], args.agent, args.model)
            destination = raw / f"{meta['case_id']}--{meta['arm']}--run-{meta['run']}.json"
            destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(f"{destination.name}: {result['passed']}/{result['total']}")
        return 0
    if args.aggregate:
        aggregate(args.aggregate, args.out if args.out != RESULTS_DIR else RESULTS_DIR)
        print(args.out / "benchmark.md" if args.out != RESULTS_DIR else RESULTS_DIR / "benchmark.md")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
