# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""
Plugin signing and verification utilities.

- Uses ed25519 if 'nacl' is available; otherwise provides permissive fallbacks.
- Sign manifests (dict) and attach signature+pubkey fields.
- Verify signatures on manifests and hub-catalog entries.

Legacy development calls remain permissive; callers can require strict verification
per call or via AETHERRA_SIGNING_STRICT=1.
"""

from __future__ import annotations

# Standard library imports
import base64
import hashlib
import json
import logging
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

APP_DIR = Path(os.path.expanduser("~/.aetherra")).resolve()
REVOCATIONS_FILE = APP_DIR / "revocations.json"
TRANSPARENCY_LOG = APP_DIR / "signing_log.jsonl"


def _app_dir() -> Path:
    state_home = os.getenv("AETHERRA_STATE_DIR", "").strip()
    if state_home:
        return Path(state_home).expanduser().resolve()
    policy_home = os.getenv("AETHERRA_POLICY_HOME", "").strip()
    if policy_home:
        return Path(policy_home).expanduser().resolve().parent
    return APP_DIR


def _revocations_file() -> Path:
    return _app_dir() / "revocations.json"


def _transparency_log() -> Path:
    return _app_dir() / "signing_log.jsonl"


def _is_production_profile() -> bool:
    profile = (os.getenv("AETHERRA_PROFILE", "") or "").strip().lower()
    return profile in {"prod", "production"}


def _strict_signing_enabled() -> bool:
    if os.getenv("AETHERRA_PROD_UNSAFE_ALLOW", "0") == "1":
        return False
    return os.getenv("AETHERRA_SIGNING_STRICT", "0") == "1" or _is_production_profile()


STRICT = _strict_signing_enabled()

try:
    # PyNaCl optional (fast path)
    # Third party imports
    from nacl.exceptions import BadSignatureError  # type: ignore
    from nacl.signing import SigningKey, VerifyKey  # type: ignore

    NACL = True
except Exception:
    NACL = False
    SigningKey = None  # type: ignore
    VerifyKey = None  # type: ignore
    BadSignatureError = Exception  # type: ignore

# Secondary fallback: cryptography's Ed25519
CRYPTO = True
try:
    # Third party imports
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (  # type: ignore
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
    from cryptography.hazmat.primitives.serialization import (  # type: ignore
        Encoding,
        NoEncryption,
        PrivateFormat,
        PublicFormat,
    )
except Exception:  # pragma: no cover
    CRYPTO = False
    Ed25519PrivateKey = cast(Any, None)  # type: ignore
    Ed25519PublicKey = cast(Any, None)  # type: ignore
    Encoding = cast(Any, None)  # type: ignore
    NoEncryption = cast(Any, None)  # type: ignore
    PrivateFormat = cast(Any, None)  # type: ignore
    PublicFormat = cast(Any, None)  # type: ignore


def _manifest_bytes(manifest: dict) -> bytes:
    # Stable JSON canonicalization
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _public_key_bytes(value: str) -> bytes:
    key = base64.b64decode(value, validate=True)
    if len(key) != 32 or base64.b64encode(key).decode("ascii") != value:
        raise ValueError("noncanonical_public_key")
    return key


def _is_revoked(
    pubkey_b64: str | None, key_id: str | None = None, *, strict: bool = False
) -> bool:
    try:
        key = _public_key_bytes(pubkey_b64) if strict and pubkey_b64 else None
        revocations_file = _revocations_file()
        if revocations_file.exists():
            data = json.loads(revocations_file.read_text(encoding="utf-8"))
            if strict and (
                not isinstance(data, dict)
                or any(
                    not isinstance(data.get(name, []), list)
                    or any(not isinstance(value, str) for value in data.get(name, []))
                    for name in ("pubkeys", "key_ids")
                )
            ):
                return True
            revoked_keys = set(data.get("pubkeys", []))
            revoked_ids = set(data.get("key_ids", []))
            if strict and any(
                key == _public_key_bytes(value) for value in revoked_keys
            ):
                return True
            if pubkey_b64 and pubkey_b64 in revoked_keys:
                return True
            if key_id and key_id in revoked_ids:
                return True
    except Exception:
        return strict
    return False


def _append_transparency(entry: dict) -> None:
    try:
        app_dir = _app_dir()
        app_dir.mkdir(parents=True, exist_ok=True)
        with open(_transparency_log(), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")
    except Exception as exc:  # pragma: no cover
        logging.debug("plugin_signing.transparency_append_failed: %s", exc)


def compute_files_hash(paths: Iterable[str]) -> str:
    """Compute a deterministic SHA256 tree hash for a list of file paths."""
    h = hashlib.sha256()
    for p in sorted(paths):
        try:
            h.update(Path(p).read_bytes())
        except Exception:
            # include path marker to avoid silent omission
            h.update(("MISSING:" + p).encode("utf-8"))
    return h.hexdigest()


def generate_keypair(seed: bytes | None = None) -> tuple[str, str]:
    """Return (public_base64, secret_base64) for Ed25519.

    Uses PyNaCl when available; otherwise falls back to cryptography. If neither is
    available, returns a deterministic dev dummy keypair.
    """
    if NACL:
        sk = SigningKey(seed) if seed else SigningKey.generate()  # type: ignore[call-arg,attr-defined]
        pk = sk.verify_key
        return (
            base64.b64encode(bytes(pk)).decode(),
            base64.b64encode(bytes(sk)).decode(),
        )
    if CRYPTO:
        # cryptography doesn't support seeding directly; ignore seed in fallback
        sk = Ed25519PrivateKey.generate()
        pk = sk.public_key()
        pk_raw = pk.public_bytes(Encoding.Raw, PublicFormat.Raw)
        sk_raw = sk.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
        return base64.b64encode(pk_raw).decode(), base64.b64encode(sk_raw).decode()
    # Last-resort dev dummy keys (do not use in production)
    dummy = base64.b64encode(b"aetherra-dev-key").decode()
    return dummy, dummy


def sign_manifest(manifest: dict, secret_b64: str | None) -> dict:
    out = dict(manifest)
    if not secret_b64:
        out.setdefault("signature", None)
        out.setdefault("pubkey", None)
        return out
    msg = _manifest_bytes(manifest)
    try:
        if NACL:
            sk = SigningKey(base64.b64decode(secret_b64))  # type: ignore[call-arg]
            sig = sk.sign(msg).signature
            out["signature"] = base64.b64encode(sig).decode()
            out["pubkey"] = base64.b64encode(bytes(sk.verify_key)).decode()
            _append_transparency(
                {
                    "ts": __import__("time").time(),
                    "manifest_name": manifest.get("name"),
                    "version": manifest.get("version"),
                    "pubkey": out.get("pubkey"),
                    "signature": out.get("signature"),
                }
            )
            return out
        if CRYPTO:
            sk_raw = base64.b64decode(secret_b64)
            sk = Ed25519PrivateKey.from_private_bytes(sk_raw)
            sig = sk.sign(msg)
            out["signature"] = base64.b64encode(sig).decode()
            pk_raw = sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
            out["pubkey"] = base64.b64encode(pk_raw).decode()
            _append_transparency(
                {
                    "ts": __import__("time").time(),
                    "manifest_name": manifest.get("name"),
                    "version": manifest.get("version"),
                    "pubkey": out.get("pubkey"),
                    "signature": out.get("signature"),
                }
            )
            return out
    except Exception as exc:  # pragma: no cover - signature fallback
        logging.debug("plugin_signing.sign_manifest_failed: %s", exc)
    out.setdefault("signature", None)
    out.setdefault("pubkey", None)
    return out


def verify_plugin_signature(
    manifest: dict, *, strict: bool = False, base_dir: Path | None = None
) -> bool:
    """Verify manifest evidence; strict cannot be weakened by ambient dev settings.

    base_dir anchors optional code_files without changing the signed manifest.
    The caller still owns publisher approval and required content-binding policy.
    """
    sig = manifest.get("signature")
    pub = manifest.get("pubkey")
    strict = strict or _strict_signing_enabled()
    if not sig or not pub:
        return not strict  # allow if not strict
    # revocation check
    if _is_revoked(pub, manifest.get("key_id"), strict=strict):
        return False
    msg = _manifest_bytes(
        {k: v for k, v in manifest.items() if k not in ("signature", "pubkey")}
    )
    # Try PyNaCl, then cryptography
    if NACL:
        try:
            vk = VerifyKey(base64.b64decode(pub))  # type: ignore[call-arg]
            vk.verify(msg, base64.b64decode(sig))
            ok_v = True
        except BadSignatureError:
            ok_v = False
        except Exception:
            ok_v = False
    elif CRYPTO:
        try:
            vk = Ed25519PublicKey.from_public_bytes(base64.b64decode(pub))
            vk.verify(base64.b64decode(sig), msg)
            ok_v = True
        except Exception:
            ok_v = False
    else:
        # No crypto libs available: in strict mode, fail closed when a signature is present
        return not strict
    if not ok_v:
        return False
    # optional code hash verification when provided
    code_hash = manifest.get("code_hash")
    code_files = manifest.get("code_files")
    if code_hash and isinstance(code_hash, str) and isinstance(code_files, list):
        calculated = compute_files_hash(
            [str(base_dir / p) if base_dir is not None else str(p) for p in code_files]
        )
        if calculated != code_hash:
            return False
    return True


@dataclass(frozen=True)
class VerifiedPluginSource:
    """Single-file integrity receipt; publisher authorization remains with Guardian."""

    path: Path
    source: bytes
    source_sha256: str
    manifest_sha256: str


def read_verified_plugin_source(
    plugins_dir: Path, plugin_name: str
) -> VerifiedPluginSource:
    """Read data-only evidence before importing any plugin code.

    Match Self-Incorporation's single-file binding: the legacy aggregate hash
    cannot establish individual members of a multi-file artifact. The caller
    must execute these captured bytes, never reopen the path for execution.
    """
    if not isinstance(plugin_name, str) or not plugin_name.isidentifier():
        raise ValueError("plugin_name_invalid")
    root = plugins_dir.resolve()
    path = (root / f"{plugin_name}.py").resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("plugin_source_unavailable")
    candidates = [
        p for p in (root / "plugin.json", root / "manifest.json") if p.exists()
    ]
    if len(candidates) != 1:
        raise ValueError("plugin_manifest_unavailable")
    manifest_path = candidates[0].resolve()
    if not manifest_path.is_relative_to(root) or not manifest_path.is_file():
        raise ValueError("plugin_manifest_unavailable")
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    if not isinstance(manifest, dict) or manifest.get("name") != plugin_name:
        raise ValueError("plugin_manifest_invalid")
    if manifest.get("code_files") != [f"{plugin_name}.py"]:
        raise ValueError("plugin_code_binding_required")
    source = path.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if manifest.get("code_hash") != digest:
        raise ValueError("plugin_code_binding_invalid")
    if not verify_plugin_signature(manifest, strict=True, base_dir=root):
        raise ValueError("signature_verification_failed")
    return VerifiedPluginSource(
        path, source, digest, hashlib.sha256(manifest_bytes).hexdigest()
    )


def validate_plugin_signature(plugin_data: dict) -> dict:
    """Validate plugin signature structure for tests.

    Returns a result dict with minimal fields:
      {"name": str, "valid": bool, "reason": str | None}
    Always graceful on malformed input; never raises.
    """
    name = str(plugin_data.get("name", "")) if isinstance(plugin_data, dict) else ""
    manifest = plugin_data if isinstance(plugin_data, dict) else {}
    try:
        valid = verify_plugin_signature(manifest)
        return {
            "name": name,
            "valid": bool(valid),
            "reason": None if valid else "invalid_signature",
        }
    except Exception as e:  # pragma: no cover - defensive
        return {"name": name, "valid": False, "reason": str(e)}


__all__ = [
    "generate_keypair",
    "sign_manifest",
    "verify_plugin_signature",
    "validate_plugin_signature",
]
