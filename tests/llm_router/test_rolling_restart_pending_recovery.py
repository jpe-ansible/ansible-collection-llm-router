"""A rolling restart preserves pending work and detects newer configuration."""

import yaml

from _role_render import render
from test_price_map_reload import ROLE_ROOT

PENDING_TASKS = ROLE_ROOT / "tasks/mark-restart-pending.yml"


def test_rolling_restart_detects_config_written_after_active_unit_start() -> None:
    tasks = yaml.safe_load(PENDING_TASKS.read_text(encoding="utf-8"))
    steps = {task["name"]: task for task in tasks}

    service = steps["Read LiteLLM service state before checking its rendered config"]
    assert service["ansible.builtin.systemd_service"] == {"name": "{{ llm_router_service }}"}
    assert service["register"] == "llm_router_rolling_service"

    config = steps["Read rendered router config timestamp"]
    assert config["ansible.builtin.stat"] == {"path": "{{ llm_router_config_file }}"}
    assert config["register"] == "llm_router_rolling_config"

    config_mtime = steps["Format rendered router config timestamp in the member timezone"]
    assert config_mtime["ansible.builtin.command"]["argv"] == [
        "date",
        "--date=@{{ llm_router_rolling_config.stat.mtime }}",
        "+%Y-%m-%d %H:%M:%S.%6N",
    ]
    assert config_mtime["changed_when"] is False
    assert config_mtime["check_mode"] is False

    pending = steps["Mark active routers with newer config pending"]
    pending_expression = pending["ansible.builtin.set_fact"]["llm_router_restart_pending"]
    for state, exists, stamp, previous, expected in (
        ("active", True, "00.000001", False, True),
        ("active", True, "00.000000", False, False),
        ("inactive", True, "00.000001", False, False),
        ("active", False, "00.000001", False, False),
        ("inactive", False, "00.000000", True, True),
    ):
        status = {"ActiveState": state, "ActiveEnterTimestamp": "Mon 2026-01-05 12:00:00 UTC"}
        result = render(pending_expression, {
            "llm_router_restart_pending": previous,
            "llm_router_rolling_service": {"status": status},
            "llm_router_rolling_config": {"stat": {"exists": exists}},
            "llm_router_rolling_config_mtime": {"stdout": "2026-01-05 12:00:" + stamp},
        })
        assert yaml.safe_load(result) is expected, (state, exists, stamp, previous)
