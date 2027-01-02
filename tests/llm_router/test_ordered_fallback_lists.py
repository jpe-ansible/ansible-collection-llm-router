"""Router lists keep their expected order under every hash seed."""
import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

DEFAULTS = Path(__file__).resolve().parents[2] / "roles" / "llm_router" / "defaults" / "main"
GROUPS = [f"group-{number}" for number in range(12)]
LADDER = {
    "llm_router_d1_zdr_ladder_groups": GROUPS,
    "llm_router_d1_class_order": ["sub"],
    "_llm_router_m_d1_rungs_by_class": {"sub": GROUPS},
    "llm_router_sandbox_only_model_ids": ["sandbox"],
}
ESCAPE = {
    "llm_router_entry_point_fallback_overrides": {"long": GROUPS + GROUPS[:1], "small": GROUPS + GROUPS[:1]},
    "llm_router_context_window_override_wider_groups": GROUPS[::-1],
    "llm_router_context_window_wider_groups": GROUPS,
    "llm_router_context_window_escape_groups": ["long"],
    "llm_router_hermes_own_fallback_by_group": {},
    "llm_router_local_only_fail_fast_names": [],
    "llm_router_small_capability_name": "small",
    "llm_router_small_alias_local_zdr_entrypoint": False,
    "llm_router_zdr_unasserted_terminal_rungs": [],
    "llm_router_light_lane_local_only_names": [],
    "llm_router_primary_model": "primary",
    "llm_router_all_servable_models": [],
    "_llm_router_m_local_fallback_groups": [],
    "llm_router_role_deployments": [],
}
CASES = [
    ("57-ladder.yml", "llm_router_d1_standard_key_groups", LADDER, GROUPS),
    ("57-ladder.yml", "llm_router_d1_public_key_groups", LADDER, GROUPS),
    ("57-ladder.yml", "llm_router_d1_zdr_key_groups", LADDER, GROUPS),
    ("57-ladder.yml", "llm_router_d1_zdr_ladder_groups",
     {"llm_router_d1_zdr_rungs_by_class": {"local": ["local"], "sub": ["subscription"], "paid-zdr": ["paid"]}},
     ["local", "subscription"]),
    ("58-review-key-fallbacks.yml", "llm_router_critical_fallback_chain",
     {"llm_router_hermes_cloud_subscription_groups": ["subscription"],
      "llm_router_opencode_zdr_fallback_groups": GROUPS}, ["subscription", *GROUPS[:1]]),
    ("37-context-window-escape.yml", "llm_router_small_alias_zdr_context_window_targets", ESCAPE, GROUPS),
    ("37-context-window-escape.yml", "llm_router_context_window_fallbacks", ESCAPE, {"long": GROUPS}),
    ("81-app-agents.yml", "llm_router_vikunja_clerk_bot_roles",
     {"agent_callers_app_logins": [{"app": "vikunja", "consumer_class": "hermes", "agent": name}
                                   for name in ("triage", "fixture")]},
     ["acceptance", "fixture", "hermes", "inbox", "jobs", "nightly", "openhands", "pepper", "triage",
      "untrusted", "windows", "workstation"]),
]


@pytest.mark.parametrize(("file", "name", "inputs", "expected"), CASES, ids=[case[1] for case in CASES])
def test_declared_order_is_kept(tmp_path, file, name, inputs, expected):
    template = yaml.safe_load((DEFAULTS / file).read_text())[name]
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps({**inputs, "result": template}))
    for seed in ("1", "2"):
        run = subprocess.run(
            ["ansible", "localhost", "-i", "localhost,", "-c", "local", "-m", "ansible.builtin.debug",
             "-a", "var=result", "-e", f"@{variables}"],
            capture_output=True, text=True, check=False, timeout=60,
            env={**os.environ, "PYTHONHASHSEED": seed, "ANSIBLE_NOCOLOR": "1"},
        )
        assert run.returncode == 0, run.stdout + run.stderr
        result = json.loads(run.stdout.split("=>", 1)[1])["result"]
        if isinstance(expected, dict):
            assert expected in result
        else:
            assert result == expected
