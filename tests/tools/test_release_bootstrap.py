"""Use real Git history and semantic-release; never contact a release server."""

# Standard library imports
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

# Third party imports
import pytest

pytest.importorskip("semantic_release")

# Aetherra imports
import tools.run_release as release_runner
from tools.run_release import build_signed, package_baseline, run_release


def git(repo, *args):
    return subprocess.check_output(
        [
            shutil.which("git"),
            "-c",
            f"safe.directory={repo.as_posix()}",
            "-C",
            str(repo),
            *args,
        ],
        text=True,
        stderr=subprocess.PIPE,
    ).strip()


def semantic(repo, *args):
    env = os.environ.copy()
    for name in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GITHUB_ACTIONS",
        "GITHUB_OUTPUT",
        "GITHUB_ENV",
    ):
        env.pop(name, None)
    return (
        subprocess.run(
            [sys.executable, "-m", "semantic_release", *args],
            cwd=repo,
            env=env,
            text=True,
            capture_output=True,
            check=True,
            timeout=60,
        )
        .stdout.splitlines()[0]
        .strip()
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in (
        "GH_TOKEN",
        "GITHUB_TOKEN",
        "GITHUB_ACTIONS",
        "GITHUB_OUTPUT",
        "GITHUB_ENV",
    ):
        monkeypatch.delenv(name, raising=False)
    git(tmp_path, "init", "-b", "historical")
    git(tmp_path, "config", "user.name", "Release Test")
    git(tmp_path, "config", "user.email", "release-test@example.invalid")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname="release-fixture"\nversion="0.5.0-beta.0"\n'
        '[tool.semantic_release]\nversion_toml=["pyproject.toml:project.version"]\n'
        'build_command=""\nallow_zero_version=true\nmajor_on_zero=false\n'
        'tag_format="v{version}"\n'
        '[tool.semantic_release.branches.main]\nmatch="main"\n'
        'prerelease=true\nprerelease_token="beta"\n',
        encoding="utf-8",
    )
    git(tmp_path, "add", "pyproject.toml")
    git(tmp_path, "commit", "-m", "feat: historical package")
    git(tmp_path, "tag", "v1.0.0")
    git(tmp_path, "tag", "-a", "v0.5.0-beta.0", "-m", "Historical beta")
    original_tag = git(tmp_path, "rev-parse", "refs/tags/v0.5.0-beta.0")
    git(tmp_path, "checkout", "--orphan", "main")
    git(tmp_path, "commit", "-m", "feat: reconstructed package")
    baseline_commit = git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / ".ci").mkdir()
    (tmp_path / ".ci/release-bootstrap.json").write_text(
        json.dumps(
            {
                "version": "0.5.0-beta.0",
                "commit": baseline_commit,
                "original_tag_object": original_tag,
            }
        ),
        encoding="utf-8",
    )
    git(tmp_path, "add", ".ci/release-bootstrap.json")
    git(tmp_path, "commit", "-m", "fix: repair release setup")
    git(
        tmp_path,
        "remote",
        "add",
        "origin",
        "https://github.com/example/release-fixture.git",
    )
    return tmp_path


def refs(repo):
    return git(
        repo,
        "for-each-ref",
        "--format=%(refname) %(objectname)",
        "refs/tags",
        "refs/heads/v0.5.0",
    )


def test_baseline_repairs_real_cli_without_changing_historical_tags(repo):
    original = refs(repo)
    assert semantic(repo, "--noop", "version", "--print") == "0.1.0-beta.1"
    with package_baseline(repo):
        assert semantic(repo, "--noop", "version", "--print") == "0.5.0-beta.1"
    assert refs(repo) == original


def test_first_release_then_normal_increment_uses_new_reachable_tag(repo):
    original_beta = git(repo, "rev-parse", "refs/tags/v0.5.0-beta.0")
    with package_baseline(repo):
        version = semantic(
            repo, "version", "--no-push", "--no-vcs-release", "--skip-build"
        )
        assert version == "0.5.0-beta.1"
    assert git(repo, "rev-parse", "refs/tags/v0.5.0-beta.0") == original_beta
    git(repo, "commit", "--allow-empty", "-m", "fix: another change")
    with package_baseline(repo):
        assert semantic(repo, "--noop", "version", "--print") == "0.5.0-beta.2"


def test_release_plan_and_changelog_preserve_existing_notes(repo):
    root = Path(__file__).parents[2]
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    release_config = project["tool"]["semantic_release"]
    changelog_mode = release_config.get("changelog", {}).get("mode")
    if changelog_mode is not None:
        with (repo / "pyproject.toml").open("a", encoding="utf-8") as config:
            config.write(
                f"\n[tool.semantic_release.changelog]\nmode = {json.dumps(changelog_mode)}\n"
            )

    local_release = ("version", "--no-push", "--no-vcs-release", "--skip-build")
    with package_baseline(repo):
        previous = semantic(repo, *local_release)

    changelog = repo / "CHANGELOG.md"
    project_changelog = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    header = project_changelog.partition("\n## v")[0].rstrip()
    previous_entry = f"## v{previous}\n\n- Keep this manually written release note.\n"
    previous_changelog = f"{header}\n\n{previous_entry}"
    changelog.write_text(previous_changelog, encoding="utf-8")
    git(repo, "add", "CHANGELOG.md")
    git(repo, "commit", "-m", "fix: record new release notes")
    (repo / "tools").mkdir()
    shutil.copy(root / "tools/sync_release_version.py", repo / "tools")

    original_refs = refs(repo)
    planned = run_release(repo, plan=True)
    assert planned == "0.5.0-beta.2"
    assert refs(repo) == original_refs
    assert changelog.read_text(encoding="utf-8") == previous_changelog

    assert semantic(repo, *local_release) == planned
    tagged_changelog = git(repo, "show", f"v{planned}:CHANGELOG.md")
    assert f"## v{planned} " in tagged_changelog
    assert tagged_changelog.endswith(previous_entry.rstrip("\n"))


def test_baseline_restored_if_release_fails(repo):
    original = refs(repo)

    def fail_during_release():
        with package_baseline(repo):
            assert refs(repo) != original
            raise RuntimeError("simulated release failure")

    with pytest.raises(RuntimeError, match="simulated release failure"):
        fail_during_release()
    assert refs(repo) == original


def test_unknown_baseline_is_rejected_before_changing_refs(repo):
    original = refs(repo)
    path = repo / ".ci/release-bootstrap.json"
    config = json.loads(path.read_text())
    config["original_tag_object"] = "0" * 40
    path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="tag identity"), package_baseline(repo):
        pass
    assert refs(repo) == original


def test_shared_worktree_cannot_rewrite_shared_tags(repo, tmp_path):
    original = refs(repo)
    linked = tmp_path / "linked"
    git(repo, "worktree", "add", "--detach", str(linked), "HEAD")
    with (
        pytest.raises(ValueError, match="standalone checkout"),
        package_baseline(linked),
    ):
        pass
    assert refs(repo) == original


@pytest.fixture
def signed_origin(repo, monkeypatch):
    directory = repo.parent / (repo.name + "-signing")
    directory.mkdir()
    key = directory / "key"
    subprocess.run(
        [shutil.which("ssh-keygen"), "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
        check=True,
    )
    monkeypatch.delenv("AETHERRA_TAG_SSH_KEY", raising=False)
    (repo / "keys").mkdir()
    (repo / "keys/release_tag_allowed_signers").write_text(
        'steward namespaces="git" ' + key.with_suffix(".pub").read_text()
    )
    remote = directory / "remote.git"
    git(repo, "init", "--bare", str(remote))
    git(
        repo,
        "config",
        f"url.{remote.as_posix()}.insteadOf",
        "https://github.com/example/release-fixture.git",
    )
    return remote, key.read_text()


def test_atomic_push_rejects_tag_if_main_diverged(repo, signed_origin):
    remote, key = signed_origin
    git(repo, "push", "origin", "historical:refs/heads/main")
    before = refs(remote)
    with pytest.raises(subprocess.CalledProcessError, match="atomic"):
        release_runner.sign_and_push(repo, "v2.0.0", key)
    assert refs(remote) == before


def test_wrong_steward_cannot_push(repo, signed_origin):
    shutil.copy(
        Path(__file__).parents[2] / "keys/release_tag_allowed_signers", repo / "keys"
    )
    with pytest.raises(subprocess.CalledProcessError):
        release_runner.sign_and_push(repo, "v2.0.0", signed_origin[1])
    assert refs(signed_origin[0]) == ""


def test_reject_unsigned_or_renamed_tag(repo, signed_origin):
    with pytest.raises(ValueError, match="unsigned"):
        release_runner.verify_tag(repo, "v0.5.0-beta.0")
    release_runner.sign_and_push(repo, "v2.0.0", signed_origin[1])
    git(repo, "update-ref", "refs/tags/v2.0.1", "refs/tags/v2.0.0")
    with pytest.raises(ValueError, match="name"):
        release_runner.verify_tag(repo, "v2.0.1")


def test_runner_publishes_calculated_beta_not_historical_highest_tag(
    repo, monkeypatch, signed_origin
):
    (repo / "tools").mkdir()
    shutil.copy(
        Path(__file__).parents[2] / "tools/sync_release_version.py", repo / "tools"
    )
    output = repo.parent / (repo.name + "-github-output")
    output.touch()
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    original = subprocess.run
    published = []

    def offline_run(command, **kwargs):
        if "--no-tag" in command:
            assert "AETHERRA_TAG_SSH_KEY" not in os.environ
            command = [*command, "--skip-build"]
        return original(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", offline_run)
    monkeypatch.setattr(
        release_runner, "publish_verified", lambda repo, tag: published.append(tag)
    )
    assert run_release(repo, plan=True) == "0.5.0-beta.1"
    assert published == []
    with pytest.raises(ValueError, match="missing steward"):
        run_release(repo)
    assert run_release(repo, tag_key=signed_origin[1]) == "0.5.0-beta.1"
    assert published == ["v0.5.0-beta.1"]
    assert os.environ["GITHUB_OUTPUT"] == str(output)
    assert output.read_bytes() == b""
    assert git(signed_origin[0], "rev-parse", "refs/tags/v0.5.0-beta.1^{}") == git(
        signed_origin[0], "rev-parse", "main"
    )
    release_runner.verify_tag(repo, "v0.5.0-beta.1")


def test_real_cli_forwards_signing_environment_to_build(repo, monkeypatch):
    root_config = tomllib.loads(
        (Path(__file__).parents[2] / "pyproject.toml").read_text()
    )
    forwarded = root_config["tool"]["semantic_release"]["build_command_env"]
    project = repo / "pyproject.toml"
    project.write_text(
        project.read_text().replace(
            'build_command=""',
            'build_command="python build_probe.py"\nbuild_command_env='
            + json.dumps(forwarded),
        )
    )
    (repo / "build_probe.py").write_text(
        "import os\nfrom pathlib import Path\n"
        'assert os.environ.get("AETHERRA_RELEASE_PRIVKEY") == "synthetic-probe"\n'
        'Path("build-ran").touch()\n'
    )
    monkeypatch.setenv("AETHERRA_RELEASE_PRIVKEY", "synthetic-probe")
    with package_baseline(repo):
        assert (
            semantic(repo, "version", "--no-push", "--no-vcs-release") == "0.5.0-beta.1"
        )
    assert (repo / "build-ran").exists()


@pytest.mark.parametrize("failure", ["upload", "tampered-download"])
def test_publish_cannot_succeed_after_upload_or_download_failure(
    tmp_path, monkeypatch, failure
):
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist/example.whl").write_bytes(b"signed build bytes")
    monkeypatch.setattr(shutil, "which", lambda name: "gh")

    def gh_transport(command, **kwargs):
        if command[2] == "upload" and failure == "upload":
            raise subprocess.CalledProcessError(1, command)
        if command[2] == "download":
            (Path(command[command.index("--dir") + 1]) / "example.whl").write_bytes(
                b"wrong bytes"
            )
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(subprocess, "run", gh_transport)
    expected = subprocess.CalledProcessError if failure == "upload" else ValueError
    with pytest.raises(expected):
        release_runner.publish_verified(tmp_path, "v0.5.0-beta.1")


def test_signed_build_rejects_missing_secret_before_build(tmp_path, monkeypatch):
    monkeypatch.delenv("AETHERRA_RELEASE_PRIVKEY", raising=False)
    with pytest.raises(ValueError, match="unsigned releases are forbidden"):
        build_signed(tmp_path)


@pytest.mark.parametrize("complete", [True, False])
def test_no_bump_change_cannot_replace_assets_from_another_tree(
    repo, monkeypatch, complete, signed_origin
):
    with package_baseline(repo):
        semantic(
            repo, "version", "--no-tag", "--no-push", "--no-vcs-release", "--skip-build"
        )
        release_runner.sign_and_push(repo, "v0.5.0-beta.1", signed_origin[1])
    (repo / "tools").mkdir()
    shutil.copy(
        Path(__file__).parents[2] / "tools/sync_release_version.py", repo / "tools"
    )
    (repo / "notes.txt").write_text("A documentation-only change")
    git(repo, "add", "notes.txt")
    git(repo, "commit", "-m", "docs: clarify operator note")

    def verify_existing(repo, tag):
        assert tag == "v0.5.0-beta.1"
        if not complete:
            raise ValueError("incomplete assets")

    def forbid_build(repo):
        pytest.fail("must not rebuild an existing tag from different source")

    monkeypatch.setattr(release_runner, "verify_published", verify_existing)
    monkeypatch.setattr(release_runner, "build_signed", forbid_build)
    if complete:
        assert run_release(repo) == "0.5.0-beta.1"
    else:
        with pytest.raises(ValueError, match="unchanged tagged tree"):
            run_release(repo)


@pytest.mark.parametrize("wrong_key", [False, True])
def test_signed_build_verifies_actual_manifest(tmp_path, monkeypatch, wrong_key):
    signing = pytest.importorskip("nacl.signing")
    key = signing.SigningKey.generate()
    monkeypatch.setenv("AETHERRA_RELEASE_PRIVKEY", bytes(key).hex())
    (tmp_path / "keys").mkdir()
    trusted = signing.SigningKey.generate().verify_key if wrong_key else key.verify_key
    (tmp_path / "keys/release_signing_ed25519.pub").write_text(bytes(trusted).hex())
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="0.5.0-beta.1"\n')
    (tmp_path / "README.md").write_text(
        "Version: **0.5.0-beta.0**\nhttps://img.shields.io/badge/Version-0.5.0--beta.0-blue\n"
    )
    (tmp_path / "tools").mkdir()
    for name in (
        "sync_release_version.py",
        "sign_release_manifest.py",
        "verify_release_manifest.py",
    ):
        shutil.copy(Path(__file__).parents[2] / "tools" / name, tmp_path / "tools")
    original = subprocess.run

    def fake_package_build(command, **kwargs):
        if command[1:] == ["-m", "build"]:
            (tmp_path / "dist").mkdir()
            (tmp_path / "dist/example.whl").write_bytes(b"synthetic distribution")
            return subprocess.CompletedProcess(command, 0)
        return original(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", fake_package_build)
    if wrong_key:
        with pytest.raises(subprocess.CalledProcessError) as error:
            build_signed(tmp_path)
        assert error.value.returncode == 1
    else:
        build_signed(tmp_path)
        manifest = json.loads((tmp_path / "dist/release-manifest.json").read_text())
        assert manifest["version"] == "0.5.0-beta.1"
        assert [item["path"] for item in manifest["artifacts"]] == ["example.whl"]
