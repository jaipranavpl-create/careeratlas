"""pytest entry point: runs each standalone suite in its own process (see run_tests.py)."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import run_tests  # noqa: E402


@pytest.mark.parametrize("name,marker", run_tests.SUITES, ids=[s[0] for s in run_tests.SUITES])
def test_suite(name, marker):
    env = run_tests.base_env()
    if os.getenv("TEST_DATABASE_URL"):
        env["TEST_DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
    ok, _, out = run_tests.run_suite(name, marker, env)
    assert ok, out[-4000:]
