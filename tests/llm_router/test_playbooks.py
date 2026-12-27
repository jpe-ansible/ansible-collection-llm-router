"""Run the role test plays locally."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent

# The settings checks share two proxy renders in a single play.
SETTINGS = yaml.safe_load((HERE / "test_redis_coordination.yml").read_text())[0]
INCLUDED = {HERE / task["ansible.builtin.import_tasks"] for task in SETTINGS["tasks"] if "ansible.builtin.import_tasks" in task}
PLAYBOOKS = sorted(set(HERE.parent.glob("*/test_*.yml")) - INCLUDED)


@pytest.mark.parametrize("playbook", PLAYBOOKS, ids=lambda path: path.stem)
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
