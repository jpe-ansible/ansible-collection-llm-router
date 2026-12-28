"""Dify routes and log suppression in the gateway role."""

import json

import yaml

from test_authz_render import TASKS, _render, _route_for_path, _routes


def test_fixture_urls_render_as_the_two_path_scoped_agent_routes() -> None:
    targets = [
        {
            "name": "dify-ci-fixer",
            "app": "ci-fixer",
            "url": "https://host.example.com/mcp/server/ci/mcp",
        },
        {
            "name": "dify-code-simplifier",
            "app": "code-simplifier",
            "url": "https://host.example.com/mcp/server/simplify/mcp",
        },
    ]
    routes = _routes(_render(extra={"agentgateway_docker_dify_mcp_targets": targets}))

    assert (
        _route_for_path(routes, "/agents/dify-ci-fixer")["backends"][0]["mcp"]["targets"][0]["mcp"]["host"]
        == targets[0]["url"]
    )
    assert (
        _route_for_path(routes, "/agents/dify-code-simplifier")["backends"][0]["mcp"]["targets"][0]["mcp"]["host"]
        == targets[1]["url"]
    )


def test_every_role_task_that_renders_a_dify_url_suppresses_logs() -> None:
    role_tasks = yaml.safe_load(TASKS.read_text())
    for task in role_tasks:
        serialized = json.dumps(task)
        if "target.url" in serialized or task.get("name") == "Deploy agentgateway config":
            assert task.get("no_log") is True, task.get("name")
    assert next(t for t in role_tasks if t["name"] == "Validate Dify MCP target URLs")["no_log"] is True
