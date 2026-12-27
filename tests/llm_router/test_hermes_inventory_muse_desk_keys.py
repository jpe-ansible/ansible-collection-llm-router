"""The hermes-inventory and hermes-muse-desk keys are secret-gated, local-only, and narrow. Runs bare or under pytest."""
import ast
from pathlib import Path

import jinja2
import yaml

ROLE = Path(__file__).resolve().parents[2] / "roles" / "llm_router"
KEYS = yaml.safe_load(
    (ROLE / "defaults" / "main" / "56a-target-keys.yml").read_text()
)["_llm_router_target_virtual_keys"]
CRAWL4AI_SERVER_ID = yaml.safe_load(
    (ROLE / "defaults" / "main" / "80-mcp.yml").read_text()
)["llm_router_mcp_crawl4ai_server_id"]


def _row(alias: str) -> dict:
    return next(item for item in KEYS if item["alias"] == alias)


def _render(template: str, vars_: dict) -> str:
    return jinja2.Environment().from_string(template).render(**vars_).strip()


def _vars(secrets: dict, ocr_model: str = "qwen3-vl-ocr") -> dict:
    return {
        "llm_router_primary_model": "medium",
        "llm_router_ocr_model": ocr_model,
        "bao_apps_secrets": secrets,
        "_llm_router_hermes_profile_daily_budget": 2.0,
    }


def test_crawl4ai_grants_stay_scoped_to_donna_and_pepper():
    pepper = _row("pepper")
    for alias in ("hermes-inventory", "hermes-muse-desk"):
        row = _row(alias)
        assert row["allowed_classes"] == pepper["allowed_classes"] == ["local"]
        assert row["models_authoritative"] is True
        assert row["tags"] == pepper["tags"]
        assert row["router_settings"] == pepper["router_settings"]
        assert row["object_permission"] == {
            "mcp_servers": [], "mcp_access_groups": [], "agents": []
        }
        assert row["daily_budget"] == pepper["daily_budget"]

    assert pepper["object_permission"]["mcp_servers"] == [CRAWL4AI_SERVER_ID]
    assert _row("donna")["object_permission"]["mcp_servers"] == [
        "context7", "grep", "docs", "splunk", "vikunja_ro", CRAWL4AI_SERVER_ID]


def test_inventory_key_reaches_primary_and_ocr_when_ocr_is_served():
    row = _row("hermes-inventory")
    vars_ = _vars({
        "hermes_inventory_llm_router_key": "sk-inv",
        "hermes_muse_desk_llm_router_key": "sk-md",
    })
    assert _render(row["value"], vars_) == "sk-inv"
    assert _render(row["enabled"], vars_) == "True"
    assert ast.literal_eval(_render(row["models"], vars_)) == ["medium", "qwen3-vl-ocr"]


def test_absent_ocr_never_enters_the_model_list():
    row = _row("hermes-inventory")
    vars_ = _vars({"hermes_inventory_llm_router_key": "sk-inv"}, ocr_model="")
    assert ast.literal_eval(_render(row["models"], vars_)) == ["medium"]


def test_muse_desk_key_reaches_primary_only():
    row = _row("hermes-muse-desk")
    vars_ = _vars({"hermes_muse_desk_llm_router_key": "sk-md"})
    assert _render(row["value"], vars_) == "sk-md"
    assert _render(row["enabled"], vars_) == "True"
    assert ast.literal_eval(_render(row["models"], vars_)) == ["medium"]


def test_both_keys_stay_disabled_without_their_secret_field():
    for alias, field in (
        ("hermes-inventory", "hermes_inventory_llm_router_key"),
        ("hermes-muse-desk", "hermes_muse_desk_llm_router_key"),
    ):
        row = _row(alias)
        vars_ = _vars({"unrelated_llm_router_key": "sk-unrelated"})
        assert field not in vars_["bao_apps_secrets"]
        assert _render(row["value"], vars_) == ""
        assert _render(row["enabled"], vars_) == "False"


if __name__ == "__main__":
    test_crawl4ai_grants_stay_scoped_to_donna_and_pepper()
    test_inventory_key_reaches_primary_and_ocr_when_ocr_is_served()
    test_absent_ocr_never_enters_the_model_list()
    test_muse_desk_key_reaches_primary_only()
    test_both_keys_stay_disabled_without_their_secret_field()
    print("all checks passed")
