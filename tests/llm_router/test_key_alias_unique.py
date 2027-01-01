"""No two declared LiteLLM keys may carry the same alias."""
from collections import Counter
from pathlib import Path

import yaml

DEFAULTS = Path(__file__).resolve().parents[2] / "roles/llm_router/defaults/main"
KEY_LISTS = {
    "56-static-virtual-keys.yml": "_llm_router_static_virtual_keys_core",
    "56-static-virtual-keys-local.yml": "_llm_router_static_virtual_keys_local",
    "56a-target-keys.yml": "_llm_router_target_virtual_keys",
    "56b-workstation-keys.yml": "_llm_router_workstation_virtual_keys",
}


def declared_lists():
    return {name: yaml.safe_load((DEFAULTS / file).read_text())[name]
            for file, name in KEY_LISTS.items()}


def test_declared_key_aliases_are_unique():
    aliases = [key["alias"] for keys in declared_lists().values() for key in keys]
    duplicates = sorted(alias for alias, count in Counter(aliases).items() if count > 1)
    assert not duplicates, f"LiteLLM refuses a repeated key alias; duplicated: {duplicates}"


def test_every_declared_key_list_holds_a_key():
    for name, keys in declared_lists().items():
        assert keys, f"{name} declares no key"
