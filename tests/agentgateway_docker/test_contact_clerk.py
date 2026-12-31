"""The optional contact route is a text-only, caller-scoped view of an existing Hermes target."""

from __future__ import annotations

import hashlib

import yaml
from test_authz_render import (
    BASELINE_SHA256,
    ROLE_DEFAULTS,
    _render,
    _routes,
    _strip_default_mcp_route_auth,
)
from test_facade_route import _task, _task_passes

TARGET = {
    "name": "youtrack-clerk",
    "path_prefix": "/a2a/hermes/youtrack-clerk/",
    "backend_path_prefix": "/youtrack-clerk/",
    "host": "hermes.example.test:9901",
    "caller_tokens": {"caller": "fixture-backend-token"},
}


def test_empty_default_preserves_the_rendered_config() -> None:
    assert ROLE_DEFAULTS["agentgateway_docker_contact_clerks"] == []
    rendered = _strip_default_mcp_route_auth(_render())
    assert hashlib.sha256(rendered.encode()).hexdigest() == BASELINE_SHA256


def test_named_contact_tool_uses_its_a2a_target_and_caller_policy() -> None:
    rendered = _render(
        agents={"caller": {"owns": []}},
        keys={"caller_agentgateway_key": "fixture-caller-key"},
        extra={
            "agentgateway_docker_a2a_targets": [TARGET],
            "agentgateway_docker_contact_clerks": [TARGET["name"]],
            "agentgateway_docker_agent_roster": [
                {"agent": TARGET["name"], "allowed_callers": ["caller"]},
            ],
        },
    )
    routes = _routes(rendered)
    contact = next(
        route
        for route in routes
        if route["matches"][0]["path"].get("pathPrefix") == f"/contact/{TARGET['name']}/"
    )
    a2a = next(
        route
        for route in routes
        if route["matches"][0]["path"].get("pathPrefix") == TARGET["path_prefix"]
    )
    backend = contact["backends"][0]["mcp"]["targets"][0]
    openapi = backend["openapi"]
    # The gateway takes an inline schema only as text; a mapping stops it at start.
    document = yaml.safe_load(openapi["schema"])
    operation = document["paths"]["/"]["post"]
    schema = operation["requestBody"]["content"]["application/json"]["schema"]

    assert backend["name"] == "contact"
    assert openapi["host"] == TARGET["host"]
    assert document["servers"] == [{"url": TARGET["backend_path_prefix"]}]
    assert operation["operationId"] == "contact"
    assert schema == {"type": "object", "required": ["text"], "properties": {"text": {"type": "string"}}}
    assert operation["description"] == "Send text to youtrack-clerk."
    assert contact["policies"]["apiKey"]["keys"]
    for policy in ("apiKey", "authorization", "requestHeaderModifier"):
        assert contact["policies"][policy] == a2a["policies"][policy]
    request = backend["policies"]["transformations"]["request"]
    assert "fixture-backend-token" in request["set"]["authorization"]
    assert '"messageId":uuid()' in request["body"]
    assert "contextId" not in request["body"]
    assert '"text":json(request.body).text' in request["body"]


def test_unknown_contact_clerk_fails_with_the_invalid_name() -> None:
    task = _task("Validate contact clerk targets")
    context = {
        "agentgateway_docker_contact_clerks": ["unknown-clerk"],
        "agentgateway_docker_a2a_targets": [TARGET],
        "agentgateway_docker_board_clerk_a2a_targets": [],
    }

    assert not _task_passes(task, **context)
    assert "Unknown names:" in task["ansible.builtin.assert"]["fail_msg"]
