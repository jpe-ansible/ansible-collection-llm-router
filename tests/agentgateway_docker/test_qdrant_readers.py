"""What the gateway's vector store readers take from the role."""

from __future__ import annotations

from pathlib import Path

from test_authz_render import ROLE_DEFAULTS

ROLE = Path(__file__).resolve().parents[2] / "roles/agentgateway_docker"
COMPOSE = (ROLE / "templates/docker-compose.yml.j2").read_text()
CATALOG = (ROLE / "defaults/main/18-mcp-catalog.yml").read_text()
MEMORY_GATE = "agentgateway_docker_qdrant_memory_mcp_api_key | length > 0"


def test_key_consumer_reads_the_one_secret_field() -> None:
    expression = ROLE_DEFAULTS["agentgateway_docker_qdrant_api_key"].replace('"', "'")
    assert "bao_local_llm_secrets" in expression
    assert "['QDRANT_API_KEY']" in expression
    assert "lookup(" not in expression


def test_memory_sidecar_writes_the_trusted_collection() -> None:
    assert ROLE_DEFAULTS["agentgateway_docker_qdrant_mcp_collection"] == "agent_memories"
    expression = ROLE_DEFAULTS["agentgateway_docker_qdrant_memory_mcp_api_key"]
    assert "qdrant_docker_memory_mcp_jwt" in expression
    assert "QDRANT_MEMORY_MCP_JWT" in expression
    assert "QDRANT_API_KEY" not in expression
    assert 'QDRANT_API_KEY: "{{ agentgateway_docker_qdrant_memory_mcp_api_key }}"' in COMPOSE
    assert 'QDRANT_READ_ONLY: "true"' not in COMPOSE
    assert MEMORY_GATE in CATALOG


def test_shared_sidecar_cache_exists_for_either_qdrant_consumer() -> None:
    volume_gate = COMPOSE.rsplit("{% if", 1)[-1].split("{% endif %}", 1)[0]
    assert MEMORY_GATE in volume_gate
    assert "agentgateway_docker_qdrant_api_key | length > 0" in volume_gate
    assert "volumes:\n  mcp_qdrant_cache:" in volume_gate
