"""The Nautobot sidecar queries the token-authenticated REST GraphQL endpoint;
/graphql/ is the browser view and refuses a token with a CSRF 403."""

from __future__ import annotations

import asyncio
import runpy
import sys
from pathlib import Path
from unittest import mock

import pytest

SERVER = (
    Path(__file__).resolve().parents[2]
    / "roles/agentgateway_docker/files/mcp_nautobot_server.py"
)


def test_query_posts_to_the_api_graphql_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NAUTOBOT_URL", "https://nautobot.example.test")
    monkeypatch.setenv("NAUTOBOT_READ_TOKEN", "example-token")
    fastmcp, httpx = mock.MagicMock(), mock.MagicMock()
    fastmcp.FastMCP.return_value.tool = lambda fn: fn
    client = httpx.AsyncClient.return_value.__aenter__.return_value
    client.post = mock.AsyncMock(return_value=mock.MagicMock())

    with mock.patch.dict(sys.modules, {"fastmcp": fastmcp, "httpx": httpx}):
        server = runpy.run_path(str(SERVER))
    asyncio.run(server["nautobot_graphql"]("{ devices { name } }"))

    assert client.post.await_args_list[0].args == ("https://nautobot.example.test/api/graphql/",)
