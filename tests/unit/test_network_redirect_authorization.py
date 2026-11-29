"""Real loopback regressions for the governed Requests boundary (AUD-A01)."""

# Standard library imports
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

# Third party imports
import pytest
import requests

# Aetherra imports
from Aetherra.guardian import ContainmentAction, IntentDeclaration
from Aetherra.guardian.containment import record_containment
from Aetherra.security import net_policy


@pytest.fixture(autouse=True)
def policy(tmp_path, monkeypatch):
    root = tmp_path / "policy"
    root.mkdir()
    for key, value in {
        "AETHERRA_PROFILE": "test",
        "AETHERRA_NET_STRICT": "1",
        "AETHERRA_REQUIRE_CAPABILITIES": "1",
        "AETHERRA_GUARDIAN_ENABLED": "1",
        "AETHERRA_GUARDIAN_MODE": "enforcing",
        "AETHERRA_POLICY_HOME": str(root),
        "AETHERRA_GUARDIAN_POLICY_HOME": str(root),
        "AETHERRA_GUARDIAN_STATE_DIR": str(tmp_path / "guardian"),
        "AETHERRA_WORKSPACE_ROOT": str(tmp_path),
        "NO_PROXY": "*",
    }.items():
        monkeypatch.setenv(key, value)
    for key in (
        "AETHERRA_PROD_UNSAFE_ALLOW",
        "AETHERRA_GUARDIAN_POLICY",
        "AETHERRA_FEDERATION_TOKEN",
        "AETHERRA_HUB_CONTROL_TOKEN",
        "REQUESTS_CA_BUNDLE",
        "CURL_CA_BUNDLE",
    ):
        monkeypatch.delenv(key, raising=False)
    grants = {
        name: [cap]
        for name, cap in [
            ("redirect:test", "network:outbound"),
            ("core:webhook_manager", "network:webhook"),
            ("hub:federation:sync", "network:outbound"),
            ("hub:federation:announce", "network:outbound"),
        ]
    }
    (root / "capabilities.json").write_text(json.dumps({"allow": grants}))
    (root / "policy.json").write_text(json.dumps({"default": "allow"}))
    (root / "net_policy.json").write_text(
        json.dumps(
            {
                "allow_domains": [
                    "localhost",
                    "127.0.0.1",
                    "allowed.test",
                    "other.test",
                ],
                "deny_domains": [],
            }
        )
    )
    return root


@pytest.fixture
def serve():
    owned = []

    def create(routes):
        hits = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                hits.append((self.command, self.path, body, dict(self.headers)))
                status, headers, data = routes(self.path)
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key, value)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_POST = do_GET  # noqa: N815 - BaseHTTPRequestHandler method name

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(
            target=lambda: server.serve_forever(poll_interval=0.01), daemon=True
        )
        worker.start()
        owned.append((server, worker))
        return SimpleNamespace(
            url=f"http://localhost:{server.server_port}",
            other=f"http://127.0.0.1:{server.server_port}",
            hits=hits,
        )

    yield create
    for server, worker in reversed(owned):
        server.shutdown()
        server.server_close()
        worker.join(2)
        assert not worker.is_alive()


def send(method, url, **kwargs):
    if method == "POST":
        return net_policy.http_post(
            url, {"secret": "body-secret"}, requester="redirect:test", **kwargs
        )
    return net_policy.http_get(url, requester="redirect:test", **kwargs)


def audit_intents(tmp_path, requester="redirect:test"):
    records = [
        json.loads(line)
        for line in (tmp_path / ".aetherra/security/audit.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    return [
        row["details"]["intent"]
        for row in records
        if row.get("event_type") == "guardian_decision"
        and row["details"]["intent"]["requester"] == requester
    ]


@pytest.mark.parametrize(("method", "status"), [("GET", 302), ("POST", 307)])
def test_denied_redirect_never_reaches_destination(policy, serve, method, status):
    target = serve(lambda _: (200, {}, b"denied"))
    origin = serve(lambda _: (status, {"Location": target.other + "/denied"}, b""))
    (policy / "net_policy.json").write_text(
        json.dumps({"allow_domains": ["localhost"], "deny_domains": ["127.0.0.1"]})
    )
    assert send(method, origin.url + "/start") is None
    assert len(origin.hits) == 1
    assert target.hits == []


@pytest.mark.parametrize(
    ("status", "want"),
    [(301, "GET"), (302, "GET"), (303, "GET"), (307, "POST"), (308, "POST")],
)
def test_same_origin_post_redirect_preserves_method_body_and_audit(
    policy, serve, tmp_path, status, want
):
    def route(path):
        if path == "/start":
            # A shared ledger can contain a real decision for another requester
            # between this request's two hops (observed in the full suite).
            assert net_policy._guardian_allows_network(
                url="http://localhost/background",
                requester="hub:federation:sync",
                method="GET",
            )
            return status, {"Location": "/done"}, b""
        return 200, {}, b"ok"

    server = serve(route)
    response = send("POST", server.url + "/start")
    assert response is not None
    assert response.status_code == 200
    assert response.content == b"ok"
    assert [r.status_code for r in response.history] == [status]
    assert [h[0] for h in server.hits] == ["POST", want]
    if want == "GET":
        assert server.hits[-1][2] == b""
        assert (
            not {"Content-Type", "Content-Length", "Transfer-Encoding"}
            & server.hits[-1][3].keys()
        )
    else:
        assert json.loads(server.hits[-1][2]) == {"secret": "body-secret"}
    intents = audit_intents(tmp_path)
    assert audit_intents(tmp_path, requester="hub:federation:sync")
    assert [i["metadata"]["method"] for i in intents] == ["POST", want]
    assert all(i["target"] == "network:localhost" for i in intents)


@pytest.mark.parametrize("kind", ["relative", "scheme_relative", "absolute"])
def test_allowed_public_get_redirects_work(serve, kind):
    target = serve(lambda _: (200, {}, b"ok"))
    if kind == "relative":
        origin = serve(
            lambda path: (
                (302, {"Location": "../done"}, b"")
                if path == "/nested/start"
                else (200, {}, b"ok")
            )
        )
        url = origin.url + "/nested/start"
    else:
        location = target.other + "/done"
        if kind == "scheme_relative":
            location = location.removeprefix("http:")
        origin = serve(lambda _: (302, {"Location": location}, b""))
        url = origin.url + "/start"
    response = send("GET", url)
    assert response is not None
    assert response.content == b"ok"
    assert len(response.history) == 1


@pytest.mark.parametrize(
    "headers",
    [
        {"Authorization": "Bearer header-secret"},
        {"Cookie": "private=header-secret"},
        {"Proxy-Authorization": "header-secret"},
        {"X-Api-Key": "header-secret"},
        {"X-Custom": "header-secret"},
    ],
)
def test_private_headers_cannot_cross_origins(serve, headers):
    target = serve(lambda _: (200, {}, b"ok"))
    origin = serve(lambda _: (302, {"Location": target.other + "/done"}, b""))
    assert send("GET", origin.url + "/start", headers=headers) is None
    assert target.hits == []


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_private_body_cannot_cross_origins_even_after_get_conversion(serve, status):
    target = serve(lambda _: (200, {}, b"ok"))
    origin = serve(lambda _: (status, {"Location": target.other + "/done"}, b""))
    assert send("POST", origin.url + "/start") is None
    assert target.hits == []


@pytest.mark.parametrize("private", ["query", "response_cookie"])
def test_private_query_or_received_cookie_cannot_cross_origins(serve, private):
    target = serve(lambda _: (200, {}, b"ok"))
    headers = {"Location": target.other + "/done"}
    if private == "response_cookie":
        headers["Set-Cookie"] = "private=secret; Path=/"
    origin = serve(lambda _: (302, headers, b""))
    assert (
        send("GET", origin.url + ("/?token=secret" if private == "query" else "/"))
        is None
    )
    assert target.hits == []


@pytest.mark.parametrize(
    "failure", ["policy", "guardian", "containment", "malformed", "capability"]
)
def test_later_hop_rechecks_current_authority(policy, serve, failure):
    def routes(path):
        if path == "/start":
            if failure == "policy":
                (policy / "net_policy.json").write_text(
                    json.dumps({"deny_domains": ["localhost"]})
                )
            elif failure == "guardian":
                (policy / "policy.json").write_text(json.dumps({"default": "deny"}))
            elif failure == "malformed":
                (policy / "net_policy.json").write_text("{invalid")
            elif failure == "capability":
                (policy / "capabilities.json").write_text(json.dumps({"allow": {}}))
            else:
                record_containment(
                    IntentDeclaration(
                        requester="redirect:test",
                        subsystem="network",
                        action="network.request",
                        target="network:localhost",
                        purpose="test",
                        capabilities=("network:outbound",),
                    ),
                    ContainmentAction.BLOCK_ACTION,
                    reason="test",
                )
            return 302, {"Location": "/denied"}, b""
        return 200, {}, b"denied"

    server = serve(routes)
    assert send("GET", server.url + "/start") is None
    assert [h[1] for h in server.hits] == ["/start"]


@pytest.mark.parametrize(
    "location",
    [
        None,
        "",
        "ftp://localhost/file",
        "http://localhost:0/",
        "http://localhost:99999/",
        "http://[broken/",
        "http://user:password@localhost/private",
    ],
)
def test_invalid_redirect_is_failure_without_second_request(serve, location):
    server = serve(
        lambda _: (302, {} if location is None else {"Location": location}, b"")
    )
    assert send("GET", server.url + "/start") is None
    assert len(server.hits) == 1


def test_initial_userinfo_and_host_override_never_send(serve):
    server = serve(lambda _: (200, {}, b"ok"))
    assert (
        send("GET", server.url.replace("http://", "http://localhost:password@")) is None
    )
    assert send("GET", server.url, headers={"Host": "other.test"}) is None
    assert server.hits == []


def test_loop_and_changing_path_chain_are_bounded(serve):
    loop = serve(lambda _: (302, {"Location": "/again"}, b""))
    assert send("GET", loop.url + "/again") is None
    assert len(loop.hits) <= 6
    chain = serve(lambda path: (302, {"Location": "/" + str(int(path[1:]) + 1)}, b""))
    assert send("GET", chain.url + "/0", timeout=30) is None
    assert len(chain.hits) == 6


def test_same_origin_cookies_and_headers_survive(serve):
    server = serve(
        lambda path: (
            (302, {"Location": "/done", "Set-Cookie": "synthetic=ok; Path=/"}, b"")
            if path == "/start"
            else (200, {}, b"ok")
        )
    )
    response = send(
        "GET", server.other + "/start", headers={"Authorization": "Bearer synthetic"}
    )
    assert response is not None
    assert server.hits[-1][3]["Authorization"] == "Bearer synthetic"
    assert server.hits[-1][3]["Cookie"] == "synthetic=ok"


def test_failures_omit_query_headers_body_and_raw_exception(
    policy, monkeypatch, caplog, tmp_path
):
    def failed_send(*args, **kwargs):
        raise requests.ConnectionError(
            "raw-private-error https://localhost/?token=query-secret"
        )

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", failed_send)
    assert (
        send(
            "POST",
            "http://localhost/?token=query-secret",
            headers={"Authorization": "Bearer header-secret"},
        )
        is None
    )
    records = (tmp_path / ".aetherra/security/audit.jsonl").read_text()
    for secret in ("query-secret", "body-secret", "header-secret", "raw-private-error"):
        assert secret not in caplog.text + records


@pytest.mark.parametrize("consumer", ["webhook", "federation_get", "federation_post"])
def test_real_consumers_cannot_follow_denied_redirects(
    policy, serve, monkeypatch, consumer
):
    (policy / "net_policy.json").write_text(
        json.dumps({"allow_domains": ["localhost"], "deny_domains": ["127.0.0.1"]})
    )
    target = serve(lambda _: (200, {}, b'{"plugins":[]}'))
    origin = serve(lambda _: (307, {"Location": target.other + "/done"}, b""))
    if consumer == "webhook":
        # Aetherra imports
        from Aetherra.core import webhook_manager

        monkeypatch.setattr(webhook_manager, "get_kernel", lambda: None)
        manager = webhook_manager.WebhookManager()
        manager.register_webhook("synthetic", origin.url + "/start")
        manager.trigger_webhook("synthetic", {"synthetic": True})
    else:
        # Aetherra imports
        from Aetherra.hub.federation import FederationManager

        manager = FederationManager(self_url="http://self:3001", peers=[origin.url])
        if consumer == "federation_get":
            manager.sync_once()
        else:
            manager.announce_once()
        assert not manager.list_peers()[0]["healthy"]
    assert len(origin.hits) == 1
    assert target.hits == []


@pytest.fixture
def transport(monkeypatch):
    """Replace only socket/TLS transport; policy, Guardian and Requests stay real."""
    sent, responses = [], []

    def install(route):
        def adapter_send(_adapter, request, **kwargs):
            sent.append((request, kwargs))
            status, headers = route(request)
            response = requests.Response()
            response.status_code = status
            response.headers.update(headers)
            response.url = request.url
            response.request = request
            response._content = b"ok"
            response._content_consumed = True
            response.closed = False

            def close():
                response.closed = True

            response.close = close
            responses.append(response)
            return response

        monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", adapter_send)
        return sent, responses

    return install


def test_https_downgrade_is_denied_and_intermediate_is_closed(transport):
    sent, responses = transport(
        lambda request: (
            (302, {"Location": "http://allowed.test/end"})
            if request.url.startswith("https:")
            else (200, {})
        )
    )
    assert send("GET", "https://allowed.test/start") is None
    assert len(sent) == 1
    assert sent[0][1]["verify"] is True
    assert responses[0].closed


def test_guardian_approval_required_on_changed_target_is_not_reused(
    policy, monkeypatch, transport, tmp_path
):
    monkeypatch.setenv("AETHERRA_PROFILE", "prod")
    (policy / "net_policy.json").write_text(
        json.dumps({"allow_domains": ["allowed.test", "kernel.test"]})
    )
    sent, responses = transport(
        lambda request: (
            (302, {"Location": "https://kernel.test/end"})
            if "allowed.test" in request.url
            else (200, {})
        )
    )
    assert send("GET", "https://allowed.test/start") is None
    assert len(sent) == 1
    assert responses[0].closed
    # Aetherra imports
    from Aetherra.guardian.approval import list_approval_statuses

    approvals = list_approval_statuses()
    assert len(approvals) == 1
    assert approvals[0]["intent"]["target"] == "network:kernel.test"


def test_missing_authority_dependency_does_not_send_next_hop(monkeypatch, transport):
    actual = net_policy.evaluate_intent

    def evaluate(intent):
        if intent.metadata["path_length"] == len("/second"):
            raise ImportError("synthetic-unavailable")
        return actual(intent)

    monkeypatch.setattr(net_policy, "evaluate_intent", evaluate)
    sent, responses = transport(
        lambda request: (
            (302, {"Location": "/second"})
            if request.url.endswith("/first")
            else (200, {})
        )
    )
    assert send("GET", "https://allowed.test/first") is None
    assert len(sent) == 1
    assert responses[0].closed


def test_timeout_budget_is_not_reset_for_redirects(monkeypatch, transport):
    now = [0.0]
    monkeypatch.setattr(net_policy, "monotonic", lambda: now[0], raising=False)

    def route(request):
        now[0] += 2.0
        return (
            (302, {"Location": "/next"})
            if request.url.endswith("/start")
            else (200, {})
        )

    sent, _ = transport(route)
    assert send("GET", "https://allowed.test/start", timeout=10) is not None
    assert [kwargs["timeout"] for _, kwargs in sent] == [10, 8]


def test_exhausted_budget_closes_response_without_another_send(monkeypatch, transport):
    now = [0.0]
    monkeypatch.setattr(net_policy, "monotonic", lambda: now[0], raising=False)

    def route(_request):
        now[0] += 11.0
        return 302, {"Location": "/next"}

    sent, responses = transport(route)
    assert send("GET", "https://allowed.test/start", timeout=10) is None
    assert len(sent) == 1
    assert responses[0].closed


@pytest.mark.parametrize("timeout", [0, -1, float("nan"), float("inf"), True])
def test_invalid_timeout_sends_nothing(transport, timeout):
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "https://allowed.test/", timeout=timeout) is None
    assert sent == []


def test_present_malformed_policy_denies_even_production_default(
    policy, monkeypatch, transport, caplog
):
    monkeypatch.setenv("AETHERRA_PROFILE", "prod")
    (policy / "net_policy.json").write_text("not-json-policy-secret")
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "http://localhost/") is None
    assert not sent
    assert "policy-secret" not in caplog.text


def test_url_normalization_matches_policy_and_guardian(transport, tmp_path):
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "HTTPS://ALLOWED.TEST:443/public") is not None
    assert sent[0][0].url == "https://allowed.test:443/public"
    assert net_policy._guardian_allows_network(
        url="http://localhost/background", requester="hub:federation:sync", method="GET"
    )
    intents = audit_intents(tmp_path)
    assert audit_intents(tmp_path, requester="hub:federation:sync")
    assert len(intents) == 1
    assert intents[0]["target"] == "network:allowed.test"


def test_netrc_credentials_are_not_added_to_requests(tmp_path, monkeypatch, serve):
    netrc = tmp_path / "synthetic.netrc"
    netrc.write_text("machine localhost login synthetic password ambient-secret\n")
    monkeypatch.setenv("NETRC", str(netrc))
    server = serve(lambda _: (200, {}, b"ok"))
    assert send("GET", server.url) is not None
    assert "Authorization" not in server.hits[0][3]


def test_ambient_proxy_does_not_gain_request_authority(monkeypatch, serve):
    proxy = serve(lambda _: (200, {}, b"proxy"))
    destination = serve(lambda _: (200, {}, b"direct"))
    monkeypatch.setenv("HTTP_PROXY", proxy.other)
    monkeypatch.setenv("http_proxy", proxy.other)
    monkeypatch.setenv("NO_PROXY", "")
    monkeypatch.setenv("no_proxy", "")
    response = send("GET", destination.other)
    assert response is not None
    assert response.content == b"direct"
    assert len(destination.hits) == 1
    assert proxy.hits == []


@pytest.mark.parametrize("phase", ["body", "location"])
@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt])
def test_interrupted_response_processing_closes_owned_response(
    monkeypatch, phase, error
):
    closed = []
    response = requests.Response()
    response.status_code = 302
    response.headers["Location"] = "/next"

    def fail(*args, **kwargs):
        raise error("private-transport-error")

    response.raw = SimpleNamespace(stream=fail, close=lambda: None)
    actual_close = response.close

    def close():
        closed.append(True)
        actual_close()

    response.close = close
    if phase == "location":
        response._content = b""
        response._content_consumed = True
        monkeypatch.setattr(requests.Session, "get_redirect_target", fail)
    monkeypatch.setattr(
        requests.adapters.HTTPAdapter, "send", lambda *a, **kw: response
    )
    if error is KeyboardInterrupt:
        with pytest.raises(KeyboardInterrupt):
            send("GET", "https://allowed.test/start")
    else:
        assert send("GET", "https://allowed.test/start") is None
    assert closed == [True]


def test_response_cleanup_failure_does_not_escape_or_leak(monkeypatch, caplog):
    response = requests.Response()
    response.status_code = 302  # missing Location is denied
    response._content = b""
    response._content_consumed = True

    def close():
        raise OSError("private-close-error")

    response.close = close
    monkeypatch.setattr(
        requests.adapters.HTTPAdapter, "send", lambda *a, **kw: response
    )
    assert send("GET", "https://allowed.test/start") is None
    assert "private-close-error" not in caplog.text


@pytest.mark.parametrize("variable", ["REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"])
def test_explicit_ca_bundle_is_retained_without_ambient_authority(
    monkeypatch, transport, variable
):
    monkeypatch.setenv(variable, "synthetic-ca-bundle.pem")
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "https://allowed.test/") is not None
    assert sent[0][1]["verify"] == "synthetic-ca-bundle.pem"
    assert sent[0][1]["proxies"] == {}


@pytest.mark.parametrize("rotated", [True, False])
def test_same_origin_explicit_cookie_does_not_override_response_cookie(serve, rotated):
    def route(path):
        headers = {"Location": "/end"}
        if rotated:
            headers["Set-Cookie"] = "session=rotated; Path=/"
        return (302, headers, b"") if path == "/start" else (200, {}, b"ok")

    server = serve(route)
    assert (
        send("GET", server.other + "/start", headers={"Cookie": "session=old"})
        is not None
    )
    assert server.hits[0][3]["Cookie"] == "session=old"
    assert server.hits[1][3].get("Cookie") == ("session=rotated" if rotated else None)


@pytest.mark.parametrize("url_host", ["täst.de", "xn--tst-qla.de"])
def test_unicode_policy_deny_matches_prepared_idna_host(
    policy, monkeypatch, transport, url_host
):
    monkeypatch.setenv("AETHERRA_NET_STRICT", "0")
    (policy / "net_policy.json").write_text(
        json.dumps({"deny_domains": ["täst.de"]}), encoding="utf-8"
    )
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "https://" + url_host + "/") is None
    assert sent == []


@pytest.mark.parametrize(
    ("entry", "host"),
    [("täst.de", "täst.de"), ("*.täst.de", "sub.täst.de"), (".täst.de", "sub.täst.de")],
)
def test_unicode_policy_allow_uses_transport_normalization(
    policy, transport, entry, host
):
    (policy / "net_policy.json").write_text(
        json.dumps({"allow_domains": [entry]}), encoding="utf-8"
    )
    sent, _ = transport(lambda _: (200, {}))
    assert send("GET", "https://" + host + "/") is not None
    assert "xn--tst-qla.de" in sent[0][0].url
