# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""
Script signing utilities for .aether source files.

Design goals:
- Simple, offline-friendly signing using HMAC-SHA256 with a workspace-local secret
- Embed signature as a first-line comment `# @signature: <hex>` to keep files portable
- Optional strict verification controlled by AETHERRA_SCRIPT_VERIFY_STRICT=1

For higher-assurance signing (ed25519), extend this module to use PyNaCl similarly
to plugin signing, but keep HMAC as a default path to avoid mandatory deps.
"""

from __future__ import annotations

# Standard library imports
import hashlib
import hmac
import os

# typing.Tuple no longer needed after migration to built-in tuple[]

try:
    # Preferred: use the API key store if available
    # Aetherra imports
    from Aetherra.security.api_keys import get_key  # type: ignore
except Exception:  # pragma: no cover - optional import
    get_key = None  # type: ignore

SIGNATURE_MARKER = "# @signature:"
DEFAULT_KEY_NAME = "aether_script_signing_secret"


def _is_production_profile() -> bool:
    profile = (os.getenv("AETHERRA_PROFILE", "") or "").strip().lower()
    return profile in {"prod", "production"}


def _strict_signature_verification_enabled() -> bool:
    if os.getenv("AETHERRA_PROD_UNSAFE_ALLOW", "0") == "1":
        return False
    return (
        os.getenv("AETHERRA_SCRIPT_VERIFY_STRICT", "0") == "1"
        or _is_production_profile()
    )


def _get_secret_bytes(*, require_configured: bool = False) -> bytes:
    if get_key:
        key = get_key(DEFAULT_KEY_NAME)
        if key and (not require_configured or key != "aetherra-dev-signing-secret"):
            return key.encode("utf-8")
    if require_configured:
        raise ValueError("configured signing key unavailable")
    # Fallback dev secret. Replace in production via api_keys store.
    return b"aetherra-dev-signing-secret"


def _compute_signature(payload: bytes, *, require_configured: bool = False) -> str:
    secret = _get_secret_bytes(require_configured=require_configured)
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


def _split_header_and_body(script_content: str) -> tuple[str, str]:
    """
    Split header and body without normalizing newlines.

    If the first line starts with the signature marker, return that full line
    (sans trailing CR/LF) as header and the remainder of the text exactly as
    found on disk as body. This preserves CRLF vs LF so signatures computed
    over the body remain stable across platforms.
    """
    if script_content.startswith(SIGNATURE_MARKER):
        # Find the first newline position (handles both LF and CRLF by using \n)
        nl = script_content.find("\n")
        if nl == -1:
            # Single-line file with just header
            line = script_content.rstrip("\r\n")
            return line, ""
        # Header line without trailing CR/LF; body is everything after the first \n
        header_line = script_content[:nl].rstrip("\r\n")
        body = script_content[nl + 1 :]
        return header_line, body
    return "", script_content


def embed_signature(script_content: str) -> str:
    header, body = _split_header_and_body(script_content)
    body_bytes = body.encode("utf-8")
    sig = _compute_signature(body_bytes)
    signed_header = f"{SIGNATURE_MARKER} {sig}"
    return f"{signed_header}\n{body}"


def verify_embedded_signature(
    script_content: str, *, require_configured_secret: bool = False
) -> tuple[bool, str]:
    """Verify exact source; optionally reject the historical development secret."""
    header, body = _split_header_and_body(script_content)
    if not header:
        if _strict_signature_verification_enabled():
            return False, "missing signature header"
        return False, "missing signature header"
    try:
        _, provided = header.split(":", 1)
        provided = provided.strip()
    except ValueError:
        return False, "invalid signature header format"
    try:
        expected = _compute_signature(
            body.encode("utf-8"), require_configured=require_configured_secret
        )
    except Exception:
        return False, "configured signing key unavailable"
    if hmac.compare_digest(provided, expected):
        return True, "ok"
    return False, "signature mismatch"
