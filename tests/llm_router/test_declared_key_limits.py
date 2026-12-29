"""Every key declared by hand carries a daily limit."""

from pathlib import Path

import yaml

DEFAULTS = Path(__file__).resolve().parents[2] / "roles/llm_router/defaults/main"


def test_every_declared_key_has_a_daily_limit():
    keys = [entry for path in sorted(DEFAULTS.glob("56*.yml"))
            for value in yaml.safe_load(path.read_text()).values() if isinstance(value, list)
            for entry in value if isinstance(entry, dict) and "alias" in entry]
    assert keys
    assert [key["alias"] for key in keys if not key.get("daily_budget")] == []
