"""A key on llm_router_local_only_key_aliases reaches local models only; other keys stay as declared."""
import json
import subprocess
from pathlib import Path

import pytest
import yaml

ROLE = Path(__file__).resolve().parents[2] / "roles" / "llm_router"
DEFAULTS = ROLE / "defaults" / "main"
HERMES_CHECK = ROLE / "tasks" / "assert-hermes-profile-key-brain-model.yml"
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
    "llm_router_key_shared_models": [],
    "llm_router_small_capability_name": "small",
    "llm_router_studio_small_fallback_route": "",
    "llm_router_trace_environment": "test",
    "llm_router_web_search_key_aliases": [],
    "llm_router_web_search_tool_name": "search",
    **dict.fromkeys(["llm_router_model_group_aliases", "_llm_router_trust_scoped_key_caller_ids",
                     "llm_router_mcp_default_object_permission"], {}),
    **dict.fromkeys(["llm_router_registry_enabled", "llm_router_role_deployments",
                     "llm_router_zdr_unasserted_terminal_rungs", "llm_router_zdr_false_group_names",
                     "llm_router_benchmark_only_model_names", "llm_router_sandbox_only_model_ids",
                     "llm_router_rendered_capability_names", "_llm_router_model_id_key_exceptions",
                     "_llm_router_agent_excluded_groups", "llm_router_benchmark_trace_fields"], []),
}


def render(tmp_path, template, **inputs):
    """Render one template of the role with the given inputs."""
    variables = tmp_path / "vars.json"
    variables.write_text(json.dumps({**inputs, "result": template}))
    run = subprocess.run(
        ["ansible", "localhost", "-i", "localhost,", "-c", "local", "-m", "ansible.builtin.debug",
         "-a", "var=result", "-e", f"@{variables}"],
        capture_output=True, text=True, check=False, timeout=60,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    return json.loads(run.stdout.split("=>", 1)[1])["result"]


def test_only_a_listed_key_may_search(tmp_path):
    template = yaml.safe_load((DEFAULTS / "60-virtual-keys.yml").read_text())["_llm_router_virtual_keys_source"]
    keys = {item["alias"]: item for item in render(
        tmp_path, template, **{**INPUTS, "llm_router_web_search_key_aliases": ["listed"]})}
    assert keys["listed"]["object_permission"]["search_tools"] == ["search"]
    assert keys["other"]["object_permission"]["search_tools"] == []


def test_listed_key_reaches_local_models_only(tmp_path):
    template = yaml.safe_load((DEFAULTS / "60-virtual-keys.yml").read_text())["_llm_router_virtual_keys_source"]
    keys = {item["alias"]: item for item in render(tmp_path, template, **INPUTS)}
    assert keys["listed"]["models"] == ["local-model"]
    assert keys["listed"]["allowed_classes"] == ["local"]
    assert "&local" in keys["listed"]["tags"]
    assert keys["listed"]["router_settings_ref"] == "local"
    assert "router_settings_ref" not in keys["other"]
    assert keys["other"]["models"] == ["local-model", "hosted-model"]
    assert "&local" not in keys["other"]["tags"]


def test_every_local_tagged_key_gets_the_shared_models(tmp_path):
    template = yaml.safe_load((DEFAULTS / "60-virtual-keys.yml").read_text())["_llm_router_virtual_keys_source"]
    base = {**key("general"), "models": ["local-model"], "zdr_only": False, "tags": ["&local"]}
    declared = [
        base,
        {**base, "alias": "narrow", "shared_models": False},
        {**base, "alias": "untagged", "tags": []},
        {**base, "alias": "metadata", "allowed_routes": ["/health"]},
        {**base, "alias": "no-model", "models": ["no-default-models"]},
    ]
    keys = {item["alias"]: item for item in render(tmp_path, template, **{
        **INPUTS, "_llm_router_declared_virtual_keys": declared,
        "llm_router_key_shared_models": ["primary", "medium-fast"],
        "llm_router_priority_effective_key_tiers": {item["alias"]: 0 for item in declared},
    })}
    assert {alias: item["models"] for alias, item in keys.items()} == {
        "general": ["local-model", "primary", "medium-fast"],
        "narrow": ["local-model"],
        "untagged": ["local-model"],
        "metadata": ["local-model"],
        "no-model": ["no-default-models"],
    }
    assert "shared_models" not in keys["narrow"]


def test_app_router_keys_are_local_tagged_budgeted_and_skip_missing_values(tmp_path):
    template = yaml.safe_load((DEFAULTS / "56d-freellmapi-key.yml").read_text())[
        "_llm_router_static_virtual_keys_applications"]
    variables = {"bao_apps_secrets": {
        f"LLM_ROUTER_{app.upper()}_RO_API_KEY": f"sk-fixture-{app}"
        for app in ("youtrack", "twenty", "cribl", "splunk")},
        "llm_router_small_model": "small",
        "llm_router_primary_model": "primary",
        "_llm_router_key_daily_budget": 12}
    keys = render(tmp_path, template, **variables)
    assert len(keys) == 4
    assert all(key["value"] == f"sk-fixture-{key['alias']}" and key["allowed_classes"] == ["local"]
               and key["models"] == ["small", "primary"] and key["models_authoritative"]
               and key["tags"] == ["&local", "&zdr", "!free", "!retains"]
               and key["router_settings"] == {"enable_tag_filtering": True} and key["daily_budget"] == 12
               for key in keys)
    missing = render(tmp_path, template, **{**variables, "bao_apps_secrets": {}})
    create = next(task for task in yaml.safe_load((ROLE / "tasks" / "seed-keys.yml").read_text())
                  if task.get("ansible.builtin.uri", {}).get("url", "").endswith("/key/generate"))
    assert render(tmp_path, create["loop"], llm_router_virtual_keys=missing) == []


def test_only_the_setup_key_holds_the_claude_route(tmp_path):
    declared = yaml.safe_load((DEFAULTS / "60-virtual-keys.yml").read_text())
    keys = {item["alias"]: item for item in render(tmp_path, declared["_llm_router_virtual_keys_source"], **{
        **INPUTS,
        "_llm_router_declared_virtual_keys": [key("claude-setup"), key("other")],
        "llm_router_priority_effective_key_tiers": {"claude-setup": 0, "other": 0},
        "_llm_router_model_id_key_exceptions": declared["_llm_router_model_id_key_exceptions"],
        "_llm_router_private_zdr_model_scope": [],
        "llm_router_freellmapi_only_model_ids": [],
        "llm_router_chatgpt_sol_groups": [],
        "llm_router_claude_setup_only_model_ids": ["hosted-model"],
    })}
    assert keys["claude-setup"]["models"] == ["local-model", "hosted-model"]
    assert keys["other"]["models"] == ["local-model"]


def test_local_key_settings_drop_every_hosted_step(tmp_path):
    declared = yaml.safe_load((DEFAULTS / "58-review-key-fallbacks.yml").read_text())
    settings = render(
        tmp_path, declared["llm_router_review_key_router_settings"],
        llm_router_review_key_fallbacks=declared["llm_router_review_key_fallbacks"],
        llm_router_primary_model="medium", llm_router_studio_small_fallback_route="studio-small",
        _llm_router_m_d1_rungs_by_class={"local": ["medium", "large"]},
        llm_router_review_private_chain=[], llm_router_review_oss_chain=[],
        llm_router_model_group_aliases={}, llm_router_lane_purpose_aliases={"critical": []},
        _llm_router_fallback_map_base_source={},
        _llm_router_fallback_map_source={"medium": ["hosted-model"], "large": ["medium", "hosted-model"]},
    )
    assert settings["local"] == {
        "fallbacks": [{"medium": []}, {"large": ["medium"]}], "context_window_fallbacks": []}


@pytest.mark.parametrize("alias", ["local", "oss", "private"])
def test_review_chain_holds_local_models_only(tmp_path, alias):
    declared = yaml.safe_load((DEFAULTS / "58-review-key-fallbacks.yml").read_text())
    assert render(
        tmp_path, declared[f"llm_router_review_{alias}_chain"],
        llm_router_review_local_fallback_groups=["large"], llm_router_ci_luna_groups=["hosted-model"],
    ) == ["large"]


@pytest.mark.parametrize(("named_set", "expected"), [
    ({"router_settings_ref": "local"}, {"fallbacks": [], "enable_tag_filtering": True}),
    ({}, {"enable_tag_filtering": True}),
])
def test_new_key_starts_with_the_set_it_names(tmp_path, named_set, expected):
    tasks = yaml.safe_load((ROLE / "tasks" / "seed-keys.yml").read_text())
    create = next(task["ansible.builtin.uri"] for task in tasks
                  if task.get("ansible.builtin.uri", {}).get("url", "").endswith("/key/generate"))
    assert render(
        tmp_path, create["body"]["router_settings"],
        item={"router_settings": {"enable_tag_filtering": True}, **named_set},
        llm_router_review_key_router_settings={"local": {"fallbacks": []}},
    ) == expected


def run_hermes_check(tmp_path, models, **fields):
    """Run the role's own check of the Hermes keys on one tier-0 key, by default one that the list names."""
    checked = {"alias": "hermes-listed", "priority_tier": 0, "allowed_classes": ["local"], "models": models, **fields}
    play = [{
        "hosts": "localhost",
        "gather_facts": False,
        "vars": {
            "llm_router_local_only_key_aliases": ["hermes-listed"],
            "_llm_router_virtual_keys_without_values": [checked],
            "llm_router_d1_group_class_by_name": {
                "review-local": "local", "medium": "local", "hosted-model": "paid-zdr"},
            "llm_router_review_aliases": {"local": "review-local"},
            "_llm_router_hermes_local_only_profiles": [],
            "_llm_router_directly_callable_ladder_names": ["review-local", "hosted-model"],
            "llm_router_hermes_default_fallback_chain": [],
            "_llm_router_agent_excluded_groups": [],
        },
        "tasks": [{"ansible.builtin.include_tasks": str(HERMES_CHECK)}],
    }]
    playbook = tmp_path / "play.json"
    playbook.write_text(json.dumps(play))
    return subprocess.run(["ansible-playbook", "-i", "localhost,", "-c", "local", str(playbook)],
                          capture_output=True, text=True, check=False, timeout=60)


def test_listed_hermes_key_needs_no_hosted_model(tmp_path):
    run = run_hermes_check(tmp_path, ["review-local"])
    assert run.returncode == 0, run.stdout + run.stderr


def test_listed_hermes_key_with_a_hosted_model_is_refused(tmp_path):
    run = run_hermes_check(tmp_path, ["review-local", "hosted-model"])
    assert run.returncode != 0
    assert "cloud=['hosted-model']" in run.stdout


@pytest.mark.parametrize(("models", "tags", "passes"), [
    (["medium"], ["&local"], True),
    (["medium", "hosted-model"], ["&local"], False),
    (["medium"], [], False),
])
def test_only_a_hermes_key_tagged_local_may_hold_a_few_local_models(tmp_path, models, tags, passes):
    run = run_hermes_check(tmp_path, models, alias="hermes-narrow", tags=tags)
    assert (run.returncode == 0) is passes, run.stdout + run.stderr
