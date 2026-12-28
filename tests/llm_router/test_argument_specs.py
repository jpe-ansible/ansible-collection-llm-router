"""Ansible fills in each described option before the role's first task: an option that needs a task gets no entry."""

import re
from pathlib import Path

import jinja2
import yaml
from ansible.module_utils.common.arg_spec import ArgumentSpecValidator
from jinja2 import nodes

ROLE = Path(__file__).resolve().parents[2] / "roles" / "llm_router"
JINJA = jinja2.Environment(extensions=["jinja2.ext.do", "jinja2.ext.loopcontrols"])


def _load(folder):
    return [yaml.safe_load(path.read_text(encoding="utf-8")) or {} for path in sorted((ROLE / folder).rglob("*.yml"))]


DEFAULTS = {name: value for data in _load("defaults/main") for name, value in data.items()}
SPEC = yaml.safe_load((ROLE / "meta/argument_specs.yml").read_text(encoding="utf-8"))
OPTIONS = {name: option for entry in SPEC["argument_specs"].values() for name, option in entry["options"].items()}


def _names(value):
    if isinstance(value, (list, dict)):
        return set().union(*map(_names, value.values() if isinstance(value, dict) else value))
    return {node.name for node in JINJA.parse(str(value).replace("\\", "\\\\")).find_all(nodes.Name) if node.ctx == "load"}


def _set_by_tasks(node):
    """The names of set_fact and register, and of the registry files that a task loads."""
    if isinstance(node, list):
        return set().union(*map(_set_by_tasks, node))
    if not isinstance(node, dict):
        return set(re.findall(r"\b_llm_registry_\w+", str(node)))
    own = set(node.get("ansible.builtin.set_fact") or {}) | ({node["register"]} if "register" in node else set())
    return own.union(*map(_set_by_tasks, node.values()))


def _reached(name):
    seen, todo = set(), [name]
    while todo:
        new = _names(DEFAULTS.get(todo.pop(), "")) - seen
        seen |= new
        todo += new
    return seen


def test_each_option_that_needs_no_task_is_described_and_no_other():
    from_tasks = _set_by_tasks(_load("tasks"))
    assert set(OPTIONS) == {name for name in DEFAULTS if name[0] != "_" and not _reached(name) & from_tasks}


def test_the_plain_defaults_have_the_described_type():
    plain = {name: DEFAULTS[name] for name in OPTIONS if not re.search(r"{[{%]", str(DEFAULTS[name]))}
    assert ArgumentSpecValidator(OPTIONS).validate(plain).error_messages == []
