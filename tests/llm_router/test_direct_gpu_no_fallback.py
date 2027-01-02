"""Direct GPU names fail fast and belong only to the default Hermes key."""

from pathlib import Path

import yaml

from _role_render import defaults_of, render

ROLE = Path(__file__).resolve().parents[2] / "roles" / "llm_router"
DEFAULTS = defaults_of("llm_router")


def value(expression, **context):
    return yaml.safe_load(render(expression, context))


def fail_fast_names(direct_models):
    return value(DEFAULTS["llm_router_local_only_fail_fast_names"],
                 llm_router_role_deployments=[],
                 llm_router_cross_modality_fail_fast_names=[],
                 llm_router_light_lane_local_only_names=["light", "fast", "cheap", "small"],
                 llm_router_direct_gpu_models=direct_models,
                 llm_router_benchmark_only_model_names=[])


def fallback_map(local_names, direct_aliases):
    base = value(DEFAULTS["_llm_router_fallback_map_base_source"],
                 _llm_router_m_hermes_default_fallback_chain=["hermes-default"],
                 llm_router_cross_modality_fail_fast_names=[],
                 llm_router_local_only_fail_fast_names=local_names,
                 llm_router_entry_point_fallback_overrides={},
                 llm_router_model_group_aliases={}, llm_router_zdr_entry_point_names=[],
                 llm_router_zdr_unasserted_terminal_rungs=[],
                 llm_router_hermes_own_fallback_by_group={"hermes-default": ["fallback"]},
                 llm_router_ci_luna_groups=[], llm_router_chatgpt_sol_groups=[], llm_router_local_only_chains={},
                 llm_router_context_window_wider_groups=[], llm_router_entry_point_names=[],
                 llm_router_hermes_agents=[], llm_router_freellmapi_only_model_ids=[])
    return value(DEFAULTS["_llm_router_fallback_map_source"],
                 _llm_router_fallback_map_base_source=base,
                 llm_router_registry_enabled_route_names=[],
                 llm_router_direct_route_aliases=direct_aliases,
                 llm_router_role_deployments=[])


def hermes_profile_keys(direct_models):
    return value(DEFAULTS["_llm_router_hermes_profile_keys"],
                 _llm_router_hermes_profile_names=["default", "analysis"],
                 hermes_agent_identity="hermes", llm_router_agent_key_enabled={},
                 llm_router_hermes_homelab_check_key_enabled=False,
                 hermes_agent_profiles=[], bao_apps_secrets={},
                 _llm_router_hermes_locked_profiles=[],
                 _llm_router_consumer_classes_all=["local", "sub"],
                 llm_router_small_capability_name="small", llm_router_small_model="light",
                 llm_router_primary_model="medium", llm_router_large_model="large",
                 llm_router_d1_all_key_groups=["wide"], llm_router_agent_only_groups=[],
                 _llm_router_directly_callable_ladder_names=[],
                 llm_router_direct_gpu_models=direct_models,
                 llm_router_hermes_default_fallback_chain=[],
                 llm_router_review_aliases={"local": "review-local"},
                 llm_router_studio_model_names=[], _llm_router_agent_excluded_groups=[],
                 llm_router_sandbox_only_model_ids=[], llm_router_benchmark_only_model_names=[],
                 _llm_router_hermes_profile_object_permissions={},
                 llm_router_mcp_hermes_object_permission={"mcp_servers": []},
                 llm_router_mcp_registered_server_ids=[],
                 llm_router_mcp_default_object_permission={"mcp_servers": []},
                 llm_router_hermes_profile_daily_budget=1,
                 llm_router_agent_local_only=[], _llm_router_hermes_local_only_profiles=[],
                 _llm_router_hermes_profile_local_only_key_names=[],
                 _llm_router_hermes_profile_model_narrowing={})


def test_direct_gpu_names_fail_fast_without_changing_context_escape():
    aliases = ["gpu-direct-a", "gpu-direct-b"]
    models = [{"direct_route_aliases": aliases}]
    before = fail_fast_names([])
    after = fail_fast_names(models)
    assert after == before + aliases
    assert after[:4] == ["light", "fast", "cheap", "small"]

    before_config = {"fallbacks": fallback_map(before, []), "default_fallbacks": ["fallback"]}
    after_config = {"fallbacks": fallback_map(after, aliases), "default_fallbacks": ["fallback"]}
    assert after_config["default_fallbacks"] == before_config["default_fallbacks"]
    assert {name: chain for name, chain in after_config["fallbacks"].items()
            if name not in before_config["fallbacks"]} == dict.fromkeys(aliases, [])

    entry_points = value(DEFAULTS["llm_router_entry_point_names"],
                         llm_router_all_servable_models=[], llm_router_ci_luna_groups=[],
                         llm_router_model_group_aliases=dict.fromkeys(aliases),
                         llm_router_direct_route_aliases=aliases, llm_router_auto_router_ids=[])
    escape_groups = value(DEFAULTS["llm_router_context_window_escape_groups"],
                          _llm_router_m_local_fallback_groups=[],
                          llm_router_hermes_virtual_models=[],
                          llm_router_entry_point_names=entry_points,
                          llm_router_cross_modality_fail_fast_names=[])
    assert entry_points == []
    assert not set(aliases).intersection(escape_groups)
    context_pairs = value(DEFAULTS["llm_router_context_window_fallbacks"],
                          llm_router_hermes_own_fallback_by_group={},
                          llm_router_entry_point_fallback_overrides={},
                          llm_router_freellmapi_only_model_ids=[],
                          llm_router_context_window_wider_groups=["wide"],
                          llm_router_context_window_override_wider_groups=["wide"],
                          llm_router_context_window_escape_groups=escape_groups,
                          llm_router_small_capability_name="small",
                          llm_router_small_alias_local_zdr_entrypoint=False,
                          llm_router_small_alias_zdr_context_window_targets=[],
                          llm_router_local_only_fail_fast_names=after,
                          _llm_router_m_local_fallback_groups=[], llm_router_primary_model="medium",
                          llm_router_all_servable_models=[], llm_router_role_deployments=[],
                          llm_router_light_lane_local_only_names=["light", "fast", "cheap", "small"])
    assert not set(aliases).intersection(name for pair in context_pairs for name in pair)


def test_only_default_hermes_key_gains_direct_gpu_names():
    aliases = ["gpu-direct-a", "gpu-direct-b"]
    before = {key["alias"]: key["models"] for key in hermes_profile_keys([])}
    after = {key["alias"]: key["models"] for key in hermes_profile_keys(
        [{"direct_route_aliases": aliases}])}
    assert set(before) == set(after) == {"hermes-default", "hermes-analysis"}
    assert after["hermes-default"] == before["hermes-default"] + aliases
    assert after["hermes-analysis"] == before["hermes-analysis"]
