"""Every test_*.yml beside this file is a playbook with its own asserts; pytest runs each of them."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent


@pytest.mark.parametrize("playbook", sorted(HERE.glob("test_*.yml")), ids=lambda path: path.stem)
def test_playbook(playbook):
    run = subprocess.run(
        ["ansible-playbook", "-c", "local", "-i", "localhost,", str(playbook)],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "ANSIBLE_ROLES_PATH": str(HERE.parents[1] / "roles")},
    )
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-2000:]
