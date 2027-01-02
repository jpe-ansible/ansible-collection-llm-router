"""A registry row names its class of time limit; the limit itself comes from the class input."""

import json

import pytest
import yaml
from _role_render import render
from test_price_map_reload import ROLE_ROOT

TASKS = yaml.safe_load((ROLE_ROOT / "tasks/registry-catalog-projection.yml").read_text())
PROJECTION = next(
    task["ansible.builtin.set_fact"]["_llm_router_catalog_projection"]
    for task in TASKS
    if task["name"] == "Project model limits from the shared catalog"
)


@pytest.mark.parametrize(
    ("row", "limit", "errors"),
    [
        ({}, 900, 0),
        ({"timeout_class": "fast"}, 85, 0),
        ({"timeout_class": "slow"}, 85, 1),
    ],
)
def test_class_decides_the_limit(row, limit, errors):
    result = json.loads(render(PROJECTION, {
        "llm_router_model_registry": [{"client_model_id": "m", "upstream_model_id": "m", "enabled": True, **row}],
        "llm_router_model_artifacts_by_id": {},
        "llm_model_catalog_models": [{"name": "m", "request_timeout": 900}],
        "llm_router_local_fast_timeout_seconds": 85,
    }))
    assert result["entries"][0]["request_timeout"] == limit
    assert len(result["errors"]) == errors
