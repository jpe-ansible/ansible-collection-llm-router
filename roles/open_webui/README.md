# open_webui

Installs Open WebUI in a Python virtual environment and manages it with systemd.
The role configures an OpenAI-compatible API, the public HTTPS URL, document
extraction, telemetry, and the initial administrator account.

## Requirements

- Debian with systemd.
- An OpenAI-compatible API endpoint and a credential for it.
- The public host name used to reach Open WebUI through an HTTPS reverse proxy.
- A stable Open WebUI secret key and initial administrator credentials.
- A document extraction service URL.

The API URL, public host name, document extraction URL, and credentials have no
role defaults. Supply values from the inventory or a secret manager. Secrets
should be stored with the protections provided by your Ansible environment.

## Key variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `open_webui_openai_api_base_url` | Required | Base URL of the OpenAI-compatible API |
| `open_webui_openai_api_key` | Required | Credential for that API |
| `open_webui_hostname` | Required | Public host name for the HTTPS URL |
| `open_webui_default_model` | Required | Model name selected for new sessions |
| `open_webui_secret_key` | Required | Stable key used to sign sessions and encrypt data |
| `open_webui_docling_server_url` | Required | Document extraction service URL |
| `open_webui_admin_email` | Required | Initial administrator email |
| `open_webui_admin_password` | Required | Initial administrator password |
| `open_webui_port` | `8080` | Local service port |
| `open_webui_otel_endpoint` | `http://127.0.0.1:4318` | OTLP HTTP endpoint |
| `open_webui_brain_sync_enabled` | `false` | Opt in to periodic default model updates |

The role can use the router model registry to map model IDs to router aliases.
Load the registry before the role when the model map or document model
defaults need the registry values.

## Brain sync

Brain sync is disabled by default. To enable it, provide
`open_webui_brain_sync_cli_role`, `open_webui_brain_sync_bao_addr`,
`open_webui_brain_sync_bao_path`, `open_webui_brain_sync_bao_field`,
`open_webui_brain_sync_role_id`, and `open_webui_brain_sync_secret_id`. The CLI
role must install the `bao-approle` command. The role keeps credentials in a
root-owned environment file and updates the configured default only after the
model is confirmed by the API.

## Usage

```yaml
- name: Configure Open WebUI
  hosts: open_webui_group
  become: true
  pre_tasks:
    - name: Load the model registry
      ansible.builtin.include_role:
        name: jacobpevans.llm_router.llm_router
        tasks_from: registry.yml
        public: true
  roles:
    - jacobpevans.llm_router.open_webui
  vars:
    open_webui_openai_api_base_url: https://router.example.invalid/v1
    open_webui_openai_api_key: "{{ open_webui_api_key }}"
    open_webui_hostname: chat.example.invalid
    open_webui_default_model: example-model
    open_webui_secret_key: "{{ open_webui_secret_key_value }}"
    open_webui_docling_server_url: https://documents.example.invalid
    open_webui_admin_email: admin@example.invalid
    open_webui_admin_password: "{{ open_webui_admin_password_value }}"
```
