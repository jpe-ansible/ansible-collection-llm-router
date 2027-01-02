"""A GPU model's execution width comes from the serving collection's width filter."""

from pathlib import Path

import jinja2.nativetypes
import yaml
from ansible.plugins.filter.core import FilterModule

TASKS = Path(__file__).resolve().parents[2] / "roles/llm_router/tasks/registry-admission.yml"
CATALOGS = ["llm_profiles", "vllm_serving_profiles_core", "vllm_serving_profiles_specialized",
            "llamacpp_serving_profiles", "sglang_serving_profiles", "vllm_container_serving_profiles_core",
            "vllm_container_serving_profiles_specialized"]


def test_a_gpu_model_takes_the_width_the_filter_returns_for_its_profile():
    tasks = yaml.safe_load(TASKS.read_text(encoding="utf-8"))
    expression = tasks[1]["ansible.builtin.set_fact"]["llm_router_model_registry"]
    env = jinja2.nativetypes.NativeEnvironment()
    env.filters = FilterModule().filters() | env.filters
    # The profile holds no max_num_seqs: only the filter knows its width.
    env.filters["jpe_ansible.llm_serving.llm_parallel_width"] = lambda profile: profile["filter_width"]
    catalogs = {f"_llm_router_admission_profiles_{index}": {name: {}} for index, name in enumerate(CATALOGS)}
    catalogs["_llm_router_admission_profiles_5"][CATALOGS[5]] = {"example": {"filter_width": 20}}
    (model,) = env.from_string(expression).render(
        **catalogs, llm_router_model_registry=[{"tier": "gpu", "profile": "example", "max_parallel_requests": 26}])
    assert (model["execution_width"], model["admitted_waiters"]) == (20, 6)
