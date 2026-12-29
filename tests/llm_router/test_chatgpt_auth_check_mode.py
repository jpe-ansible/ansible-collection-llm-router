"""Run ChatGPT auth probes in check mode against a local token-file stand-in."""

import grp
import os
import pwd
from pathlib import Path
import subprocess

import pytest
import yaml

from test_price_map_reload import ROLE_ROOT


@pytest.mark.parametrize("signed_in", [True, False])
def test_holder_and_relay_probes_run_in_check_mode(tmp_path, signed_in):
    token_dir = tmp_path / "chatgpt"
    token_dir.mkdir()
    if signed_in:
        (token_dir / "auth.json").write_text('{"access_token":"fixture"}', encoding="utf-8")
    inventory = tmp_path / "inventory.ini"
    inventory.write_text(
        "holder ansible_connection=local\nreplica ansible_connection=local\n",
        encoding="utf-8",
    )
    playbook = tmp_path / "chatgpt-auth.yml"
    playbook.write_text(yaml.safe_dump([{
        "hosts": "all",
        "gather_facts": False,
        "vars": {
            "llm_router_chatgpt_holder": "holder",
            "llm_router_chatgpt_token_dir": str(token_dir),
            "llm_router_user": pwd.getpwuid(os.getuid()).pw_name,
            "llm_router_group": grp.getgrgid(os.getgid()).gr_name,
            "llm_router_chatgpt_relay_key": "fixture-relay-key",
        },
        "tasks": [
            {"ansible.builtin.include_tasks": str(ROLE_ROOT / "tasks/chatgpt-auth.yml")},
            {
                "ansible.builtin.assert": {"that": f"llm_router_chatgpt_auth_file_present == {signed_in}"},
                "when": "inventory_hostname == llm_router_chatgpt_holder",
            },
            {
                "ansible.builtin.assert": {"that": f"llm_router_chatgpt_relay_ready == {signed_in}"},
                "when": "inventory_hostname != llm_router_chatgpt_holder",
            },
        ],
    }], sort_keys=False), encoding="utf-8")
    result = subprocess.run(
        ["ansible-playbook", "--check", str(playbook), "-i", str(inventory)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
        env={**os.environ, "ANSIBLE_LOCAL_TEMP": str(tmp_path / "ansible-local"),
             "ANSIBLE_HOME": str(tmp_path / "ansible-home")},
    )

    assert result.returncode == 0, result.stdout + result.stderr
