"""The LangFlow key reaches the local primary model only."""

from pathlib import Path

import yaml

KEYS = Path(__file__).resolve().parents[2] / "roles/llm_router/defaults/main/56-static-virtual-keys.yml"


def test_langflow_key_is_limited_to_the_local_primary_model() -> None:
    defaults = yaml.safe_load(KEYS.read_text(encoding="utf-8"))
    (key,) = [item for item in defaults["_llm_router_static_virtual_keys_core"] if item["alias"] == "langflow"]

    assert key["allowed_classes"] == ["local"]
    assert key["models"] == "{{ [llm_router_primary_model] }}"
    assert key["models_authoritative"] is True
