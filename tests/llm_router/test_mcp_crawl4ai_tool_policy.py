"""An empty tool list would allow all tools, so the router must supply a fallback."""

import pytest
import yaml

from _role_render import defaults_of, render
from test_price_map_reload import ROLE_ROOT


ROUTER = defaults_of("llm_router")


def _servers(context: dict) -> dict:
    context.update(
        {
            "llm_router_mcp_zammad_server_id": "zammad",
            "llm_router_mcp_zammad_command": "/usr/bin/zammad-mcp",
            "llm_router_mcp_zammad_args": [],
            "llm_router_mcp_zammad_allowed_tools": [],
            "llm_router_mcp_slack_enabled": False,
            "llm_router_mcp_next_ai_drawio_enabled": False,
            "llm_router_hermes_vikunja_clerk_variants_enabled": False,
            "ansible_managed": "managed by Ansible",
        }
    )
    template = (ROLE_ROOT / "templates/mcp-servers.yaml.j2").read_text(encoding="utf-8")
    return yaml.safe_load(render(template, context))["mcp_servers"]


@pytest.mark.parametrize("inputs, expected", [
    ({}, ["md"]),
    ({"crawl4ai_mcp_allowed_tools": []}, ["md"]),
    ({"crawl4ai_mcp_allowed_tools": ["example"]}, ["example"]),
])
def test_router_crawl4ai_entry_allows_only_configured_tools(inputs, expected):
    tools = yaml.safe_load(render(ROUTER["llm_router_mcp_crawl4ai_allowed_tools"], inputs))
    server = _servers({
        "llm_router_mcp_crawl4ai_enabled": True,
        "llm_router_mcp_crawl4ai_allowed_tools": tools,
        "llm_router_mcp_crawl4ai_server_id": "crawl4ai",
        "llm_router_mcp_crawl4ai_url": "https://host.example.com",
        "_llm_router_app_agent_matrix": [],
    })["crawl4ai"]
    assert server["allow_all_keys"] is False
    assert server["allowed_tools"] == expected
