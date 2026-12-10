"""Pytest plugin that records per-test milliseconds for speed_table.py.

Pytest captures plugin prints, so the log is written to the file named by
``PYTEST_SKILLS_SPEED_LOG`` when that variable is set, and also to the real
stdout. Each call becomes one line::

    test_ms <milliseconds> <file> > <test name>

Setup time for a file is the sum of its setup reports::

    file_ms <milliseconds> <file>

Run it from the project root::

    PYTEST_SKILLS_SPEED_LOG=/tmp/pass.log pytest -p durations_plugin

``-p`` loads a module, so the script directory has to be on ``PYTHONPATH``.
"""

from __future__ import annotations

import os
import sys

setup_ms_by_file: dict[str, float] = {}
_log_handle = None


def _emit(line: str) -> None:
    global _log_handle
    path = os.environ.get("PYTEST_SKILLS_SPEED_LOG")
    if path:
        if _log_handle is None:
            _log_handle = open(path, "a", encoding="utf-8")
        _log_handle.write(line + "\n")
        _log_handle.flush()
    sys.__stdout__.write(line + "\n")
    sys.__stdout__.flush()


def pytest_runtest_logreport(report) -> None:
    file_name = report.nodeid.split("::", 1)[0]
    milliseconds = float(report.duration) * 1000
    if report.when == "setup":
        setup_ms_by_file[file_name] = setup_ms_by_file.get(file_name, 0.0) + milliseconds
    elif report.when == "call":
        name = report.nodeid.split("::", 1)[1].replace("::", " > ")
        _emit(f"test_ms {milliseconds:.3f} {file_name} > {name}")


def pytest_sessionfinish(session, exitstatus) -> None:
    for file_name, milliseconds in setup_ms_by_file.items():
        _emit(f"file_ms {milliseconds:.3f} {file_name}")
    global _log_handle
    if _log_handle is not None:
        _log_handle.close()
        _log_handle = None
