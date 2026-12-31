"""During a renewal the old key of a caller stays valid, for that caller only."""

import ast
import base64

import yaml

from catalog_render import ENV, REPO_ROOT
from test_authz_render import AGENTS, KEYS, _key_hash, _render, _route_for_path, _routes

TASKS = REPO_ROOT / "roles/agentgateway_docker/tasks/old_caller_keys.yml"


def test_old_key_stays_valid_beside_the_new_one():
    owners = {"splunk": "splunk-heimdall"}
    changed = {**KEYS, "other_agent_agentgateway_key": "example-key-other-agent-2"}
    running = base64.b64encode(_render(AGENTS, owners, KEYS).encode()).decode()
    expression = yaml.safe_load(TASKS.read_text())[1]["ansible.builtin.set_fact"]["agentgateway_docker_old_key_hashes"]
    old = ast.literal_eval(ENV.from_string(expression).render(agentgateway_docker_running_config={"content": running}))

    def keys(extra):
        block = _route_for_path(_routes(_render(AGENTS, owners, changed, extra)), "/splunk")["policies"]["apiKey"]
        return [(key["metadata"]["agent"], key["keyHash"]) for key in block["keys"]]

    new = ("other-agent", _key_hash("example-key-other-agent-2"))
    same = ("splunk-heimdall", _key_hash("example-key-splunk-owner"))
    assert keys({}) == [new, same]
    assert keys({"agentgateway_docker_old_key_hashes": old}) == [
        new, ("other-agent", _key_hash("example-key-other-agent")), same
    ]
