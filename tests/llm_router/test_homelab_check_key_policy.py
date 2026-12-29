"""Gated permissions for the locked homelab-check profile."""

from __future__ import annotations

import pytest
import yaml

from _role_render import ROLE_ROOT, defaults_of, render

ROUTER = defaults_of("llm_router")


def _profile_state(enabled: bool, include_profile: bool = True) -> tuple[dict, list[dict]]:
    profiles = [
        {"name": "web-reader", "locked": True, "model": "fixture-web-local", "mcp": ["crawl4ai"]},
        {"name": "semaphore-converge", "locked": True, "model": "fixture-semaphore-local",
         "mcp": ["semaphore_write"]},
    ]
    if include_profile:
        profiles.append({"name": "homelab-check", "locked": True, "model": "fixture-homelab-local",
                         "mcp": ["docs", "splunk", "nautobot", "semaphore_read"]})
    context = {
        **ROUTER,
        "hermes_agent_profiles": profiles,
        "hermes_agent_identity": "hermes",
        "llm_router_agent_key_enabled": {},
        "llm_router_hermes_homelab_check_key_enabled": enabled,
        "bao_apps_secrets": {f"hermes_{name}_llm_router_key": f"fixture-{name}-key"
                             for name in ("web_reader", "semaphore_converge", "homelab_check")},
        "llm_router_small_capability_name": "fixture-small",
        "llm_router_small_model": "fixture-small",
        "llm_router_primary_model": "fixture-primary",
        "llm_router_large_model": "fixture-large",
        "llm_router_d1_all_key_groups": [],
        "llm_router_agent_only_groups": [],
        "_llm_router_directly_callable_ladder_names": [],
        "llm_router_hermes_default_fallback_chain": [],
        "llm_router_review_aliases": {"local": "fixture-review-local"},
        "llm_router_studio_model_names": [],
        "_llm_router_agent_excluded_groups": [],
        "llm_router_sandbox_only_model_ids": [],
        "llm_router_benchmark_only_model_names": [],
        "_llm_router_hermes_profile_daily_budget": 2,
        "llm_router_hermes_local_only_rpm_limit": 60,
        "llm_router_mcp_hermes_object_permission": {"mcp_servers": []},
        "llm_router_mcp_registered_server_ids": [
            "crawl4ai", "docs", "splunk", "nautobot", "semaphore_read", "semaphore_write",
        ],
        "llm_router_mcp_default_object_permission": {"mcp_servers": ["no-mcp-servers"]},
        "llm_router_mcp_crawl4ai_enabled": True,
        "llm_router_mcp_crawl4ai_server_id": "crawl4ai",
        "_llm_router_hermes_profile_local_only_key_names": [],
        "_llm_router_hermes_profile_model_narrowing": {},
        "_llm_router_local_overlay": {
            "allowed_classes": ["local"], "tags": ["&local"],
            "router_settings": {"enable_tag_filtering": True},
        },
        "_llm_router_local_agent_groups": ["fixture-local"],
    }
    for name in (
        "_llm_router_hermes_profile_names", "_llm_router_hermes_locked_profiles",
        "_llm_router_hermes_locked_profile_names", "_llm_router_hermes_locked_profile_models",
        "_llm_router_hermes_local_only_profiles",
    ):
        context[name] = yaml.safe_load(render(context[name], context))
    return context, yaml.safe_load(render(context["_llm_router_hermes_profile_keys"], context))


def _caller_keys(profile_keys: list[dict], locked_models: list[str]) -> dict[str, dict]:
    aliases = ["claude-code", "codex", "agy"]
    context = {
        **ROUTER,
        "_llm_router_hermes_profile_keys": profile_keys,
        "_llm_router_static_virtual_keys": [{"alias": alias, "models": [f"base-{alias}"]} for alias in aliases],
        "_llm_router_target_virtual_keys": [], "_llm_router_workstation_virtual_keys": [],
        "_llm_router_agent_keys": [], "_llm_router_hermes_locked_profile_models": locked_models,
        "llm_router_hermes_clerk_caller_key_aliases": aliases,
        "llm_router_vikunja_clerk_key_policy": {
            "enabled": False, "roles": {
                "workstation": {"models": []},
                "workstation-semaphore-converge": {"models": ["agent-semaphore-converge"]},
            },
        },
        "llm_router_slack_clerk_key_policy": {"enabled": False, "roles": {}},
        "_llm_router_vikunja_clerk_managed_models": [],
        "_llm_router_trusted_caller_tiers": ["trusted"], "agent_callers_default_tier": "untrusted",
        "ai_callers": {}, "llm_router_acceptance_candidates_enabled": False,
    }
    values = yaml.safe_load(render(context["_llm_router_declared_virtual_keys"], context))
    return {key["alias"]: key for key in values}


def _app_matrix(context: dict) -> list[dict]:
    context.update({
        "llm_router_hermes_vikunja_clerk_variants_enabled": False,
        "llm_router_hermes_slack_clerk_key_enabled": False,
        "llm_router_hermes_slack_clerk_variants_enabled": False,
        "llm_router_app_agent_trusted_tiers": ["write", "admin"], "ai_agents": {},
        "openbao_secrets_by_domain": {
            "app-agent-semaphore-read": {"SEMAPHORE_AGENT_READ_TOKEN": "fixture-token"},
        },
        "bao_local_llm_secrets": {},
    })
    return yaml.safe_load(render(context["_llm_router_app_agent_matrix"], context))


@pytest.mark.parametrize("enabled", [False, True])
def test_homelab_check_permissions_change_only_with_the_gate(enabled: bool) -> None:
    baseline, baseline_keys = _profile_state(False, include_profile=False)
    context, keys = _profile_state(enabled)
    base = {key["alias"]: key for key in baseline_keys}
    rendered = {key["alias"]: key for key in keys}
    if enabled:
        key = rendered["hermes-homelab-check"]
        assert key["allowed_classes"] == ["local"]
        assert key["models"] == ["fixture-homelab-local"]
        assert sorted(key["object_permission"]["mcp_servers"]) == [
            "docs", "nautobot", "semaphore_read", "splunk",
        ]
        assert {name: value for name, value in rendered.items() if name != key["alias"]} == base
    else:
        assert rendered == base

    callers = _caller_keys(keys, context["_llm_router_hermes_locked_profile_models"])
    base_callers = _caller_keys(baseline_keys, baseline["_llm_router_hermes_locked_profile_models"])
    assert {name: value for name, value in callers.items() if name != "hermes-homelab-check"} == base_callers
    assert all("agent-homelab-check" not in value["models"] for value in callers.values())

    agents = yaml.safe_load(render(ROUTER["llm_router_hermes_agents"], {
        "tofu_data": {"hermes_agents": {"fixture-agent": {}, "homelab-check": {}}},
        "llm_router_hermes_homelab_check_key_enabled": enabled,
    }))
    assert "fixture-agent" in agents
    assert ("homelab-check" in agents) is enabled

    matrix, base_matrix = _app_matrix(context), _app_matrix(baseline)
    read = next(row for row in matrix if row["id"] == "semaphore-read")
    assert read["enabled"] is enabled
    assert read["allowed_tools"] == next(
        tier["allowed_tools"] for tier in ROUTER["llm_router_app_agent_tiers"]
        if tier["id"] == "semaphore-read"
    )
    if enabled:
        assert [row for row in matrix if row["id"] != "semaphore-read"] == [
            row for row in base_matrix if row["id"] != "semaphore-read"
        ]
    else:
        assert matrix == base_matrix
    server_context = {
        **context, "_llm_router_app_agent_matrix": matrix,
        "llm_router_mcp_hermes_object_permission": {"mcp_servers": ["zammad"]},
        "llm_router_mcp_next_ai_drawio_enabled": False, "llm_router_mcp_next_ai_drawio_server_id": "drawio",
        "llm_router_mcp_crawl4ai_enabled": True,
        "llm_router_mcp_registered_server_ids": ROUTER["llm_router_mcp_registered_server_ids"],
    }
    servers = yaml.safe_load(render(server_context["llm_router_mcp_registered_server_ids"], server_context))
    assert ("semaphore_read" in servers) is enabled


@pytest.mark.parametrize(
    ("profile_servers", "router_servers", "expected"),
    [
        pytest.param(
            ["docs", "splunk", "nautobot", "semaphore_read"],
            ["semaphore_read"],
            True,
            id="four-declared-servers",
        ),
        pytest.param(
            ["docs", "semaphore_read", "unknown"],
            ["semaphore_read"],
            False,
            id="unknown-server",
        ),
        pytest.param(
            ["semaphore_read", "crawl4ai"],
            ["semaphore_read", "crawl4ai"],
            False,
            id="two-router-servers",
        ),
        pytest.param(["semaphore_read"], ["semaphore_read"], True, id="single-router-server"),
    ],
)
def test_locked_profile_mcp_assert_accepts_one_router_server_and_known_gateways(
    profile_servers: list[str], router_servers: list[str], expected: bool
) -> None:
    task = next(
        task
        for task in yaml.safe_load((ROLE_ROOT / "tasks/assert-app-agents.yml").read_text(encoding="utf-8"))
        if task["name"] == "Require locked profiles to hold one router MCP server and only known gateway servers"
    )
    context = {
        "_profile": {"name": "fixture", "mcp": profile_servers},
        "llm_router_mcp_registered_server_ids": router_servers,
        "_llm_router_trusted_hub_servers": ROUTER["_llm_router_trusted_hub_servers"],
    }
    results = [
        yaml.safe_load(render("{{ " + condition + " }}", context))
        for condition in task["ansible.builtin.assert"]["that"]
    ]
    assert all(results) is expected
