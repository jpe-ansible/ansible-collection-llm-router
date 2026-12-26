"""The memory route names each caller's bank: the caller's tier bank, unless the role names another."""

from pathlib import Path

import yaml
from jinja2 import Environment

ACL = Path(__file__).resolve().parents[2] / "roles/agentgateway_docker/defaults/main/20-hindsight-acl.yml"


def test_a_named_bank_replaces_the_tier_bank() -> None:
    defaults = yaml.safe_load(ACL.read_text())
    banks = Environment().from_string(defaults["agentgateway_docker_hindsight_agent_banks"]).render(
        agentgateway_docker_hindsight_roster_tiers={"jarvis": "trusted", "codex": "trusted"},
        agentgateway_docker_hindsight_bank_names=defaults["agentgateway_docker_hindsight_bank_names"],
    )

    assert yaml.safe_load(banks) == {"jarvis": "jarvis", "codex": "codex-trusted"}
