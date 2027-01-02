"""The Hatchet work-loop key reads converge runs with three tools and can't start one."""

from __future__ import annotations

from _role_render import defaults_of

ROUTER = defaults_of("llm_router")
TOOLS = ["list_tasks", "get_task", "get_task_raw_output"]


def test_the_work_loop_key_only_reads_converge_runs() -> None:
    keys = ROUTER["_llm_router_static_virtual_keys_core"] + ROUTER["_llm_router_static_virtual_keys_local"]
    grants = {
        key["alias"]: key["object_permission"] for key in keys if "semaphore" in str(key.get("object_permission"))
    }
    assert grants == {
        "hatchet-work-loop": {
            "mcp_servers": ["semaphore_write"],
            "mcp_tool_permissions": {"semaphore_write": TOOLS},
        }
    }
    for other in ("_llm_router_freellmapi_static_virtual_key", "_llm_router_static_virtual_keys_applications"):
        assert "semaphore" not in str(ROUTER[other]), other
    tier = next(row for row in ROUTER["llm_router_app_agent_tiers"] if row["id"] == "semaphore-write")
    assert set(TOOLS) <= set(tier["allowed_tools"])
