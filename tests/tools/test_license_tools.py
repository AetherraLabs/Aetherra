# Standard library imports
import json
import os
import runpy
import sys


def test_apply_overrides_only_changes_unknown(tmp_path):
    mod = runpy.run_path("tools/license_report.py")
    apply_overrides = mod["apply_overrides"]
    rows = [
        {"name": "PkgA", "version": "1", "license": "UNKNOWN"},
        {"name": "PkgB", "version": "1", "license": "MIT"},
    ]
    overrides = {"PkgA": "Apache-2.0", "PkgB": "GPL-3.0"}
    changed = apply_overrides(rows, overrides)
    assert changed == 1
    assert rows[0]["license"] == "Apache-2.0"
    assert rows[1]["license"] == "MIT"


def test_enforce_trend_and_absmax(tmp_path):
    env = os.environ
    report = tmp_path / "licenses_report.json"
    history = tmp_path / "hist.json"
    report.write_text(json.dumps([{"name": "x", "license": "UNKNOWN", "version": "0"}]))
    history.write_text(json.dumps([{"ts": 0, "unknown": 0}]))
    env["LICENSE_REPORT_JSON"] = str(report)
    env["LICENSE_ENFORCE_HISTORY_FILE"] = str(history)
    env["LICENSE_UNKNOWN_TREND_FAIL"] = "1"
    env["LICENSE_UNKNOWN_TOLERANCE"] = "0"
    mod = runpy.run_path("tools/enforce_license_policy.py")
    main = mod["main"]
    rc = main()
    assert rc == 1  # trend regression
    # set absolute max and rerun (still failure, abs max triggers)
    env["LICENSE_UNKNOWN_FAIL_IF_GT"] = "0"
    rc2 = main()
    assert rc2 == 1
    # clean report
    report.write_text(json.dumps([{"name": "x", "license": "MIT", "version": "0"}]))
    rc3 = main()
    assert rc3 == 0


def test_report_prefers_spdx_expression_and_checks_deny_list(tmp_path, monkeypatch):
    dist = tmp_path / "wheel_licensed-1.0.dist-info"
    dist.mkdir()
    (dist / "METADATA").write_text(
        "Metadata-Version: 2.4\n"
        "Name: wheel-licensed\n"
        "Version: 1.0\n"
        "License-Expression: MIT OR LicenseRef-Internal\n"
        "Classifier: License :: OSI Approved :: MIT License\n",
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    lock = tmp_path / "requirements.lock"
    lock.write_text("wheel-licensed==1.0\n", encoding="utf-8")
    report = tmp_path / "license_report.json"
    argv = [
        "license_report.py",
        "--lock",
        str(lock),
        "--json",
        str(report),
        "--overrides",
        str(tmp_path / "missing-overrides.yml"),
        "--fail-on-unknown",
    ]

    main = runpy.run_path("tools/license_report.py")["main"]
    monkeypatch.setattr(sys, "argv", argv)
    assert main() == 0
    assert json.loads(report.read_text(encoding="utf-8"))[0]["license"] == (
        "MIT OR LicenseRef-Internal"
    )
    monkeypatch.setattr(sys, "argv", [*argv, "--deny", "LicenseRef-Internal"])
    assert main() == 1
