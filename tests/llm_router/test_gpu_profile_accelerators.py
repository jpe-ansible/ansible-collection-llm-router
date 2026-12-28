"""Member variables determine accelerator labels for every profile."""

import jinja2.nativetypes
import pytest
import yaml

from test_price_map_reload import ROLE_ROOT

GPU_PROFILES = ROLE_ROOT / "defaults/main/21-gpu-profiles.yml"


def _mapping(members: list[dict], hostvars: dict, groups: dict | None = None) -> dict:
    template = yaml.safe_load(GPU_PROFILES.read_text(encoding="utf-8"))[
        "llm_router_gpu_profile_accelerators"
    ]
    env = jinja2.nativetypes.NativeEnvironment(undefined=jinja2.StrictUndefined)
    return env.from_string(template).render(
        llm_router_gpu_members=members, hostvars=hostvars, groups=groups or {}
    )


@pytest.mark.parametrize("label, groups", [
    ("primary", {"llm_gpu_legacy_group": ["host.example.com"]}),
    ("gpu-fixture-lane", {}),
])
def test_a_declared_value_passes_through_unchanged(label, groups):
    members = [{"host": "host.example.com", "active": "main", "co_resident": ["small"]}]
    hostvars = {"host.example.com": {"llm_gpu_accelerator": label}}
    assert _mapping(members, hostvars, groups) == {"main": label, "small": label}
