"""The released gateway, configured by the role, in front of a backend that picks a profile the way Hermes does."""

from __future__ import annotations

import hashlib
import http.client
import json
import platform
import re
import socket
import subprocess
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest
import yaml

HERE = Path(__file__).resolve().parent
GATEWAY_DEFAULTS = HERE.parents[1] / "roles/agentgateway_docker/defaults/main/00-gateway.yml"
RELEASES = "https://github.com/agentgateway/agentgateway/releases/download"
OWN, EVAL, UNROUTED = "youtrack-clerk", "youtrack-clerk-eval-medium", "zammad-ops"
VIKUNJA, ZAMMAD, READER, CHECK = "vikunja-clerk", "zammad-clerk", "web-reader", "homelab-check"
INBOX = "vikunja-clerk-inbox"
BOARD, OTHER_BOARD = "vikunja-clerk-other-agent", "vikunja-clerk-other-agent-two"
READER_CALLERS = ("hermes", "jarvis", "pepper", "donna", "hermes-private", "j-vizzy")
CALLERS = {"codex": "trusted", "agent-evals": "trusted", "other-agent": "trusted", "other-agent-two": "trusted",
           **dict.fromkeys(READER_CALLERS, "trusted"),
           "stranger": "untrusted"}
MESSAGE = {"message": {"role": "user", "messageId": "m", "parts": [{"kind": "text", "text": "hi"}]}}


class Backend(BaseHTTPRequestHandler):
    credentials = None

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        path = urlsplit(self.path).path
        by_path = [name for name in (OWN, EVAL, UNROUTED, VIKUNJA, ZAMMAD, READER, CHECK, INBOX, BOARD, OTHER_BOARD)
                   if path == f"/{name}" or path.startswith(f"/{name}/")]
        self.reply(by_path[0] if by_path else body.get("params", {}).get("tenant") or "main")

    def do_GET(self):
        self.reply("card")

    def reply(self, served):
        Backend.credentials = self.headers.get_all("Authorization")
        answer = {"jsonrpc": "2.0", "id": "1", "url": "http://backend/", "result": {"served": served}}
        data = json.dumps(answer).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def binary(pytestconfig):
    version = re.search(r"/agentgateway:(v[\d.]+)@", GATEWAY_DEFAULTS.read_text()).group(1)
    arch = "arm64" if platform.machine() in ("arm64", "aarch64") else "amd64"
    url = f"{RELEASES}/{version}/agentgateway-{platform.system().lower()}-{arch}"
    path = pytestconfig.cache.mkdir("agentgateway") / f"agentgateway-{version}"
    if not path.exists():
        data = urllib.request.urlopen(url, timeout=60).read()
        published = urllib.request.urlopen(f"{url}.sha256", timeout=60).read().decode().split()[0]
        assert hashlib.sha256(data).hexdigest() == published
        path.write_bytes(data)
        path.chmod(0o755)
    return path


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return tmp_path_factory.mktemp("gateway")


@pytest.fixture(scope="module")
def gateway(binary, folder):
    backend = ThreadingHTTPServer(("127.0.0.1", 0), Backend)
    threading.Thread(target=backend.serve_forever, daemon=True).start()
    rendered, data = folder / "rendered.yaml", folder / "data.json"
    data.write_text(json.dumps({
        "config_path": str(rendered),
        "ansible_managed": "test",
        "llm_router_hermes_homelab_check_key_enabled": True,
        "ai_subdomain": "example.test",
        "ai_agents": {"peer": {"trust_tier": "trusted", "a2a_url": f"http://127.0.0.1:{backend.server_port}/"}},
        "ai_agent_owner": {},
        "agent_callers_app_logins": [
            {"app": "vikunja", "agent": name, "consumer_class": "hermes"} for name in ("other-agent", "other-agent-two")],
        "agentgateway_docker_a2a_allowed_tier": "trusted",
        "bao_local_llm_secrets": {"QDRANT_API_KEY": "test"},
        "ai_orchestration_otel_endpoint": "http://127.0.0.1:9",
        "ai_callers": {name: {"trust_tier": tier} for name, tier in CALLERS.items()},
        "agentgateway_docker_roster_keys": {name: f"key-{name}" for name in CALLERS},
        "agentgateway_docker_hermes_a2a_token": "backend-token",
        "tofu_data": {
            "containers": {name: {"ip": "127.0.0.1"} for name in ("hermes-agent", "langgraph", "qdrant", "grafana")},
            "constants": {"service_ports": {
                "hermes_a2a": backend.server_port,
                **dict.fromkeys(("agentgateway_proxy", "agentgateway_admin", "agentgateway_metrics",
                                 "langgraph_api", "victoriametrics"), 9)}},
        },
    }))
    run = subprocess.run(
        ["ansible-playbook", "-c", "local", "-i", "localhost,", "-e", f"@{data}", str(HERE / "render_config.yml")],
        capture_output=True, text=True, timeout=120, check=False)
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-2000:]
    role_config = yaml.safe_load(rendered.read_text())
    listener = role_config["binds"][0]["listeners"][0]
    port = free_port()
    config = folder / "config.yaml"
    config.write_text(yaml.safe_dump({
        "config": {name: f"127.0.0.1:{free_port()}" for name in ("adminAddr", "statsAddr", "readinessAddr")},
        "frontendPolicies": role_config.get("frontendPolicies", {}),
        "binds": [{"port": port, "listeners": [
            {"routes": [route for route in listener["routes"] if "a2a" in route.get("policies", {})]}]}],
    }))
    log = (folder / "gateway.log").open("w+")
    process = subprocess.Popen([binary, "-f", config], stdout=log, stderr=subprocess.STDOUT)
    try:
        for attempt in range(100):
            with socket.socket() as sock:
                if sock.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        else:
            pytest.fail(Path(log.name).read_text()[-2000:])
        yield port
    finally:
        process.terminate()
        process.wait(10)
        backend.shutdown()


def ask(port, caller, path, body=None, method="POST"):
    """The profile that answered, or the gateway's status code."""
    data = body if isinstance(body, bytes) else json.dumps(rpc() if body is None else body).encode()
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=15)
    connection.putrequest(method, path)
    if caller:
        connection.putheader("Authorization", f"Bearer key-{caller}")
    connection.putheader("Content-Type", "application/json")
    connection.putheader("Content-Length", str(len(data)))
    connection.endheaders()
    try:
        connection.send(data)
    except OSError:
        pass  # The gateway may answer before it has read a large body.
    response = connection.getresponse()
    text = response.read()
    return json.loads(text)["result"]["served"] if response.status == 200 else response.status


def rpc(**params):
    return {"jsonrpc": "2.0", "id": "1", "method": "message/send", "params": {**MESSAGE, **params}}


@pytest.mark.parametrize(("caller", "path", "served"), [
    ("other-agent", "/a2a/hermes/", "main"),
    ("other-agent", "/a2a/hermes", "main"),
    ("other-agent", "/a2a/hermes/a2a/hermes", "main"),
    ("codex", f"/a2a/hermes/{OWN}/", OWN),
    ("codex", f"/a2a/hermes/{OWN}/a2a/hermes/{OWN}/", OWN),
    ("codex", f"/a2a/hermes/{OWN}", OWN),
    *((caller, f"/a2a/hermes/{profile}/", profile)
      for profile in (VIKUNJA, ZAMMAD)
      for caller, tier in CALLERS.items()
      if tier == "trusted"),
    ("stranger", f"/a2a/hermes/{VIKUNJA}/", 403),
    ("stranger", f"/a2a/hermes/{ZAMMAD}/", 403),
    (None, f"/a2a/hermes/{VIKUNJA}/", 401),
    (None, f"/a2a/hermes/{ZAMMAD}/", 401),
    *((caller, f"/a2a/hermes/{CHECK}/", CHECK if caller in ("hermes", "jarvis") else 403) for caller in CALLERS),
    (None, f"/a2a/hermes/{CHECK}/", 401),
    *((caller, f"/a2a/hermes/{READER}/", READER if caller in READER_CALLERS else 403) for caller in CALLERS),
    (None, f"/a2a/hermes/{READER}/", 401),
    *((caller, f"/a2a/hermes/{INBOX}/", INBOX if caller == "pepper" else 403) for caller in CALLERS),
    (None, f"/a2a/hermes/{INBOX}/", 401),
    ("agent-evals", f"/a2a/hermes/{EVAL}", EVAL),
    ("agent-evals", f"/a2a/hermes/{OWN}/", 403),
    ("other-agent", f"/a2a/hermes/{OWN}/", 403),
    ("other-agent", f"/a2a/hermes/{BOARD}", BOARD),
    ("other-agent", f"/a2a/hermes/{BOARD}/a2a/hermes/{BOARD}/", BOARD),
    ("other-agent-two", f"/a2a/hermes/{OTHER_BOARD}/", OTHER_BOARD),
    ("other-agent-two", f"/a2a/hermes/{BOARD}/", 403),
    ("other-agent", f"/a2a/hermes/{OTHER_BOARD}/", 403),
    ("codex", f"/a2a/hermes/{EVAL}/", 403),
    ("agent-evals", f"/a2a/hermes/{UNROUTED}/", 403),
    ("stranger", "/a2a/hermes/", 403),
    (None, f"/a2a/hermes/{OWN}/", 401),
])
def test_each_profile_answers_its_own_callers(gateway, caller, path, served):
    assert ask(gateway, caller, path) == served


@pytest.mark.parametrize(("caller", "path"), [
    ("codex", "/a2a/hermes/"), ("codex", f"/a2a/hermes/{OWN}/"), ("agent-evals", f"/a2a/hermes/{EVAL}/"),
    ("other-agent", f"/a2a/hermes/{BOARD}/")])
def test_the_agent_gets_the_token_of_the_caller(gateway, caller, path):
    ask(gateway, caller, path)
    assert Backend.credentials == [f"Bearer {hashlib.sha256(f'backend-token:{caller}'.encode()).hexdigest()}"]


@pytest.mark.parametrize(("caller", "status"), [("codex", 200), ("other-agent", 403)])
def test_the_log_names_the_caller(gateway, folder, caller, status):
    ask(gateway, caller, f"/a2a/hermes/{OWN}/?{caller}-log")
    for attempt in range(50):
        lines = [line for line in (folder / "gateway.log").read_text().splitlines() if f"{caller}-log" in line]
        if lines:
            break
        time.sleep(0.1)
    assert f"http.status={status}" in lines[0]
    assert f"caller={caller}" in lines[0].replace('"', "")


def test_the_configuration_holds_no_caller_key(gateway, folder):
    text = (folder / "rendered.yaml").read_text()
    assert not [caller for caller in CALLERS if f"key-{caller}" in text]


@pytest.mark.parametrize("path", [
    "/a2a/hermes/.well-known/agent-card.json", f"/a2a/hermes/{OWN}/.well-known/agent.json"])
def test_a_caller_reads_the_agent_card(gateway, path):
    assert ask(gateway, "codex", path, b"", "GET") == "card"


def with_tenant(old="", new=""):
    return lambda profile: json.dumps(rpc(tenant=profile)).replace(old, new, 1).encode()


ATTEMPTS = {
    "tenant": ("/a2a/hermes/", with_tenant()),
    "tenant-without-slash": ("/a2a/hermes", with_tenant()),
    "tenant-other-path": ("/a2a/hermes/x", with_tenant()),
    "tenant-card-path": ("/a2a/hermes/.well-known/agent.json", with_tenant()),
    "tenant-escaped": ("/a2a/hermes/", with_tenant('"tenant"', '"\\u0074enant"')),
    "tenant-second-params": ("/a2a/hermes/", with_tenant('"params"', '"params": {"message": {}}, "params"')),
    "tenant-large-body": ("/a2a/hermes/", with_tenant('"hi"', f'"{"x" * 3_000_000}"')),
    "tenant-nan": ("/a2a/hermes/", with_tenant('"id": "1"', '"id": NaN')),
    "tenant-own-path": (f"/a2a/hermes/{OWN}/", with_tenant()),
    "no-last-slash": ("/a2a/hermes/{profile}", None),
    "two-slashes": ("/a2a/hermes//{profile}/", None),
    "slash-host": ("/a2a/hermes//x/{profile}/", None),
    "one-segment": ("/a2a/hermes/x/{profile}/", None),
    "dot": ("/a2a/hermes/./{profile}/", None),
    "dot-dot": (f"/a2a/hermes/{OWN}/../{{profile}}/", None),
    "dot-dot-encoded": (f"/a2a/hermes/{OWN}/%2e%2e/{{profile}}/", None),
    "slash-encoded": ("/a2a/hermes%2f{profile}/", None),
    "letter-encoded": ("/a2a/hermes/{encoded}/", None),
    "upper-case": ("/a2a/hermes/{upper}/", None),
    "semicolon": ("/a2a/hermes/{profile};x/", None),
    "query": ("/a2a/hermes/{profile}?a=b", None),
    "fragment": ("/a2a/hermes/{profile}#a", None),
}


@pytest.mark.parametrize("profile", [EVAL, UNROUTED, READER, CHECK, INBOX, BOARD])
@pytest.mark.parametrize("attempt", ATTEMPTS)
def test_no_request_form_reaches_a_profile_of_other_callers(gateway, attempt, profile):
    path, body = ATTEMPTS[attempt]
    path = path.format(profile=profile, upper=profile.upper(), encoded=f"%{ord(profile[0]):x}{profile[1:]}")
    assert ask(gateway, "codex", path, body and body(profile)) != profile


@pytest.mark.parametrize("path", ["/a2a/hermes/", "/a2a/peer/"])
@pytest.mark.parametrize(("body", "served"), [
    (rpc(), "main"),
    ({**rpc(), "method": "SendStreamingMessage"}, "main"),
    ({**rpc(), "method": "tasks/list"}, 403),
    ({**rpc(), "method": "tasks/get"}, 403),
    ({**rpc(), "method": "tasks/pushNotificationConfig/set"}, 403),
    (rpc(tenant=OWN), 403),
])
def test_a_route_without_a_profile_only_takes_messages(gateway, path, body, served):
    assert ask(gateway, "codex", path, body) == served


def test_a_roster_agent_has_no_profile_path(gateway):
    assert ask(gateway, "codex", f"/a2a/peer/{OWN}/") == 403
