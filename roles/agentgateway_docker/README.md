# agentgateway_docker

Runs [agentgateway](https://agentgateway.dev) with Docker Compose: one proxy in front of MCP servers, agents (A2A) and
the Hindsight memory service.

- The role renders the whole configuration on every run. The gateway keeps no state of its own.
- The pinned image checks a new configuration before it replaces the live one.
- Every caller has its own key. An MCP server without an owner stops the run, unless it is listed as an exception with
  its reason.

## Requirements

- Docker with the Compose plugin, from the play.
- `tofu_data` on `localhost`: guest addresses and service ports.
- `ai_subdomain`: the domain of the services behind the gateway.
- The agent roster and its keys from the play: `ai_agents`, `ai_callers`, `ai_agent_owner` and
  `openbao_secrets_by_domain`.

## Usage

```yaml
- name: Configure the agent gateway
  hosts: agentgateway_group
  become: true
  roles:
    - jacobpevans.llm_router.agentgateway_docker
```

The defaults are in `defaults/main/`, one file per subject. `meta/argument_specs.yml` describes the inputs.

`agentgateway_docker_contact_clerks` exposes one `contact` tool at `/contact/<clerk>/` for each existing Hermes A2A
target or generated board clerk target. Each route uses the existing A2A caller allowlist. The tool takes `body.text`,
and each call sends a new message with that text only.
