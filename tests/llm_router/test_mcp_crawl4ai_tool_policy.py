"""An empty tool list would allow all tools, so the router must supply a fallback."""

import pytest
import yaml

from _role_render import render
from test_slack_agent_tool_tiers import ROUTER, _servers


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
