# ansible-collection-llm-router

Ansible collection for an LLM router and its cache. Galaxy name: `jpe_ansible.llm_router`.

## Roles

| Role | Purpose |
| --- | --- |
| `jpe_ansible.llm_router.llm_router` | llm router |
| `jpe_ansible.llm_router.redis` | >- |
| `jpe_ansible.llm_router.llm_cpu_scaler` | llm cpu scaler |

## Install

```yaml
collections:
  - name: https://github.com/jpe-ansible/ansible-collection-llm-router.git
    type: git
    version: v0
```

## Use

```yaml
- hosts: all
  roles:
    - role: jpe_ansible.llm_router.llm_router
```

## Licence

Apache-2.0. See [LICENSE](LICENSE).
