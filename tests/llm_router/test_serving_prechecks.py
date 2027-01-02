"""Local admission sends a bounded completion to the listed model's lane."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
PLAYBOOK = Path(__file__).with_name("seed_probe_gate.yml")


@pytest.mark.parametrize("probe_case", ["rolling", "stale", "missing"])
def test_consumer_play_requires_a_current_rolling_probe(tmp_path, probe_case):
    seed_tasks = yaml.safe_load(
        (ROOT / "roles/llm_router/tasks/seed-consumers.yml").read_text()
    )
    assert seed_tasks[0]["name"] == "Require this run's rolling probe before seeding live keys"

    run = subprocess.run(
        [
            "ansible-playbook", "-c", "local", "-i", "localhost,",
            "--tags", "llm_router_seed_probe_gate", "-e", f"probe_case={probe_case}",
            str(PLAYBOOK),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
        env={
            **os.environ,
            "ANSIBLE_LOCAL_TEMP": str(tmp_path / "ansible-tmp"),
        },
    )
    output = run.stdout + run.stderr
    if probe_case == "rolling":
        assert run.returncode == 0, output
    else:
        assert run.returncode != 0, output
        assert "Cannot seed live keys without this run's completed serving probe." in output


def test_keys_and_roles_can_each_be_skipped():
    tasks = yaml.safe_load(
        (ROOT / "roles/llm_router/tasks/seed-consumers.yml").read_text()
    )
    parts = {}
    for task in tasks:
        for tag in {"llm_router_keys", "llm_router_roles"} & set(task.get("tags", [])):
            parts.setdefault(tag, []).append(task["ansible.builtin.import_tasks"])

    assert parts == {
        "llm_router_keys": [
            "seed-keys.yml", "verify-app-agent-probe.yml",
            "verify-tracker-agent-callers.yml", "reconcile-key-budgets.yml",
        ],
        "llm_router_roles": ["seed-roles.yml", "retire-role-deployments.yml", "price-map-reload.yml"],
    }


def test_load_and_serve_request_is_bounded_and_uses_the_listing_target():
    tasks = yaml.safe_load(
        (ROOT / "roles/llm_router/tasks/verify-servable.yml").read_text()
    )
    defaults = yaml.safe_load(
        (ROOT / "roles/llm_router/defaults/main/52-probe.yml").read_text()
    )
    completion = next(
        task for task in tasks
        if task.get("register") == "_llm_router_completion_precheck_responses"
    )
    request = completion["ansible.builtin.uri"]
    assert request["method"] == "POST"
    assert request["url"] == "{{ item.endpoint | regex_replace('/models$', '/chat/completions') }}"
    assert request["body"]["model"] == "{{ item.model }}"
    assert request["body"]["stream"] is False
    assert request["body"]["max_tokens"] == "{{ llm_router_probe_completion_tokens }}"
    assert defaults["llm_router_probe_completion_tokens"] == 1
    assert "Authorization" in request["headers"]
    assert "llm_router_llm_large_bearer" in request["headers"]
    assert completion["when"] == "item.model in _llm_router_precheck_listed_models"
    assert completion["no_log"] is True
    assert completion["check_mode"] is False
