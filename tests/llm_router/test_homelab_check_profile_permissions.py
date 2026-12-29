"""The gated homelab-check profile holds only its declared local model and tools."""

from __future__ import annotations

import json
import re

import jinja2
import yaml
import pytest

from test_price_map_reload import ROLE_ROOT
from _role_render import defaults_of, render


ROUTER = defaults_of("llm_router")
PROFILE = {
    "name": "homelab-check",
    "locked": True,
    "feature_gate": "llm_router_hermes_homelab_check_key_enabled",
    "model": "fixture-homelab-check",
    "mcp": ["docs", "splunk", "nautobot", "semaphore_read"],
}
BASE_PROFILE = {"name": "web-reader", "locked": True, "model": "fixture-reader-model", "mcp": ["crawl4ai"]}
PROFILE_SERVERS = PROFILE["mcp"]


def _lookup(context: dict):
    return lambda plugin, name, default=False: context.get(name, default)


def _profiles(include_homelab_check: bool = True) -> list[dict]:
    return [BASE_PROFILE, PROFILE] if include_homelab_check else [BASE_PROFILE]


def _profile_keys(gate_enabled: bool, include_homelab_check: bool = True) -> dict[str, dict]:
    profiles = _profiles(include_homelab_check)
    context = {
        **ROUTER,
        "hermes_agent_profiles": profiles,
        "_llm_router_hermes_profile_names": [profile["name"] for profile in profiles],
        "_llm_router_hermes_locked_profiles": profiles,
        "_llm_router_hermes_local_only_profiles": [profile["name"] for profile in profiles],
        "_llm_router_hermes_profile_local_only_key_names": [],
        "_llm_router_hermes_profile_model_narrowing": {},
        "_llm_router_hermes_profile_object_permissions": {},
        "_llm_router_hermes_profile_daily_budget": 1,
        "_llm_router_consumer_classes_all": ["local", "sub", "paid-zdr", "free", "retains"],
        "_llm_router_local_overlay": {},
        "_llm_router_local_agent_groups": ["fixture-local"],
        "_llm_router_directly_callable_ladder_names": [],
        "_llm_router_agent_excluded_groups": [],
        "llm_router_sandbox_only_model_ids": [],
        "llm_router_benchmark_only_model_names": [],
        "llm_router_agent_key_enabled": {},
        "llm_router_hermes_identity": "hermes",
        "hermes_agent_identity": "hermes",
        "bao_apps_secrets": {
            "hermes_fixture_reader_llm_router_key": "fixture-existing-key",
            "hermes_homelab_check_llm_router_key": "fixture-homelab-check-key",
        },
        "llm_router_small_capability_name": "fixture-small",
        "llm_router_small_model": "fixture-small",
        "llm_router_primary_model": "fixture-primary",
        "llm_router_large_model": "fixture-large",
        "llm_router_d1_all_key_groups": [],
        "llm_router_agent_only_groups": [],
        "llm_router_hermes_default_fallback_chain": [],
        "llm_router_review_aliases": {"local": "fixture-review"},
        "llm_router_studio_model_names": [],
        "llm_router_hermes_local_only_rpm_limit": 30,
        "llm_router_mcp_default_object_permission": {"mcp_servers": ["no-mcp-servers"]},
        "llm_router_mcp_hermes_object_permission": {"mcp_servers": []},
        "llm_router_mcp_registered_server_ids": ["crawl4ai"] + (["semaphore_read"] if gate_enabled else []),
        "llm_router_mcp_crawl4ai_enabled": True,
        "llm_router_mcp_crawl4ai_server_id": "crawl4ai",
        "llm_router_hermes_homelab_check_key_enabled": gate_enabled,
    }
    context["lookup"] = _lookup(context)
    value = yaml.safe_load(render(ROUTER["_llm_router_hermes_profile_keys"], context))
    return {key["alias"]: key for key in value if key["enabled"]}


def _profile_models(gate_enabled: bool, include_homelab_check: bool = True) -> dict[str, dict]:
    profiles = _profiles(include_homelab_check)
    context = {
        **ROUTER,
        "hermes_agent_profiles": profiles,
        "llm_router_hermes_agents": {"hermes-agent": {"api_url": ""}},
        "llm_router_hermes_agent_identities": {},
        "llm_router_hermes_identity_bearers": {},
        "bao_apps_secrets": {
            "hermes_web_reader_api_server_key": "fixture-reader-api-key",
            "hermes_homelab_check_api_server_key": "fixture-homelab-check-api-key",
        },
        "llm_router_priority_tiers": [],
        "llm_router_hermes_agent_timeout": 60,
        "llm_router_hermes_agent_context_window": 8192,
        "llm_router_acceptance_candidates_enabled": False,
        "llm_router_hermes_homelab_check_key_enabled": gate_enabled,
    }
    context["lookup"] = _lookup(context)
    template = (ROLE_ROOT / "templates/model-list-hermes-agents.yaml.j2").read_text(encoding="utf-8")
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.filters.update(
        {
            "regex_replace": lambda value, pattern, replacement: re.sub(pattern, replacement, str(value)),
            "to_json": lambda value: json.dumps(
                list(value) if not isinstance(value, (dict, list, tuple, str, bytes)) else value
            ),
            "bool": lambda value: str(value).lower() in {"1", "true", "yes", "on"},
        }
    )
    rendered = env.from_string(template).render(**context)
    return {row["model_name"]: row for row in yaml.safe_load("model_list:\n" + rendered)["model_list"]}


def _mcp_servers(
    gate_enabled: bool, include_homelab_check: bool = True
) -> tuple[dict[str, dict], list[dict]]:
    context = dict(ROUTER)
    context.update(
        {
            "llm_router_hermes_homelab_check_key_enabled": gate_enabled,
            "llm_router_hermes_vikunja_clerk_variants_enabled": False,
            "llm_router_hermes_slack_clerk_key_enabled": False,
            "llm_router_hermes_slack_clerk_variants_enabled": False,
            "hermes_agent_profiles": _profiles(include_homelab_check),
            "ai_agents": {},
            "openbao_secrets_by_domain": {
                "app-agent-semaphore-read": {"SEMAPHORE_AGENT_READ_TOKEN": "fixture-semaphore-read-token"}
            },
            "bao_local_llm_secrets": {},
            "lookup": lambda plugin, name, default=False: context.get(name, default),
        }
    )
    matrix = yaml.safe_load(render(context["_llm_router_app_agent_matrix"], context))
    context["_llm_router_app_agent_matrix"] = matrix
    context.update(
        {
            "llm_router_mcp_zammad_server_id": "zammad",
            "llm_router_mcp_zammad_command": "/usr/bin/zammad-mcp",
            "llm_router_mcp_zammad_args": [],
            "llm_router_mcp_zammad_allowed_tools": [],
            "llm_router_mcp_slack_enabled": False,
            "llm_router_mcp_next_ai_drawio_enabled": False,
            "llm_router_mcp_crawl4ai_enabled": False,
            "ansible_managed": "managed by Ansible",
        }
    )
    template = (ROLE_ROOT / "templates/mcp-servers.yaml.j2").read_text(encoding="utf-8")
    servers = yaml.safe_load(render(template, context))["mcp_servers"]
    return servers, matrix


@pytest.mark.parametrize("gate_enabled", [False, True])
def test_homelab_check_gate_controls_only_its_local_profile_key_model_and_read_server(gate_enabled: bool) -> None:
    assert ROUTER["llm_router_hermes_homelab_check_key_enabled"] is False

    baseline_keys = _profile_keys(False, include_homelab_check=False)
    keys = _profile_keys(gate_enabled)
    baseline_models = _profile_models(False, include_homelab_check=False)
    models = _profile_models(gate_enabled)
    baseline_servers, baseline_matrix = _mcp_servers(False, include_homelab_check=False)
    servers, matrix = _mcp_servers(gate_enabled)

    assert {name: row for name, row in keys.items() if name != "hermes-homelab-check"} == baseline_keys
    if not gate_enabled:
        assert keys == baseline_keys
        assert models == baseline_models
        assert servers == baseline_servers
        assert matrix == baseline_matrix
        return

    key = keys["hermes-homelab-check"]
    assert key["allowed_classes"] == ["local"]
    assert key["models"] == ["fixture-homelab-check"]
    assert set(key["object_permission"]["mcp_servers"]) == set(PROFILE_SERVERS)
    assert len(key["object_permission"]["mcp_servers"]) == len(PROFILE_SERVERS)
    assert set(models) == set(baseline_models) | {"agent-homelab-check"}
    assert models["agent-homelab-check"]["litellm_params"]["model"] == "hosted_vllm/homelab-check"
    assert set(servers) == set(baseline_servers) | {"semaphore_read"}
    assert servers["semaphore_read"]["allowed_tools"] == next(
        tier["allowed_tools"] for tier in ROUTER["llm_router_app_agent_tiers"] if tier["id"] == "semaphore-read"
    )
    enabled = {row["id"] for row in matrix if row["enabled"]}
    baseline_enabled = {row["id"] for row in baseline_matrix if row["enabled"]}
    assert enabled == baseline_enabled | {"semaphore-read"}
