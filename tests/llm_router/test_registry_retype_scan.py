"""Virtual key policy reconciliation."""

import yaml

from _registry_retype_scan import _Permissive
from test_price_map_reload import ROLE_ROOT


def test_virtual_key_settings_reconcile_only_when_referenced() -> None:
    """Key settings seed on create and reconcile only for keys naming a settings entry."""
    seed_file = ROLE_ROOT / "tasks/seed-keys.yml"
    tasks = yaml.load(seed_file.read_text(), Loader=_Permissive)
    by_name = {task.get("name"): task for task in tasks}
    create = by_name["Create the caller keys that have a seeded value (an existing alias is not a failure)"]
    create_body = create["ansible.builtin.uri"]["body"]
    assert "item.router_settings" in create_body["router_settings"]
    assert "item.tags" in create_body["metadata"]
    assert "item.sensitivity_tag" in create_body["metadata"]

    policy_file = ROLE_ROOT / "tasks/reconcile-seeded-key-policy.yml"
    policy_tasks = yaml.load(policy_file.read_text(), Loader=_Permissive)
    policy_by_name = {task.get("name"): task for task in policy_tasks}
    compute = policy_by_name["Compute the key policy update each live key still needs, if any"]
    reconcile_expr = compute["ansible.builtin.set_fact"]["_llm_router_key_updates"]
    assert "item.tags" not in reconcile_expr
    assert "_sensitivity_tag" in reconcile_expr
    assert "llm_router_review_key_router_settings[_k.router_settings_ref]" in reconcile_expr
    assert "_router_settings_changed" in reconcile_expr
    assert "combine({'router_settings': _router_settings_target})" in reconcile_expr

    update = policy_by_name["Reconcile caller policy for live keys that changed"]
    assert update["ansible.builtin.uri"]["body"] == "{{ item.body }}"
