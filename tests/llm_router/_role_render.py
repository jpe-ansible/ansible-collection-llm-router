"""Read a role's defaults and render its templates with Ansible's filters."""

from __future__ import annotations

from functools import cache
from pathlib import Path
from typing import Any

import yaml
from ansible import constants
from ansible.plugins.filter import core, mathstuff
from jinja2 import ChainableUndefined, Environment, StrictUndefined
from jinja2.nativetypes import NativeEnvironment

from test_price_map_reload import ROLE_ROOT


@cache
def defaults_of(role: str) -> dict[str, Any]:
    """Read the local router defaults and the installed Hermes profile list."""
    if role == "llm_router":
        base = ROLE_ROOT / "defaults"
    else:
        relative = Path("ansible_collections/jacobpevans/hermes/roles/hermes_agent/defaults")
        base = next(Path(root) / relative for root in constants.COLLECTIONS_PATHS if (Path(root) / relative).is_dir())
    merged: dict[str, Any] = {}
    for part in sorted((base / "main").glob("*.yml")):
        merged.update(yaml.safe_load(part.read_text()) or {})
    if role == "hermes_agent":
        profiles = NativeEnvironment(undefined=StrictUndefined).from_string(merged["hermes_agent_profiles"])
        merged["hermes_agent_profiles"] = profiles.render(merged)
    return merged


def render(text: str, context: dict[str, Any], *, lenient: bool = False) -> str:
    """Render a Jinja template with Ansible's filter plugins.

    Strict by default, so a template that reads a variable the test did not
    supply fails here instead of rendering as an empty string. Lenient is for
    whole-file consumers, where unrelated variables are not what is under test.
    """
    env = Environment(
        autoescape=False,
        keep_trailing_newline=True,
        undefined=ChainableUndefined if lenient else StrictUndefined,
    )
    env.filters = mathstuff.FilterModule().filters() | core.FilterModule().filters() | env.filters
    return env.from_string(text).render(**context)
