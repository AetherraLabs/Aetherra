"""Collection must not silently opt tests into the optional Registry Daemon."""

# Standard library imports
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

# Third party imports
import pytest

ROOT = Path(__file__).resolve().parents[2]
PROBE = """
import importlib.util
import json
import os
import sys
from pathlib import Path

root = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("test_bootstrap", root / "tests/conftest.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)
# Collection imports the launcher before any autouse fixture can isolate it.
import aetherra_os_launcher
import aetherra_registry_client as client

assert os.environ.get("AETHERRA_REGISTRY_URL") == sys.argv[2], "collection enabled an unowned daemon"
calls = []
if not sys.argv[2]:
    def unexpected_request(*args, **kwargs):
        calls.append("unexpected HTTP request")
        raise AssertionError("unconfigured daemon must not receive traffic")
    client.requests.get = unexpected_request
result = client.http_get_status()
assert not calls, calls
print(json.dumps({"result": result}))
"""


def run_probe(tmp_path, registry_url, *, denied=False):
    environment = {
        name: value
        for name, value in os.environ.items()
        if name.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "COMSPEC"}
    }
    environment.update(
        PYTHONUTF8="1",
        PYTHONDONTWRITEBYTECODE="1",
        AETHERRA_SKIP_DOTENV="1",
        AETHERRA_STATE_DIR=str(tmp_path / "state"),
        AETHERRA_WORKSPACE_ROOT=str(tmp_path),
        AETHERRA_POLICY_HOME=str(tmp_path / "policy"),
        AETHERRA_GUARDIAN_MODE="enforcing",
        AETHERRA_REQUIRE_CAPABILITIES="1",
        AETHERRA_SIGNING_STRICT="1",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        NO_PROXY="127.0.0.1,localhost",
    )
    if registry_url is not None:
        environment["AETHERRA_REGISTRY_URL"] = registry_url
    if denied:
        environment["AETHERRA_PRINCIPAL"] = "unprivileged-registry-test"
    result = subprocess.run(
        [sys.executable, "-c", PROBE, str(ROOT), registry_url or ""],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=45,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return json.loads(result.stdout.splitlines()[-1])["result"]


@pytest.mark.parametrize("registry_url", [None, ""], ids=["unset", "explicit-empty"])
def test_collection_leaves_unconfigured_registry_offline(tmp_path, registry_url):
    assert run_probe(tmp_path, registry_url) is None
    assert not (tmp_path / ".aetherra/security/audit.jsonl").exists()


@pytest.mark.parametrize("denied", [False, True], ids=["allowed", "denied"])
def test_collection_preserves_explicit_registry_and_guardian(tmp_path, denied):
    paths = []
    payload = {"ok": True, "services": {"synthetic": {"status": "healthy"}}}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            body = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.05}
    )
    worker.start()
    try:
        result = run_probe(
            tmp_path, f"http://127.0.0.1:{server.server_port}", denied=denied
        )
        assert result == (None if denied else payload)
        assert paths == ([] if denied else ["/api/registry/status"])
        entries = [
            json.loads(line)
            for line in (tmp_path / ".aetherra/security/audit.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ]
        details = entries[-1]["details"]
        assert details["intent"]["action"] == "service_registry.daemon_status"
        if denied:
            assert details["decision"]["reason"] == "missing_capability"
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)
        assert not worker.is_alive(), "owned test registry did not stop"
