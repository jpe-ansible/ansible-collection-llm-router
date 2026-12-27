"""Verify the package pin, lock hashes and installer policy."""

from __future__ import annotations

import re

import yaml
from packaging.requirements import Requirement

from test_price_map_reload import ROLE_ROOT


PIN_FILE = ROLE_ROOT / "files" / "requirements.in"
LOCK_FILE = ROLE_ROOT / "files" / "requirements.txt"
IDENTITY_FILE = ROLE_ROOT / "defaults" / "main" / "00-identity.yml"
INSTALL_TASK = ROLE_ROOT / "tasks" / "install-runtime.yml"


def test_pin_is_declared():
    source = PIN_FILE.read_text()
    pin = re.search(r"(?m)^litellm\[proxy\]==(?P<version>\d+\.\d+\.\d+)$", source)
    assert pin, f"{PIN_FILE} does not declare a litellm[proxy]==X.Y.Z pin"
    assert "# renovate: datasource=pypi depName=litellm" in source
    assert "requirements.in" in IDENTITY_FILE.read_text()

    lock_pin = re.search(
        r"(?m)^litellm(?:\[proxy\])?==(?P<version>\d+\.\d+\.\d+)",
        LOCK_FILE.read_text(),
    )
    assert lock_pin and lock_pin.group("version") == pin.group("version"), (
        "The compiled lock must contain the Renovate-managed LiteLLM source pin"
    )


def test_every_compiled_requirement_has_a_hash():
    lock = LOCK_FILE.read_text()
    package_line = re.compile(r"^[A-Za-z0-9_.-]+(?:\[[^]\n]+\])?==")
    lines = lock.splitlines()
    blocks = []
    for index, line in enumerate(lines):
        if not package_line.match(line):
            continue
        block = [line]
        for following in lines[index + 1 :]:
            if package_line.match(following):
                break
            block.append(following)
        blocks.append((line, "\n".join(block)))

    assert blocks, f"{LOCK_FILE} has no compiled package entries"
    unhashed = [line for line, block in blocks if "--hash=sha256:" not in block]
    assert not unhashed, "Compiled requirements without hashes:\n" + "\n".join(unhashed)


def test_installer_uses_hash_enforcement():
    tasks = yaml.safe_load(INSTALL_TASK.read_text())
    installer = next(task["ansible.builtin.pip"] for task in tasks if "requirements" in task.get("ansible.builtin.pip", {}))
    assert installer["requirements"] == "{{ llm_router_home }}/requirements.txt"
    assert installer["extra_args"] == "--require-hashes"


def test_default_pip_requirements_are_named_exact_pins():
    defaults_dir = IDENTITY_FILE.parent
    requirements = []
    for path in defaults_dir.glob("*.yml"):
        for name, value in yaml.safe_load(path.read_text()).items():
            if name.endswith(("_pip_packages", "_uv_package")) and "{{" not in str(value):
                requirements.extend(value if isinstance(value, list) else [value])
    assert requirements
    for value in requirements:
        requirement = Requirement(value)
        assert len(requirement.specifier) == 1, value
        assert next(iter(requirement.specifier)).operator == "==", value
