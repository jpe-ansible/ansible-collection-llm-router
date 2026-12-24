"""A key on llm_router_local_only_key_aliases reaches local models only; other keys stay as declared."""
import json
import subprocess
from pathlib import Path

import yaml

DEFAULTS = Path(__file__).resolve().parents[2] / "roles" / "llm_router" / "defaults" / "main"
RUNGS = {"local": ["local-model"], "sub": [], "paid-zdr": ["hosted-model"], "free": [], "retains": []}


def key(alias):
    return {"alias": alias, "models": ["local-model", "hosted-model"], "models_authoritative": True,
            "allowed_classes": ["local", "paid-zdr"], "zdr_only": True}


INPUTS = {
    "llm_router_local_only_key_aliases": ["listed"],
    "_llm_router_declared_virtual_keys": [key("listed"), key("other")],
    "llm_router_priority_effective_key_tiers": {"listed": 0, "other": 0},
    "llm_router_priority_policy_by_tier": {"0": {"tags": [], "router_settings": {"enable_tag_filtering": True}}},
    "_llm_router_m_d1_rungs_by_class": RUNGS,
    "llm_router_d1_zdr_rungs_by_class": RUNGS,
    "llm_router_d1_group_class_by_name": {"local-model": "local", "hosted-model": "paid-zdr"},
    "_llm_router_private_zdr_model_scope": ["local-model", "hosted-model"],
    "llm_router_pip_packages": ["litellm[proxy]==1.0.0"],
    "llm_router_small_capability_name": "small",
    "llm_router_studio_small_fallback_route": "",
    "llm_router_trace_environment": "test",
    **dict.fromkeys(["llm_router_model_group_aliases", "_llm_router_trust_scoped_key_caller_ids",
                     "llm_router_mcp_default_object_permission"], {}),
    **dict.fromkeys(["llm_router_registry_enabled", "llm_router_role_deployments",
                     "llm_router_zdr_unasserted_terminal_rungs", "llm_router_zdr_false_group_names",
                     "llm_router_benchmark_only_model_names", "llm_router_sandbox_only_model_ids",
                     "llm_router_rendered_capability_names", "_llm_router_model_id_key_exceptions",
                     "_llm_router_agent_excluded_groups", "llm_router_benchmark_trace_fields"], []),
}


def test_listed_key_reaches_local_models_only(tmp_path):
    template = yaml.safe_load((DEFAULTS / "60-virtual-keys.yml").read_text())["_llm_router_virtual_keys_source"]
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps({**INPUTS, "result": template}))
    run = subprocess.run(
        ["ansible", "localhost", "-i", "localhost,", "-c", "local", "-m", "ansible.builtin.debug",
         "-a", "var=result", "-e", f"@{variables}"],
        capture_output=True, text=True, check=False, timeout=60,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    keys = {item["alias"]: item for item in json.loads(run.stdout.split("=>", 1)[1])["result"]}
    assert keys["listed"]["models"] == ["local-model"]
    assert keys["listed"]["allowed_classes"] == ["local"]
    assert "&local" in keys["listed"]["tags"]
    assert keys["other"]["models"] == ["local-model", "hosted-model"]
    assert "&local" not in keys["other"]["tags"]
