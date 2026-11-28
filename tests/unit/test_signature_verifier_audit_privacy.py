"""Audit records retain verification outcomes without persisting subject paths."""

# Standard library imports
import hashlib
import json
import logging

# Third party imports
import pytest

# Aetherra imports
from Aetherra.aetherra_core.system.signature_verifier import SignatureVerifier


@pytest.mark.parametrize(
    "filename", ["private-client-secret.py", "private-é%2Fclient.py"]
)
@pytest.mark.parametrize(
    ("mode", "expected", "method"),
    [
        ("development_allowed", True, "path_based_trust"),
        ("development_denied", False, "path_based_trust"),
        ("manifest_match", True, "manifest"),
        ("manifest_mismatch", False, "manifest"),
        ("manifest_missing", False, "manifest"),
        ("no_authority", False, "unknown"),
    ],
)
def test_audit_redacts_paths_without_changing_decisions(
    tmp_path, caplog, filename, mode, expected, method
):
    subject = tmp_path / "private-owner" / filename
    subject.parent.mkdir()
    content = b"# synthetic-private-file-content\n"
    subject.write_bytes(content)
    audit = tmp_path / "audit.jsonl"
    verifier = SignatureVerifier(
        development_mode=mode.startswith("development"), audit_log_path=str(audit)
    )
    verifier.trusted_paths = (
        [subject.parent.as_posix()] if mode == "development_allowed" else []
    )
    if mode.startswith("manifest"):
        entry = (
            "another.py" if mode == "manifest_missing" else subject.resolve().as_posix()
        )
        verifier.manifest = {
            entry: (
                hashlib.sha256(content).hexdigest()
                if mode != "manifest_mismatch"
                else "0" * 64
            )
        }

    with caplog.at_level(logging.DEBUG):
        actual, info = verifier.verify(str(subject))

    assert actual is expected
    assert info.file_path == str(subject.resolve())  # The caller API is unchanged.
    assert info.method == method
    raw = audit.read_text(encoding="utf-8")
    record = json.loads(raw)
    assert record["file_path"] == "[redacted]"
    assert (
        record["file_path_hash"]
        == hashlib.sha256(str(subject.resolve()).encode("utf-8")).hexdigest()
    )
    assert record["is_valid"] is expected
    assert record["method"] == method
    assert record["reason"] == info.reason
    assert record["timestamp"]
    for private_value in (filename, "private-owner", content.decode().strip()):
        assert private_value not in raw + caplog.text


def test_audit_digest_correlates_without_exposing_duplicate_basenames(tmp_path):
    audit = tmp_path / "audit.jsonl"
    subjects = [tmp_path / parent / "private-secret.py" for parent in ("one", "two")]
    for subject in [subjects[0], subjects[0], subjects[1]]:
        # A new instance also demonstrates stable correlation across sessions.
        SignatureVerifier(audit_log_path=str(audit)).verify(str(subject))
    records = [json.loads(line) for line in audit.read_text().splitlines()]
    assert records[0]["file_path_hash"] == records[1]["file_path_hash"]
    assert records[0]["file_path_hash"] != records[2]["file_path_hash"]
    assert all(record["file_path"] == "[redacted]" for record in records)


@pytest.mark.parametrize("mode", ["development", "manifest", "unexpected"])
def test_verification_errors_do_not_log_subject_or_exception_text(
    tmp_path, monkeypatch, caplog, mode
):
    subject = tmp_path / "private-subject-secret.py"
    audit = tmp_path / "audit.jsonl"
    verifier = SignatureVerifier(
        development_mode=mode != "manifest", audit_log_path=str(audit)
    )
    if mode == "manifest":
        verifier.manifest = {str(subject): "0" * 64}
    if mode == "unexpected":

        def fail_with_private_details(_path):
            raise RuntimeError("private-exception-secret")

        monkeypatch.setattr(verifier, "_is_trusted_location", fail_with_private_details)

    with caplog.at_level(logging.DEBUG):
        actual, info = verifier.verify(str(subject))
    assert actual is False
    assert info.file_path == str(subject.resolve())
    assert json.loads(audit.read_text())["is_valid"] is False
    assert caplog.records  # The error remains observable, without exception text.
    assert subject.name not in caplog.text
    assert "private-exception-secret" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_unwritable_audit_does_not_expose_sink_path_or_change_decision(
    tmp_path, caplog
):
    audit = tmp_path / "private-audit-secret"
    audit.mkdir()  # Opening a directory as an appendable file fails on both OSes.
    verifier = SignatureVerifier(audit_log_path=str(audit))
    with caplog.at_level(logging.DEBUG):
        actual, _ = verifier.verify(str(tmp_path / "file.py"))
    assert actual is False
    assert "Failed to write audit log" in caplog.text
    assert audit.name not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_manifest_generation_error_does_not_relog_private_path(
    tmp_path, monkeypatch, caplog
):
    # Standard library imports
    import builtins

    subject = tmp_path / "private-manifest-subject.py"
    subject.write_bytes(b"# synthetic content\n")
    output = tmp_path / "manifest.json"
    real_open = builtins.open

    def unreadable_subject(file, *args, **kwargs):
        if str(file) == str(subject):
            raise PermissionError(13, "private-exception-secret", str(subject))
        return real_open(file, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", unreadable_subject)
    with caplog.at_level(logging.DEBUG):
        actual = SignatureVerifier().generate_manifest(str(tmp_path), str(output))
    assert actual is False
    assert not output.exists()
    assert "Failed to generate manifest" in caplog.text
    assert subject.name not in caplog.text
    assert "private-exception-secret" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)
