"""Pytest entry point for the DataTagger suites.

The suites are standalone scripts (PASS/FAIL lines + exit code). This module runs
them as subprocesses so ``pytest`` is the single command. ``test_live_api.py``
needs a real DataTagger token and is not part of the offline run.

    pytest tests/test_suites.py -q
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
OFFLINE_SUITES = ["test_api_contract.py", "test_e2e_stdio.py", "test_e2e_http.py"]


@pytest.mark.parametrize("script", OFFLINE_SUITES, ids=lambda s: s.removesuffix(".py"))
def test_offline_suite(script: str) -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONUNBUFFERED": "1"}
    result = subprocess.run(
        [sys.executable, str(ROOT / "tests" / script)],
        cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=600,
    )
    if result.returncode != 0:
        pytest.fail(
            f"{script} exited with {result.returncode}\n"
            f"--- stdout ---\n{result.stdout[-4000:]}\n"
            f"--- stderr ---\n{result.stderr[-2000:]}"
        )
