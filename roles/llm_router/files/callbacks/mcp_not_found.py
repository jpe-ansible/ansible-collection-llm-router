"""Return a ticket that does not exist as a normal tool result.

An MCP client can pause a tool server after several error results, and a lookup without a match is no fault of the
server. Every other error, and every error of a tool that writes, stays as it is.
"""

import json

from litellm.integrations.custom_logger_v2 import CustomLoggerV2, Field, Hook, Patch, on
from mcp.types import CallToolResult, TextContent


class McpNotFound(CustomLoggerV2):
    @on(Hook.mcp_tool_result, reads={Field.model, Field.tool_result}, writes={Field.tool_result})
    async def return_empty_result(self, view, ctx):
        # LiteLLM names the tool in the model field: "MCP: <tool>". get_ticket_articles matches too.
        if "get_ticket" not in view.model or not view.tool_result.is_error:
            return None
        try:
            reply = json.loads(view.tool_result.content[0].text)
            if reply["error"] != "not_found":
                return None
            text = json.dumps({"found": False, "message": reply["message"]})
        except (AttributeError, IndexError, KeyError, TypeError, ValueError):
            return None
        return Patch().set(Field.tool_result, CallToolResult(content=[TextContent(type="text", text=text)]))


proxy_handler_instance = McpNotFound()
