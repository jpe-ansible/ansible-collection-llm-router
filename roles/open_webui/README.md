# open_webui

Installs [Open WebUI](https://openwebui.com), the chat page in front of the router. It runs from a Python virtual
environment under systemd, without Docker, and expects a reverse proxy with HTTPS in front of it.

## What it does

- Creates the `open-webui` system user and installs `uv`, then Open WebUI into `/opt/open-webui/venv`.
- Runs it as `open-webui.service`, with its data in `/var/lib/open-webui`.
- Renders `/etc/open-webui.env`: the router's address and key, the public URL, secure cookies, websockets, document
  extraction through docling-serve, and OpenTelemetry export.
- Sets `ENABLE_PERSISTENT_CONFIG=false`, so the file wins on each start. Otherwise the first values stay in the
  database and later changes have no effect.
- Creates the admin account on the first start.

## Key variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `open_webui_port` | `tofu_data.constants.service_ports.open_webui_web` | Listen port |
| `open_webui_openai_api_base_url` | `https://llm.<PROXMOX_SUBDOMAIN>/v1` | The router |
| `open_webui_openai_api_key` | environment: `OPEN_WEBUI_OPENAI_API_KEY` | This app's router key |
| `open_webui_secret_key` | environment: `OPEN_WEBUI_SECRET_KEY`, 32 characters or more | Signs sessions; a new value ends them all |
| `open_webui_admin_email`, `open_webui_admin_password` | environment: `OPEN_WEBUI_ADMIN_EMAIL`, `OPEN_WEBUI_ADMIN_PASSWORD` | First admin account |
| `open_webui_hostname` | `chat.<PROXMOX_SUBDOMAIN>` | Public name |
| `open_webui_default_model` | `ai_default_model`, as the router names it | Default chat model |
| `open_webui_otel_endpoint` | `ai_orchestration_otel_endpoint` | Trace and metric collector |

## The default model follows OpenBao

`open-webui-brain-sync.timer` reads `active_model` from `ai/public/brain` every `open_webui_brain_sync_interval`
(5 minutes). When the value changed and the router serves that model with a known context size, it writes
`DEFAULT_MODELS` and restarts Open WebUI. When a read fails, the current model stays.

## Usage

Load the router's model registry first; the defaults read it.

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
```
