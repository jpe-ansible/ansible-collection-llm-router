"""Run the router-settings probe against a local psql stand-in."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
PROBE_TASK = REPO_ROOT / "roles/llm_router/tasks/probe-router-settings.yml"
DATABASE_DEFAULTS = REPO_ROOT / "roles/llm_router/defaults/main/45-database.yml"
DB_PASSWORD = "fixture-db-password-must-not-be-logged"


@pytest.mark.parametrize(
    ("probe_case", "expected_failure", "expected_full_payload"),
    [
        ("row-present", False, False),
        ("no-row", False, True),
        ("no-table", False, True),
        ("connection-refused", True, False),
        ("wrong-password", True, False),
    ],
)
def test_router_settings_probe_only_seeds_when_absent(
    tmp_path, probe_case, expected_failure, expected_full_payload
):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    psql = bin_dir / "psql"
    psql.write_text(
        f"""#!/usr/bin/env python3
import sys

case = {probe_case!r}

if case == "connection-refused":
    print("could not connect to server: Connection refused", file=sys.stderr)
    raise SystemExit(2)
if case == "wrong-password":
    print("FATAL: password authentication failed for user fixture_user", file=sys.stderr)
    raise SystemExit(2)
if case == "row-present":
    print("1")
elif case == "no-table":
    print('ERROR: relation "LiteLLM_Config" does not exist', file=sys.stderr)
    raise SystemExit(1)
""",
        encoding="utf-8",
    )
    psql.chmod(0o700)

    full_payload_marker = tmp_path / "full-settings-sent"
    playbook = tmp_path / "probe.yml"
    ansible_temp = tmp_path / "ansible-tmp"
    ansible_temp.mkdir()
    playbook.write_text(
        yaml.safe_dump(
            [
                {
                    "name": "Run the router settings probe",
                    "hosts": "localhost",
                    "gather_facts": False,
                    "tasks": [
                        {
                            "name": "Load the role database defaults",
                            "ansible.builtin.include_vars": {
                                "file": str(DATABASE_DEFAULTS)
                            },
                        },
                        {
                            "name": "Set fixture database connection values",
                            "ansible.builtin.set_fact": {
                                "llm_router_db_user": "fixture_user",
                                "llm_router_db_host": "127.0.0.1",
                                "llm_router_db_port": 5432,
                                "llm_router_db_name": "fixture_db",
                                "llm_router_db_password": DB_PASSWORD,
                            },
                        },
                        {"ansible.builtin.include_tasks": str(PROBE_TASK)},
                        {
                            "name": "Record whether the full settings payload would be sent",
                            "ansible.builtin.copy": {
                                "content": "full settings payload\n",
                                "dest": str(full_payload_marker),
                            },
                            "when": "_llm_router_router_settings_may_seed | bool",
                        },
                    ],
                }
            ],
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    result = subprocess.run(
        ["ansible-playbook", str(playbook), "-i", "localhost,", "-c", "local"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        env={
            **os.environ,
            "ANSIBLE_LOCAL_TEMP": str(ansible_temp),
            "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}",
        },
    )
    output = result.stdout + result.stderr

    assert (result.returncode != 0) is expected_failure, output
    assert full_payload_marker.is_file() is expected_full_payload, output
    assert DB_PASSWORD not in output
