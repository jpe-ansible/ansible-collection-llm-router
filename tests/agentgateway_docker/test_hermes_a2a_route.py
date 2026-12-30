"""Hermes A2A route rendering through agentgateway."""

from __future__ import annotations

from typing import Any
from cel_subset import authorize
import jinja2
import pytest
import yaml
from test_authz_render import ENV, ROLE_DEFAULTS, _render, _routes


def test_hermes_a2a_target_uses_the_published_container_and_port_contract() -> None:
    targets = ROLE_DEFAULTS["agentgateway_docker_a2a_targets"]
    hermes = next(target for target in targets if target["name"] == "hermes")
    assert hermes["path_prefix"] == "/a2a/hermes/"
    hostvars = {"localhost": {"tofu_data": {
        "containers": {"hermes-agent": {"ip": "192.0.2.1"}},
        "constants": {"service_ports": {"hermes_a2a": 9901}},
    }}}
    assert ENV.from_string(hermes["host"]).render(hostvars=hostvars) == "192.0.2.1:9901"
    board_targets = yaml.safe_load(ENV.from_string(
        ROLE_DEFAULTS["agentgateway_docker_board_clerk_a2a_targets"]
    ).render(
        agent_callers_app_logins=[{"app": "vikunja", "agent": "fixture-caller", "consumer_class": "hermes"}],
        agentgateway_docker_a2a_targets=targets,
        agentgateway_docker_hermes_a2a_caller_tokens={"fixture-caller": "fixture-token"},
    ))
    hermes_host = hermes["host"]
    hermes_targets = [target for target in targets if target["host"] == hermes_host] + board_targets
    assert board_targets
    assert all(target["caller_tokens"] == "{{ agentgateway_docker_hermes_a2a_caller_tokens }}"
               and "bearer_token" not in target for target in hermes_targets)
    langgraph = next(target for target in targets if target["name"] == "langgraph")
    assert langgraph["backend_path_prefix"] == "/a2a/"
    assert "caller_tokens" not in langgraph
    token = ENV.from_string(ROLE_DEFAULTS["agentgateway_docker_hermes_a2a_token"])
    assert token.render(bao_apps_secrets={"hermes_a2a_token": "fixture"}) == "fixture"
    with pytest.raises(jinja2.UndefinedError, match="hermes_a2a_token is required"):
        token.render(bao_apps_secrets={})


def test_default_peer_roster_preserves_registered_a2a_callers() -> None:
    agents = {
        "trusted-agent": {"trust_tier": "trusted"},
        "untrusted-agent": {"trust_tier": "untrusted"},
        "no-tier-agent": {},
    }
    registry = {"claude-code": {"trust_tier": "trusted"}, "unseeded": {"trust_tier": "trusted"}}
    keys = {f"{name.replace('-', '_')}_agentgateway_key": f"fixture-{name}" for name in [*agents, "claude-code"]}
    routes = _routes(_render(agents=agents, keys=keys, registry=registry, extra={
        "agentgateway_docker_a2a_targets": [
            {"name": name, "path_prefix": f"/a2a/{name}/", "host": "host.example.com:8000"}
            for name in ("hermes", "langgraph")
        ],
    }))
    a2a_routes = [route for route in routes if "a2a" in route.get("policies", {})]
    assert len(a2a_routes) == 2
    for route, allowed in zip(a2a_routes, ({"trusted-agent", "claude-code"}, {*agents, "claude-code"})):
        policies = route["policies"]
        assert policies["apiKey"]["mode"] == "strict"
        rules = policies["authorization"]["rules"]
        for caller in [*agents, *registry, "unknown"]:
            assert authorize(rules, {"apiKey": {"agent": caller}})[0] is (caller in allowed)
        assert not authorize(rules, {})[0]


@pytest.mark.parametrize(("enabled", "expected"), [(False, set()), (True, {"hermes", "jarvis"})])
def test_homelab_check_admits_its_two_callers_only_while_its_switch_is_on(enabled: bool, expected: set[str]) -> None:
    agents = {name: {"trust_tier": "trusted"} for name in ("hermes", "jarvis", "other-agent")}
    routes = _routes(_render(agents=agents, keys={f"{name.replace('-', '_')}_agentgateway_key": f"fixture-{name}"
                                                  for name in agents}, extra={
        "llm_router_hermes_homelab_check_key_enabled": enabled,
        "agentgateway_docker_a2a_targets": [
            {"name": "homelab-check", "path_prefix": "/a2a/hermes/homelab-check/", "host": "host.example.com:9901"}],
    }))
    rules = next(route for route in routes if "a2a" in route.get("policies", {}))["policies"]["authorization"]["rules"]
    assert {caller for caller in agents if authorize(rules, {"apiKey": {"agent": caller}})[0]} == expected


def test_a2a_routes_authenticate_callers_and_use_peer_allowlists() -> None:
    agents = {
        "hermes-brain": {"trust_tier": "trusted"},
        "paperclip": {"trust_tier": "untrusted"},
        "no-tier-agent": {},
    }
    keys = {
        "hermes_brain_agentgateway_key": "fixture-hermes-caller-key",
        "paperclip_agentgateway_key": "fixture-paperclip-caller-key",
        "no_tier_agent_agentgateway_key": "fixture-no-tier-caller-key",
    }
    a2a_targets = [
        {
            "name": "hermes",
            "path_prefix": "/a2a/hermes/",
            "host": "host.example.com:9901",
            "bearer_token": "fixture-hermes-upstream-token",
        },
        {
            "name": "langgraph",
            "path_prefix": "/a2a/langgraph/",
            "backend_path_prefix": "/a2a/",
            "host": "host.example.com:5000",
        },
    ]
    routes = _routes(
        _render(
            agents=agents,
            keys=keys,
            extra={
                "agentgateway_docker_a2a_targets": a2a_targets,
                "agentgateway_docker_agent_roster": [
                    {"agent": "hermes", "allowed_callers": ["hermes-brain"]},
                    {"agent": "langgraph", "allowed_callers": ["paperclip"]},
                ],
            },
        )
    )
    a2a_routes = [
        route for route in routes
        if route.get("policies", {}).get("a2a") == {}
    ]
    hermes = a2a_routes[0]
    langgraph = a2a_routes[1]

    assert routes.index(hermes) < routes.index(langgraph)
    assert hermes["matches"][0]["path"] == {"pathPrefix": "/a2a/hermes/"}
    assert hermes["policies"]["urlRewrite"] == {"path": {"prefix": "/"}}
    assert langgraph["policies"]["urlRewrite"] == {"path": {"prefix": "/a2a/"}}
    assert hermes["policies"]["apiKey"]["mode"] == "strict"
    assert hermes["policies"]["apiKey"]["location"] == {
        "expression": ROLE_DEFAULTS["agentgateway_docker_a2a_caller_key_expression"]
    }
    metadata = {
        entry["metadata"]["agent"]: entry["metadata"]
        for entry in hermes["policies"]["apiKey"]["keys"]
    }
    assert metadata == {
        "hermes-brain": {"agent": "hermes-brain", "tier": "trusted"},
        "paperclip": {"agent": "paperclip", "tier": "untrusted"},
        "no-tier-agent": {"agent": "no-tier-agent"},
    }
    rules = hermes["policies"]["authorization"]["rules"]
    assert rules == [{"allow": 'apiKey.agent in ["hermes-brain"]'}]

    def allowed(agent: str | None) -> bool:
        request: dict[str, Any] = {
            "request": {"method": "POST", "path": "/a2a/hermes/"}
        }
        if agent is not None:
            request["apiKey"] = metadata[agent]
        return authorize(rules, request)[0]

    assert allowed("hermes-brain")
    assert not allowed("paperclip")
    assert not allowed("no-tier-agent")
    assert not allowed(None)

    assert hermes["backends"][0] == {
        "host": "host.example.com:9901",
        "policies": {
            "backendAuth": {
                "key": {
                    "value": "fixture-hermes-upstream-token",
                    "location": {
                        "header": {"name": "authorization", "prefix": "Bearer "}
                    },
                }
            }
        },
    }
    assert langgraph["matches"][0]["path"] == {"pathPrefix": "/a2a/langgraph/"}
    assert langgraph["policies"]["apiKey"]["mode"] == "strict"
    langgraph_rules = langgraph["policies"]["authorization"]["rules"]
    assert authorize(langgraph_rules, {"apiKey": metadata["paperclip"]})[0]
    assert not authorize(langgraph_rules, {"apiKey": metadata["hermes-brain"]})[0]
    assert not authorize(langgraph_rules, {})[0]


ROSTER: dict[str, Any] = {
    "brain": {"trust_tier": "trusted", "a2a_url": "http://host.example.com:9901/"},
    "graph": {"a2a_url": "http://host.example.com:5000/a2a/", "a2a_callers": ["trusted-agent", "unkeyed"]},
    "plain": {"trust_tier": "trusted"},
    "hermes": {"a2a_url": "http://host.example.com:1/"},
}


def _derived(roster: dict[str, Any], secrets: dict[str, str] | None = None) -> Any:
    source = ROLE_DEFAULTS["agentgateway_docker_roster_a2a_targets"].replace("\\", "\\\\")
    rendered = ENV.from_string(source).render(
        ai_agents=roster,
        agentgateway_docker_a2a_targets=ROLE_DEFAULTS["agentgateway_docker_a2a_targets"],
        bao_apps_secrets=secrets or {},
    )
    return yaml.safe_load(rendered)


def test_roster_agents_with_a2a_url_get_routes_and_static_names_win() -> None:
    targets = _derived(ROSTER, secrets={"brain_a2a_token": "fixture-brain", "graph_a2a_token": "fixture-kv"})
    requirement = ROLE_DEFAULTS["agentgateway_docker_a2a_targets"][0]["require"]
    assert targets == [
        {"name": "brain", "path_prefix": "/a2a/brain/", "host": "host.example.com:9901",
         "require": requirement.replace("/a2a/hermes", "/a2a/brain"),
         "backend_path_prefix": "/", "bearer_token": "fixture-brain"},
        {"name": "graph", "path_prefix": "/a2a/graph/", "host": "host.example.com:5000",
         "require": requirement.replace("/a2a/hermes", "/a2a/graph"),
         "backend_path_prefix": "/a2a/", "bearer_token": "fixture-kv"},
    ]


def test_static_routes_stay_and_derived_routes_follow_with_their_callers() -> None:
    agents = {"trusted-agent": {"trust_tier": "trusted"}, "untrusted-agent": {"trust_tier": "untrusted"}}
    keys = {f"{name.replace('-', '_')}_agentgateway_key": f"fixture-{name}" for name in agents}
    derived = _derived(ROSTER)
    routes = _routes(_render(agents={**agents, **ROSTER}, keys=keys, extra={
        "agentgateway_docker_a2a_targets": [
            {"name": name, "path_prefix": f"/a2a/{name}/", "host": "host.example.com:8000"}
            for name in ("hermes", "langgraph")
        ],
        "agentgateway_docker_roster_a2a_targets": derived,
    }))
    a2a = {route["matches"][0]["path"]["pathPrefix"]: route for route in routes if "a2a" in route.get("policies", {})}
    assert list(a2a) == ["/a2a/hermes/", "/a2a/langgraph/", "/a2a/brain/", "/a2a/graph/"]
    for target in derived:
        rules = a2a[target["path_prefix"]]["policies"]["authorization"]["rules"]
        assert rules == [{"allow": 'apiKey.agent in ["trusted-agent"]'}, {"require": target["require"]}]


def test_an_agent_without_a_token_gets_a_route_without_a_backend_credential() -> None:
    assert "bearer_token" not in _derived({"graph": ROSTER["graph"]})[0]


def test_a_url_without_http_fails_the_render() -> None:
    with pytest.raises(jinja2.exceptions.UndefinedError, match="a2a_url must be an http:// URL"):
        _derived({"brain": {"a2a_url": "https://host.example.com/"}})
