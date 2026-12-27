"""Validate the pinned price map and controller fetch policy."""

import jinja2
import yaml
from ansible.plugins.filter.core import FilterModule
from ansible.plugins.test.core import TestModule as AnsibleTests

from test_price_map_reload import ROLE_ROOT

DEFAULTS_FILE = ROLE_ROOT / "defaults/main/66-price-map-rates.yml"
TASK_FILE = ROLE_ROOT / "tasks/price-map-rates.yml"


def _defaults() -> dict:
    return yaml.safe_load(DEFAULTS_FILE.read_text(encoding="utf-8"))


def test_fetched_price_map_validation_rejects_fewer_than_minimum_keys():
    expression = _defaults()["llm_router_price_map_rates_document_valid_when"]
    validate = jinja2.Environment().compile_expression(expression)

    def valid(document: dict, override: str = "") -> bool:
        return bool(
            validate(
                hostvars={"localhost": {"_llm_router_price_map_rates_document": document}},
                llm_router_price_map_rates_file=override,
            )
        )

    assert not valid({str(index): {} for index in range(1000)})
    assert valid({str(index): {} for index in range(1001)})
    assert valid({"fixture": {}}, "fixture.json")


def test_default_url_uses_the_version_from_the_litellm_package_pin():
    packages = [
        line
        for line in (ROLE_ROOT / "files/requirements.in")
        .read_text(encoding="utf-8")
        .splitlines()
        if line and not line.startswith("#")
    ]
    environment = jinja2.Environment()
    environment.tests.update(AnsibleTests().tests())
    environment.filters.update(FilterModule().filters())
    url = environment.from_string(_defaults()["llm_router_price_map_rates_url"]).render(
        llm_router_pip_packages=packages
    )
    version = next(
        package.split("==", 1)[1]
        for package in packages
        if package.startswith("litellm[proxy]==")
    )
    assert url.endswith(f"/v{version}/model_prices_and_context_window.json")


def test_task_keeps_fetch_failures_loud_and_shares_controller_facts():
    block, = yaml.safe_load(TASK_FILE.read_text())
    assert block["run_once"] is True
    assert block["delegate_to"] == "localhost"
    steps = block["block"]
    fetch = next(task for task in steps if "ansible.builtin.uri" in task)
    assert fetch["ansible.builtin.uri"]["return_content"] is True
    assert (fetch["retries"], fetch["delay"]) == (3, 2)
    checks = [check for task in steps for check in task.get("ansible.builtin.assert", {}).get("that", [])]
    assert "{{ llm_router_price_map_rates_document_valid_when }}" in checks
    assert "_llm_router_price_map_rates_response.status | default(0) | int == 200" in checks
    facts = [task for task in steps if "ansible.builtin.set_fact" in task]
    assert all(task["delegate_facts"] is True for task in facts)
    rates = next(task["ansible.builtin.set_fact"]["llm_router_price_rates"] for task in facts
                 if task["ansible.builtin.set_fact"].get("llm_router_price_rates"))
    assert "model.split('/', 1)[0] == price_model.provider" in rates
    assert "model.split('/', 1)[1]" in rates
