"""Clerk and evaluation write tiers share the role's tool allowlist."""

import yaml

from test_price_map_reload import ROLE_ROOT


def test_clerk_and_eval_tiers_share_the_youtrack_write_tools() -> None:
    defaults = yaml.safe_load((ROLE_ROOT / "defaults/main/81-app-agents.yml").read_text())
    tiers = {row["id"]: row for row in defaults["llm_router_app_agent_tiers"]}

    shared = tiers["youtrack-write"]
    for tier_id, field in (
        ("youtrack-clerk-write", "YOUTRACK_YOUTRACK_CLERK_RW_API_TOKEN"),
        ("youtrack-eval-write", "YOUTRACK_YOUTRACK_EVAL_RW_API_TOKEN"),
    ):
        tier = tiers[tier_id]
        assert tier["app"] == "youtrack"
        assert tier["tier"] == "write"
        assert tier["token_field"] == field
        assert tier["allowed_tools"] == shared["allowed_tools"]
