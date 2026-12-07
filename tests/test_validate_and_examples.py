import subprocess
import sys
from pathlib import Path

import validate_plugin

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_validates():
    assert validate_plugin.validate(ROOT) == []


def test_loader_copies_match():
    canon = (ROOT / "scripts" / "load_overlay.py").read_bytes()
    copies = list(ROOT.glob("skills/*/scripts/load_overlay.py"))
    assert len(copies) == 5
    assert all(path.read_bytes() == canon for path in copies)


def test_no_private_product_names():
    banned = ("glasslake", "luzid")
    offenders = []
    roots = [ROOT / "skills", ROOT / "docs", ROOT / "examples", ROOT / "schemas", ROOT / ".claude-plugin"]
    roots.extend(ROOT.glob("*.md"))
    for path in roots:
        candidates = [path] if path.is_file() else path.rglob("*")
        for candidate in candidates:
            if not candidate.is_file() or candidate.suffix not in {".py", ".md", ".yml", ".yaml", ".json", ".toml"}:
                continue
            text = candidate.read_text(encoding="utf-8", errors="replace").lower()
            for word in banned:
                if word in text:
                    offenders.append(f"{candidate}:{word}")
    assert offenders == []


def test_sample_orders_passes():
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT / "examples" / "sample-orders",
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_durations_plugin_writes_the_log(tmp_path):
    (tmp_path / "test_sample.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    log = tmp_path / "speed.log"
    env = dict(**__import__("os").environ)
    env["PYTHONPATH"] = str(ROOT / "skills" / "refactor-tests" / "scripts")
    env["PYTEST_SKILLS_SPEED_LOG"] = str(log)
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "durations_plugin", "-q", "test_sample.py"],
        cwd=tmp_path,
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    text = log.read_text(encoding="utf-8")
    assert "test_ms" in text
    assert "test_sample.py > test_ok" in text
