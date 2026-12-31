"""During a renewal the old key of a named caller stays valid, and no other old key does."""

import ast
import base64

import pytest
import yaml

from catalog_render import ENV, REPO_ROOT
from test_authz_render import AGENTS, KEYS, _key_hash, _render, _route_for_path, _routes

TASKS = REPO_ROOT / "roles/agentgateway_docker/tasks/old_caller_keys.yml"
OTHER, OWNER = "other-agent", "splunk-heimdall"
NEW = {OTHER: _key_hash("example-key-other-agent-2"), OWNER: _key_hash("example-key-splunk-owner-2")}
OLD = {OTHER: _key_hash("example-key-other-agent"), OWNER: _key_hash("example-key-splunk-owner")}


@pytest.mark.parametrize(
    ("named", "removed", "expected"),
    [
        pytest.param([OTHER], None, {OTHER: [NEW[OTHER], OLD[OTHER]], OWNER: [NEW[OWNER]]}, id="only-the-named-caller"),
        pytest.param([OTHER], OTHER, {OWNER: [NEW[OWNER]]}, id="removed-caller-is-gone-though-named"),
    ],
)
def test_old_key_stays_only_for_a_named_caller_of_the_roster(named, removed, expected):
    owners = {"splunk": OWNER}
    changed = {name: f"{value}-2" for name, value in KEYS.items()}
    roster = {name: agent for name, agent in AGENTS.items() if name != removed}
    running = base64.b64encode(_render(AGENTS, owners, KEYS).encode()).decode()
    expression = yaml.safe_load(TASKS.read_text())[1]["ansible.builtin.set_fact"]["agentgateway_docker_old_key_hashes"]
    old = ast.literal_eval(ENV.from_string(expression).render(
        agentgateway_docker_running_config={"content": running}, agentgateway_docker_keep_old_keys=named
    ))
    rendered = _render(roster, owners, changed, {"agentgateway_docker_old_key_hashes": old})
    keys = {}
    for key in _route_for_path(_routes(rendered), "/splunk")["policies"]["apiKey"]["keys"]:
        keys.setdefault(key["metadata"]["agent"], []).append(key["keyHash"])
    assert keys == expected
