# LLM router

[![CI Gate][ci-badge]][ci]
[![Release][release-badge]][release]

Ansible collection that deploys an OpenAI-compatible LLM router, its Redis spend store and the agent gateway.

## Roles

| Role | Purpose |
| --- | --- |
| jacobpevans.llm_router.agentgateway_docker | Runs agentgateway in Docker Compose: one governed proxy for MCP servers, models and agents. |
| jacobpevans.llm_router.llm_router | Deploys the LiteLLM proxy with its model registry, keys and tiers. |
| jacobpevans.llm_router.redis | Installs the Redis instance that holds the router pool's shared spend accounting. |
| jacobpevans.llm_router.open_webui | Installs Open WebUI, the chat page in front of the router. |

## Install

Add this collection to `requirements.yml`:

```yaml
collections:
  - name: https://github.com/jpe-ansible/ansible-collection-llm-router.git
    type: git
    version: v0
```

The roles also need the collections in this repository's [requirements.yml](requirements.yml): `dryvist.homelab`,
`jacobpevans.hermes` and `jpe_ansible.llm_serving`.

Build and install from a local archive:

```sh
ansible-galaxy collection build
ansible-galaxy collection install ./jacobpevans-llm_router-*.tar.gz
```

## Tested with

- `ansible-core` 2.21 and 2.22.

## Usage

```yaml
- name: Configure the LLM router
  hosts: llm_router_group
  roles:
    - jacobpevans.llm_router.llm_router
```

`llm_router` reads its model registry from `llm_router_registry_dir` (default: `llm-models.d/` beside the
playbooks directory).

## Test

```sh
python -m pytest tests
```

Tests that need a model registry or an inventory live with the consumer that holds them.

## Support and contributing

- Issues: [GitHub Issues](https://github.com/jpe-ansible/ansible-collection-llm-router/issues)
- This collection follows the [Ansible Code of Conduct](https://docs.ansible.com/ansible/latest/community/code_of_conduct.html).
- Releases follow semantic versioning; changes are recorded in [CHANGELOG.md](CHANGELOG.md).
- Contributing: see the [Ansible collection contributor guide][collection-guide].

## Licence

Apache-2.0

[ci-badge]: https://github.com/jpe-ansible/ansible-collection-llm-router/actions/workflows/ci-gate.yml/badge.svg?branch=main
[ci]: https://github.com/jpe-ansible/ansible-collection-llm-router/actions/workflows/ci-gate.yml
[release-badge]: https://github.com/jpe-ansible/ansible-collection-llm-router/actions/workflows/release.yml/badge.svg?branch=main
[release]: https://github.com/jpe-ansible/ansible-collection-llm-router/actions/workflows/release.yml
[collection-guide]: https://docs.ansible.com/projects/ansible/latest/community/collection_contributors/collection_requirements.html
