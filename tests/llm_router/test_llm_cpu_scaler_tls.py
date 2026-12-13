"""The CPU scaler verifies Proxmox API TLS with the supplied cluster CA."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ROLE_TEMPLATES = REPO_ROOT / "roles" / "llm_cpu_scaler" / "templates"


def test_cpu_scaler_uses_the_proxmox_cluster_ca_for_tls():
    script_template = (ROLE_TEMPLATES / "llm-cpu-scaler.py.j2").read_text(encoding="utf-8")
    unit_template = (ROLE_TEMPLATES / "llm-cpu-scaler.service.j2").read_text(encoding="utf-8")

    assert "ssl.create_default_context(cafile=" in script_template
    assert "_create_unverified_context" not in script_template
    assert "Environment=PROXMOX_API_CA_FILE={{ llm_cpu_scaler_cfg.install_dir }}/proxmox-ca.pem" in unit_template
