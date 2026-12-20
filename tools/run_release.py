"""Run semantic-release with an explicitly reviewed package-version baseline."""

from __future__ import annotations

# Standard library imports
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from contextlib import contextmanager
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], text=True, stderr=subprocess.PIPE
    ).strip()


def release_tags(repo: Path) -> set[str]:
    return {
        tag
        for tag in git(repo, "tag", "--merged", "HEAD").splitlines()
        if re.fullmatch(r"v\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", tag)
    }


@contextmanager
def package_baseline(repo: Path):
    """Bridge disconnected history locally, once; never push or rewrite public tags."""
    if release_tags(repo):
        yield
        return
    if git(repo, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError("release bootstrap requires complete Git history")
    git_dir = git(repo, "rev-parse", "--path-format=absolute", "--git-dir")
    common_dir = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if Path(git_dir).resolve() != Path(common_dir).resolve():
        raise ValueError("release bootstrap requires a standalone checkout")
    config = json.loads(
        (repo / ".ci/release-bootstrap.json").read_text(encoding="utf-8")
    )
    current = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
    version, commit = config["version"], config["commit"]
    if current != version:
        raise ValueError("package version does not match the approved release baseline")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("release baseline requires a full commit ID")
    git(repo, "merge-base", "--is-ancestor", commit, "HEAD")
    baseline = tomllib.loads(git(repo, "show", f"{commit}:pyproject.toml"))
    if baseline["project"]["version"] != version:
        raise ValueError("baseline commit has a different package version")
    ref = f"refs/tags/v{version}"
    original = git(repo, "rev-parse", "--verify", ref)
    if original != config["original_tag_object"]:
        raise ValueError("historical tag identity differs from the approved baseline")
    # PSR 9.21.1 drops a zero prerelease revision when resolving its traversal
    # boundary (beta.0 becomes v0.5.0). A non-tag local alias lets Git resolve
    # that boundary without inventing a stable release in PSR's version list.
    alias = f"refs/heads/v{version.split('-')[0]}"
    if git(
        repo,
        "for-each-ref",
        "--format=%(refname)",
        alias,
        alias.replace("heads", "tags"),
    ):
        raise ValueError("release baseline traversal alias already exists")
    # Compare-and-swap both ways. PSR pushes only its new tag, never this local ref.
    git(repo, "update-ref", ref, commit, original)
    try:
        git(repo, "update-ref", alias, commit, "0" * 40)
        try:
            yield
        finally:
            git(repo, "update-ref", "-d", alias, commit)
    finally:
        git(repo, "update-ref", ref, original, commit)


def verify_tag(repo: Path, tag: str) -> None:
    """Trust only the reviewed steward key and the signed name of this tag."""
    allowed = (repo / "keys/release_tag_allowed_signers").resolve()
    ref = f"refs/tags/{tag}"
    metadata, _, message = git(repo, "cat-file", "tag", ref).partition("\n\n")
    header = metadata.splitlines()
    if header[1:3] != ["type commit", f"tag {tag}"]:
        raise ValueError("release tag name or target type mismatch")
    if not message.startswith(f"{tag}\n-----BEGIN SSH SIGNATURE-----\n"):
        raise ValueError("unsigned release tag or unsupported signature")
    git(
        repo,
        "-c",
        f"gpg.ssh.allowedSignersFile={allowed.as_posix()}",
        "verify-tag",
        ref,
    )


def sign_and_push(repo: Path, tag: str, key: str) -> None:
    """Never expose an unverified tag or a partial branch/tag update."""
    with tempfile.TemporaryDirectory() as directory:
        private = Path(directory) / "tag-key"
        with private.open("x", encoding="ascii", newline="\n") as stream:
            private.chmod(0o600)
            stream.write(key.strip() + "\n")
        git(
            repo,
            "-c",
            "gpg.format=ssh",
            "-c",
            f"user.signingkey={private.as_posix()}",
            "-c",
            "user.name=Aetherra Labs Release",
            "-c",
            "user.email=aetherralabs-release[bot]@users.noreply.github.com",
            "tag",
            "-s",
            "-m",
            tag,
            tag,
            "HEAD",
        )
    verify_tag(repo, tag)
    ref = f"refs/tags/{tag}"
    git(
        repo,
        "-c",
        "credential.helper=",
        "-c",
        "credential.helper=!gh auth git-credential",
        "push",
        "--atomic",
        "origin",
        "HEAD:refs/heads/main",
        f"{ref}:{ref}",
    )


def run_release(repo: Path, *, plan: bool = False, tag_key: str = "") -> str:
    command = [sys.executable, "-m", "semantic_release"]
    # The CLI sets its Actions commit_sha only when it creates the tag.
    # We consume stdout and sign the tag ourselves. No CLI step outputs are used.
    cli_env = os.environ.copy()
    cli_env.pop("GITHUB_OUTPUT", None)
    with package_baseline(repo):
        output = subprocess.check_output(
            [*command, "version", "--print"], cwd=repo, text=True, env=cli_env
        )
        version = output.splitlines()[0].strip()
        subprocess.run(
            [sys.executable, "tools/sync_release_version.py", "--check-next", version],
            cwd=repo,
            check=True,
        )
        tag = f"v{version}"
        already_released = tag in git(repo, "tag", "--list").splitlines()
        if already_released and tag not in release_tags(repo):
            raise ValueError(f"proposed release tag {tag} belongs to unrelated history")
        if not plan:
            if already_released:
                verify_tag(repo, tag)
                try:
                    verify_published(repo, tag)
                    return version
                except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                    if git(repo, "rev-parse", "HEAD^{tree}") != git(
                        repo, "rev-parse", f"{tag}^{{tree}}"
                    ):
                        raise ValueError(
                            "incomplete release requires recovery from the unchanged tagged tree"
                        ) from exc
                build_signed(repo)
            else:
                if not tag_key.strip():
                    raise ValueError("missing steward SSH tag key")
                subprocess.run(
                    [*command, "version", "--no-tag", "--no-push", "--no-vcs-release"],
                    cwd=repo,
                    check=True,
                    env=cli_env,
                )
                sign_and_push(repo, tag, tag_key)
            publish_verified(repo, tag)
        return version


def verify_download(repo: Path, tag: str, download: Path) -> None:
    manifest = json.loads((download / "release-manifest.json").read_text())
    if manifest["version"] != tag.removeprefix("v") or not manifest["artifacts"]:
        raise ValueError("published manifest has the wrong version or no artifacts")
    subprocess.run(
        [
            sys.executable,
            "tools/verify_release_manifest.py",
            "--manifest",
            str(download / "release-manifest.json"),
            "--dist",
            str(download),
            "--pubkey",
            (repo / "keys/release_signing_ed25519.pub").read_text().strip(),
        ],
        cwd=repo,
        check=True,
    )


def verify_published(repo: Path, tag: str) -> None:
    """A no-bump commit must preserve a complete existing release."""
    gh = shutil.which("gh")
    if not gh:
        raise ValueError("GitHub CLI is required for verified publication")
    with tempfile.TemporaryDirectory(prefix="aetherra-release-existing-") as directory:
        subprocess.run(
            [gh, "release", "download", tag, "--dir", directory, "--pattern", "*"],
            cwd=repo,
            check=True,
        )
        verify_download(repo, tag, Path(directory))


def publish_verified(repo: Path, tag: str) -> None:
    """Use checked uploads: PSR's publish command swallows asset upload failures."""
    gh = shutil.which("gh")
    if not gh:
        raise ValueError("GitHub CLI is required for verified publication")
    files = sorted(path for path in (repo / "dist").iterdir() if path.is_file())
    result = subprocess.run(
        [gh, "release", "view", tag, "--json", "tagName"], cwd=repo, capture_output=True
    )
    if result.returncode:
        subprocess.run(
            [
                gh,
                "release",
                "create",
                tag,
                "--verify-tag",
                "--generate-notes",
                "--prerelease",
            ],
            cwd=repo,
            check=True,
        )
    subprocess.run(
        [gh, "release", "upload", tag, "--clobber", *(str(path) for path in files)],
        cwd=repo,
        check=True,
    )
    with tempfile.TemporaryDirectory(prefix="aetherra-release-verify-") as directory:
        download = Path(directory)
        patterns = [arg for path in files for arg in ("--pattern", path.name)]
        subprocess.run(
            [gh, "release", "download", tag, "--dir", directory, *patterns],
            cwd=repo,
            check=True,
        )
        for path in files:
            with (
                path.open("rb") as expected,
                (download / path.name).open("rb") as actual,
            ):
                if (
                    hashlib.file_digest(expected, "sha256").digest()
                    != hashlib.file_digest(actual, "sha256").digest()
                ):
                    raise ValueError(
                        f"published asset differs from signed build: {path.name}"
                    )
        verify_download(repo, tag, download)


def build_signed(repo: Path) -> None:
    """Fail before release publication unless the actual distributions are signed."""
    if not os.environ.get("AETHERRA_RELEASE_PRIVKEY"):
        raise ValueError(
            "AETHERRA_RELEASE_PRIVKEY is required; unsigned releases are forbidden"
        )
    if any((repo / "dist").glob("*")):
        raise ValueError("release build requires an empty dist directory")
    public_key = (repo / "keys/release_signing_ed25519.pub").read_text().strip()
    version = tomllib.loads((repo / "pyproject.toml").read_text())["project"]["version"]
    commands = [
        ["tools/sync_release_version.py"],
        ["-m", "build"],
        ["tools/sign_release_manifest.py", "--dist", "dist", "--version", version],
        [
            "tools/verify_release_manifest.py",
            "--manifest",
            "dist/release-manifest.json",
            "--pubkey",
            public_key,
        ],
    ]
    for command in commands:
        subprocess.run([sys.executable, *command], cwd=repo, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--plan", action="store_true", help="validate without publishing")
    mode.add_argument(
        "--build", action="store_true", help="build and verify signed distributions"
    )
    args = parser.parse_args()
    try:
        if args.build:
            build_signed(Path.cwd())
        else:
            tag_key = os.environ.pop("AETHERRA_TAG_SSH_KEY", "")
            print(run_release(Path.cwd(), plan=args.plan, tag_key=tag_key))
        return 0
    except (OSError, KeyError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"[RELEASE][BLOCKED] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
