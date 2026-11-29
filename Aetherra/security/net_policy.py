# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""
Network policy helpers and safe HTTP wrappers.

Policy file (optional): ~/.aetherra/policy/net_policy.json
{
  "allow_domains": ["example.com", "api.aetherra.ai"],
  "deny_domains": ["malicious.test"]
}

Env:
- AETHERRA_NET_STRICT=1 → deny if domain not explicitly allowed.
- In production profile (AETHERRA_PROFILE=prod|production), strict is on by default
    and a default allowlist is assumed when no policy exists: ["localhost", "127.0.0.1", ".aetherra.dev"].
"""

from __future__ import annotations

# Standard library imports
import json
import logging
import math
import os
from collections.abc import Mapping
from pathlib import Path
from time import monotonic
from typing import Any
from urllib.parse import urldefrag, urljoin, urlparse

# Third party imports
import idna
import requests

# Aetherra imports
from Aetherra.guardian import GuardianStatus, IntentDeclaration, evaluate_intent

logger = logging.getLogger(__name__)

APP_DIR = Path(os.path.expanduser("~/.aetherra")).resolve()
POLICY_FILE = APP_DIR / "policy" / "net_policy.json"


def _policy_file() -> Path:
    """Resolve the network policy path at call time.

    Tests and isolated deployments can set AETHERRA_POLICY_HOME to avoid
    mutating the real user profile.
    """
    policy_home = os.getenv("AETHERRA_POLICY_HOME", "").strip()
    if policy_home:
        return Path(policy_home).expanduser().resolve() / "net_policy.json"
    return POLICY_FILE


def _is_production_profile() -> bool:
    profile = (os.getenv("AETHERRA_PROFILE", "") or "").strip().lower()
    return profile in {"prod", "production"}


def _strict_net_policy_enabled() -> bool:
    if os.getenv("AETHERRA_PROD_UNSAFE_ALLOW", "0") == "1":
        return False
    return os.getenv("AETHERRA_NET_STRICT", "0") == "1" or _is_production_profile()


def _load_policy(*, require_valid_policy: bool = False) -> dict[str, Any]:
    """Use optional defaults only for an absent policy, never invalid evidence."""
    try:
        path = _policy_file()
        if not require_valid_policy and not path.exists():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError
        for key in ("allow_domains", "deny_domains"):
            values = data.get(key, [])
            if not isinstance(values, list) or any(
                not isinstance(value, str) or not value.strip() for value in values
            ):
                raise ValueError
            data[key] = [_normalize_hostname(value.strip()) for value in values]
        return data
    except Exception:
        raise ValueError("network_policy_invalid") from None


def _normalize_hostname(host: str) -> str:
    # Match Requests' UTS-46 IDNA normalization, retaining policy suffix markers.
    prefix = "*." if host.startswith("*.") else ("." if host.startswith(".") else "")
    name = host[len(prefix) :]
    if not name.isascii():
        name = idna.encode(name, uts46=True).decode("ascii")
    return prefix + name.lower()


def _domain_of(url: str) -> str:
    try:
        return _normalize_hostname(urlparse(url).hostname or "")
    except (TypeError, ValueError):
        return ""


def _guardian_capability_for_requester(requester: str) -> str:
    if requester == "core:webhook_manager" or requester.endswith(":webhook_manager"):
        return "network:webhook"
    return "network:outbound"


def _guardian_allows_network(
    *,
    url: str,
    requester: str,
    method: str,
) -> bool:
    parsed = urlparse(url)
    domain = _domain_of(url)
    intent = IntentDeclaration(
        requester=requester or "unknown",
        subsystem="network",
        action="network.request",
        target=f"network:{domain or 'unknown'}",
        purpose=f"Perform outbound {method.upper()} request",
        capabilities=(_guardian_capability_for_requester(requester or "unknown"),),
        evidence=(f"network_domain:{domain or 'unknown'}",),
        reversible=False,
        metadata={
            "method": method.upper(),
            "scheme": parsed.scheme,
            "path_length": len(parsed.path or ""),
        },
    )
    decision = evaluate_intent(intent)
    return decision.status in {GuardianStatus.ALLOW, GuardianStatus.ALLOW_LIMITED}


def is_domain_allowed(
    url: str, requester: str, *, require_valid_policy: bool = False
) -> bool:
    dom = _domain_of(url)
    try:
        if not dom:
            raise ValueError
        pol = _load_policy(require_valid_policy=require_valid_policy)
    except (TypeError, ValueError):
        logger.warning("network_policy_invalid")
        return False
    allow = [v.strip().lower() for v in pol.get("allow_domains", [])]
    deny = {v.strip().lower() for v in pol.get("deny_domains", [])}
    # Default allowlist in production when none provided
    if not require_valid_policy and _is_production_profile() and not allow:
        allow = ["localhost", "127.0.0.1", ".aetherra.dev"]
    allow = set(allow)
    strict = require_valid_policy or _strict_net_policy_enabled()

    if dom in deny:
        logger.warning("network_domain_denied: %s", dom[:253])
        return False
    # Exact or wildcard/suffix allow matches (e.g., '*.example.com' or '.example.com')
    if dom in allow:
        return True
    for entry in allow:
        if entry.startswith("*.") and dom.endswith(entry[1:]):
            return True
        if entry.startswith(".") and dom.endswith(entry):
            return True
    if strict:
        logger.warning("network_domain_not_allowed: %s", dom[:253])
        return False
    logger.info("network_domain_default_allow: %s", dom[:253])
    return True


_REDIRECT_CODES = {301, 302, 303, 307, 308}
_MAX_REDIRECTS = 5
_PUBLIC_HEADERS = {
    "accept",
    "accept-encoding",
    "accept-language",
    "user-agent",
    "connection",
    "cache-control",
}


class _RequestDeniedError(ValueError):
    """Fixed local reason codes only, never request or transport error text."""


class _SingleHopSession(requests.Session):
    def resolve_redirects(self, *args, **kwargs):
        # Session.send prepares Response.next even with allow_redirects=False.
        # Suppress that implicit reconstruction: our loop owns every next request.
        return iter(())


def _origin(url: str) -> tuple[str, str, int]:
    if not isinstance(url, str) or any(
        ord(char) <= 32 or ord(char) == 127 for char in url
    ):
        raise _RequestDeniedError("network_url_invalid")
    parsed = urlparse(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port == 0
    ):
        raise _RequestDeniedError("network_url_invalid")
    return (
        parsed.scheme,
        parsed.hostname.lower(),
        parsed.port or (443 if parsed.scheme == "https" else 80),
    )


def _http_request(
    method: str,
    url: str,
    *,
    json_payload: dict[str, Any] | None,
    timeout: float,
    requester: str,
    headers: Mapping[str, str] | None,
) -> requests.Response | None:
    """Authorize each prepared send; retain hostname-policy, not IP-pinning, semantics."""
    response = None
    try:
        budget = float(timeout)
        if isinstance(timeout, bool) or not math.isfinite(budget) or budget <= 0:
            raise _RequestDeniedError("network_timeout_invalid")
        deadline = monotonic() + budget
        current_headers = requests.structures.CaseInsensitiveDict(headers or {})
        if "Host" in current_headers:
            raise _RequestDeniedError("network_host_override_denied")
        payload = json_payload
        history: list[requests.Response] = []
        visited: set[tuple[str, str]] = set()
        previous_origin = None
        private_chain = False
        with _SingleHopSession() as session:
            # Direct transport: no ambient proxy or .netrc authorization. Preserve
            # configured CA trust, with certificate verification always enabled.
            session.trust_env = False
            verify = (
                os.getenv("REQUESTS_CA_BUNDLE") or os.getenv("CURL_CA_BUNDLE") or True
            )
            while True:
                _origin(url)  # Reject userinfo/control characters before preparation.
                prepared = session.prepare_request(
                    requests.Request(
                        method,
                        urldefrag(url)[0],
                        headers=current_headers,
                        json=payload,
                    )
                )
                origin = _origin(prepared.url)
                private_chain = private_chain or (
                    prepared.body is not None
                    or bool(urlparse(prepared.url).query)
                    or bool(session.cookies)
                    or any(
                        key.lower() not in _PUBLIC_HEADERS for key in prepared.headers
                    )
                )
                if previous_origin is not None:
                    if previous_origin[0] == "https" and origin[0] == "http":
                        raise _RequestDeniedError("network_tls_downgrade_denied")
                    if origin != previous_origin and (private_chain or method != "GET"):
                        raise _RequestDeniedError("network_private_redirect_denied")
                identity = (method, prepared.url)
                if identity in visited:
                    raise _RequestDeniedError("network_redirect_loop")
                visited.add(identity)
                if not is_domain_allowed(prepared.url, requester):
                    raise _RequestDeniedError("network_domain_denied")
                if not _guardian_allows_network(
                    url=prepared.url, requester=requester, method=method
                ):
                    raise _RequestDeniedError("network_guardian_denied")
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise _RequestDeniedError("network_timeout_exhausted")
                response = session.send(
                    prepared,
                    allow_redirects=False,
                    stream=True,
                    timeout=remaining,
                    verify=verify,
                )
                # Own the response before consuming it so errors or interruption
                # during body reads still release the connection in finally.
                _ = response.content
                response.history = history.copy()
                if response.status_code not in _REDIRECT_CODES:
                    result, response = response, None
                    return result
                if len(history) >= _MAX_REDIRECTS:
                    raise _RequestDeniedError("network_redirect_limit")
                location = session.get_redirect_target(response)
                if not location or any(
                    ord(char) <= 32 or ord(char) == 127 for char in location
                ):
                    raise _RequestDeniedError("network_redirect_location_invalid")
                url = urljoin(prepared.url, location)
                if method == "POST" and response.status_code in {301, 302, 303}:
                    method = "GET"
                    payload = None
                    for key in ("Content-Type", "Content-Length", "Transfer-Encoding"):
                        current_headers.pop(key, None)
                # Rebuild cookies from the response-updated jar, like Requests:
                # an explicit first-request Cookie must not override rotation.
                current_headers.pop("Cookie", None)
                previous_origin = origin
                history.append(response)
                response.close()
                response = None
    except _RequestDeniedError as exc:
        logger.warning("%s", exc)
    except Exception:
        # Parsing, authorization and transport failures must not leak credentials,
        # full URLs or exception text, nor fall back to an ungoverned request.
        logger.warning("network_request_failed")
    finally:
        if response is not None:
            try:
                response.close()
            except Exception:
                logger.warning("network_response_cleanup_failed")
    return None


def http_post(
    url: str,
    json_payload: dict[str, Any],
    timeout: float = 10.0,
    requester: str = "unknown",
    headers: Mapping[str, str] | None = None,
) -> requests.Response | None:
    return _http_request(
        "POST",
        url,
        json_payload=json_payload,
        timeout=timeout,
        requester=requester,
        headers=headers,
    )


def http_get(
    url: str,
    timeout: float = 10.0,
    requester: str = "unknown",
    headers: Mapping[str, str] | None = None,
) -> requests.Response | None:
    return _http_request(
        "GET",
        url,
        json_payload=None,
        timeout=timeout,
        requester=requester,
        headers=headers,
    )
