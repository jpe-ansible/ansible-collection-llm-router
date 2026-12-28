"""GPU deployments require a profile and honor explicit parallelism."""

import jinja2
import pytest
import yaml
from ansible.plugins.filter.core import FilterModule

from test_price_map_reload import TEMPLATE_ROOT

ENTRY = {"client_model_id": "fixture", "tier": "gpu", "context_window": 4096, "execution_width": 16}


def _render(**values):
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_ROOT),
        trim_blocks=True,
        undefined=jinja2.StrictUndefined,
    )
    env.filters = FilterModule().filters() | env.filters
    text = env.get_template("model-list-gpu.yaml.j2").render(
        llm_router_gpu_models=[{**ENTRY, **values}],
        llm_router_gpu_profile_accelerators={"example": "fixture"},
        llm_router_priority_tiers=[{"priority": 1, "tier": 1, "team_id": "fixture"}],
        llm_router_deployment_tags_by_entry={},
        llm_router_gpu_profile_base_urls=dict.fromkeys(["", "example"], "https://host.example.com/v1"),
        llm_router_light_api_key="placeholder",
        litellm_model=lambda model: model["client_model_id"],
        local_bounds=lambda model, priority_tier: "",
        delegation_hints=lambda model: "",
    )
    return yaml.safe_load(text)[0]


def test_gpu_deployment_preserves_an_explicit_parallelism_override():
    assert _render(profile="example", max_parallel_requests=7)["litellm_params"]["max_parallel_requests"] == 7


def test_a_deployment_without_a_profile_is_refused_not_rendered_unlabelled():
    with pytest.raises(jinja2.UndefinedError, match="profile"):
        _render()
