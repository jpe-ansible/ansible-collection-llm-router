"""The Hatchet work-loop key gets three Semaphore tools, and no other static key gets that server."""

from __future__ import annotations

from _role_render import defaults_of

ROUTER = defaults_of("llm_router")
TOOLS = ["run_task", "get_task", "get_task_raw_output"]


def test_only_the_work_loop_key_may_start_and_read_a_converge() -> None:
    grants = {
        key["alias"]: key["object_permission"]
        for key in ROUTER["_llm_router_static_virtual_keys_core"] + ROUTER["_llm_router_static_virtual_keys_local"]
        if "semaphore_write" in str(key.get("object_permission", ""))
    }
    assert grants == {
        "hatchet-work-loop": {
            "mcp_servers": ["semaphore_write"],
            "mcp_tool_permissions": {"semaphore_write": TOOLS},
        }
    }
    for other in ("_llm_router_freellmapi_static_virtual_key", "_llm_router_static_virtual_keys_applications"):
        assert "semaphore_write" not in str(ROUTER[other]), other
    tier = next(row for row in ROUTER["llm_router_app_agent_tiers"] if row["id"] == "semaphore-write")
    assert set(TOOLS) <= set(tier["allowed_tools"])
