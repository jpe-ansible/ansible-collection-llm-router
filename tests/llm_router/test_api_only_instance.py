"""Contracts for API-only LiteLLM instances and seeded key limits."""

import jinja2
import test_price_map_reload as price_map
import yaml


def _render_env(api_only=None, monkeypatch=None):
    if api_only is not None:
        original = price_map.jinja2.Environment

        def build_environment(*args, **kwargs):
            env = original(*args, **kwargs)
            env.globals["llm_router_api_only"] = api_only
            return env

        monkeypatch.setattr(price_map.jinja2, "Environment", build_environment)
    return price_map._render_env("")


def _render_unit(listen_host):
    template = (price_map.TEMPLATE_ROOT / "litellm.service.j2").read_text(encoding="utf-8")
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.filters["comment"] = lambda value: "\n".join(f"# {line}" for line in str(value).splitlines())
    return env.from_string(template).render(
        ansible_managed="managed by Ansible",
        llm_router_user="litellm",
        llm_router_group="litellm",
        llm_router_home="/var/lib/litellm",
        llm_router_env_file="/etc/litellm/litellm.env",
        llm_router_venv="/opt/litellm-venv",
        llm_router_config_file="/etc/litellm/config.yaml",
        llm_router_listen_host=listen_host,
        llm_router_api_port=4000,
        llm_router_num_workers=1,
    )


def test_defaults_keep_admin_docs_and_openapi_enabled():
    defaults = price_map._defaults()
    env = _render_env()
    assert defaults["llm_router_api_only"] is False
    assert defaults["llm_router_listen_host"] == "0.0.0.0"
    assert all(name not in env for name in ("DISABLE_ADMIN_UI", "NO_DOCS", "NO_OPENAPI"))
    assert "--host 0.0.0.0" in _render_unit(defaults["llm_router_listen_host"])


def test_api_only_disables_ui_docs_and_openapi_and_uses_configured_host(monkeypatch):
    env = _render_env(True, monkeypatch)
    assert all(f"{name}=True" in env for name in ("DISABLE_ADMIN_UI", "NO_DOCS", "NO_OPENAPI"))
    assert "--host 127.0.0.1" in _render_unit("127.0.0.1")


def test_seeded_keys_accept_optional_expiration_and_parallel_limit():
    tasks = yaml.safe_load((price_map.ROLE_ROOT / "tasks/seed-keys.yml").read_text(encoding="utf-8"))
    create = next(task for task in tasks if "rpm_limit" in task.get("ansible.builtin.uri", {}).get("body", {}))
    body = create["ansible.builtin.uri"]["body"]
    assert body["duration"] == "{{ item.duration | default(omit) }}"
    assert body["max_parallel_requests"] == "{{ item.max_parallel_requests | default(omit) }}"
