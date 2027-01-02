"""A ticket that does not exist is a normal tool result; every other error stays an error."""

import asyncio
import json
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CALLBACK = REPO_ROOT / "roles/llm_router/files/callbacks/mcp_not_found.py"
MISSING = json.dumps({"error": "not_found", "message": "The requested object was not found."})


@pytest.fixture
def handler(monkeypatch):
    hooks = types.ModuleType("litellm.integrations.custom_logger_v2")
    hooks.CustomLoggerV2 = object
    hooks.Field = types.SimpleNamespace(model="model", tool_result="tool_result")
    hooks.Hook = types.SimpleNamespace(mcp_tool_result="mcp_tool_result")
    hooks.Patch = lambda: types.SimpleNamespace(set=lambda field, value: (field, value))
    hooks.on = lambda hook, reads, writes: lambda function: function
    mcp_types = types.ModuleType("mcp.types")
    mcp_types.TextContent = mcp_types.CallToolResult = types.SimpleNamespace
    for name, module in {
        "litellm": types.ModuleType("litellm"),
        "litellm.integrations": types.ModuleType("litellm.integrations"),
        "litellm.integrations.custom_logger_v2": hooks,
        "mcp": types.ModuleType("mcp"),
        "mcp.types": mcp_types,
    }.items():
        monkeypatch.setitem(sys.modules, name, module)
    namespace = {"__name__": "mcp_not_found_test"}
    exec(compile(CALLBACK.read_text(), str(CALLBACK), "exec"), namespace)  # noqa: S102 - callback source under test
    return namespace["proxy_handler_instance"]


def _call(handler, tool, text, is_error=True):
    result = types.SimpleNamespace(content=[types.SimpleNamespace(text=text)], is_error=is_error)
    view = types.SimpleNamespace(model=f"MCP: {tool}", tool_result=result)
    return asyncio.run(handler.return_empty_result(view, None))


def test_a_missing_ticket_becomes_a_result_without_an_error(handler):
    field, result = _call(handler, "zammad_clerk-get_ticket", MISSING)

    assert field == "tool_result"
    assert not getattr(result, "is_error", False)
    assert json.loads(result.content[0].text) == {"found": False, "message": "The requested object was not found."}


@pytest.mark.parametrize(
    ("tool", "text", "is_error"),
    [
        ("zammad_clerk-update_ticket", MISSING, True),
        ("zammad_clerk-get_ticket", '{"error": "search_failed", "message": "x"}', True),
        ("zammad_clerk-get_ticket", "Internal error", True),
        ("zammad_clerk-get_ticket", '{"ticket": {"id": 1}}', False),
    ],
)
def test_any_other_result_is_left_alone(handler, tool, text, is_error):
    assert _call(handler, tool, text, is_error) is None
