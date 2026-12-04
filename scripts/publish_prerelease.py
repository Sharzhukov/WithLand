"""Publish checked WithLand main builds as one complete prerelease per commit."""
import hashlib
import json
import os
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import build_opener, HTTPRedirectHandler, Request

PACKAGES = {
    "WithLand-linux-x86_64": "WithLand-linux-x86_64.tar.gz",
    "WithLand-macos-arm64": "WithLand-macos-arm64.tar.gz",
    "WithLand-windows-x64": "WithLand-windows-x64.zip",
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verified_assets(root, output):
    result = {}
    manifest = []
    output.mkdir(parents=True, exist_ok=True)
    for folder, name in PACKAGES.items():
        package = root / folder / name
        checksum = root / folder / "SHA256SUMS.txt"
        if not package.is_file() or package.is_symlink() or package.stat().st_size == 0:
            raise ValueError(f"Missing package: {name}")
        line = checksum.read_text(encoding="ascii").strip()
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](?:\./)?" + re.escape(name), line)
        actual = sha256(package)
        if not match or match[1] != actual:
            raise ValueError(f"Invalid SHA-256 manifest for {name}")
        result[name] = (package, actual)
        manifest.append(f"{actual}  {name}\n")
    combined = output / "SHA256SUMS.txt"
    combined.write_text("".join(manifest), encoding="ascii")
    result[combined.name] = (combined, sha256(combined))
    return result


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHub:
    def __init__(self, repo, token):
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise ValueError("Invalid GitHub repository")
        self.repo = repo
        self.open = build_opener(NoRedirect()).open
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "WithLand-release-publisher",
        }

    def request(self, base, path, method="GET", body=None, headers=None):
        url = f"https://{base}/repos/{self.repo}/{path}"
        req = Request(url, method=method, data=body, headers={**self.headers, **(headers or {})})
        with self.open(req, timeout=90) as response:
            return json.load(response)

    def api(self, path, method="GET", payload=None):
        data = None if payload is None else json.dumps(payload).encode()
        return self.request("api.github.com", path, method, data, {"Content-Type": "application/json"})

    def find_release(self, tag):
        # The get-by-tag endpoint does not expose drafts. Authenticated listing does.
        page = 1
        found = []
        while True:
            batch = self.api(f"releases?per_page=100&page={page}")
            found.extend(release for release in batch if release["tag_name"] == tag)
            if len(batch) < 100:
                break
            page += 1
        if len(found) > 1:
            raise ValueError(f"Multiple releases for {tag}; inspect their drafts manually")
        return found[0] if found else None

    def check_tag(self, tag, sha, required=False):
        refs = self.api(f"git/matching-refs/tags/{tag}")
        exact = any(ref["ref"] == f"refs/tags/{tag}" for ref in refs)
        if not exact:
            if required:
                raise ValueError(f"Published release tag {tag} is missing")
            return
        if self.api(f"commits/{tag}")["sha"] != sha:
            raise ValueError(f"Tag {tag} already points to a different commit")

    def upload(self, release_id, name, path):
        with path.open("rb") as stream:
            return self.request(
                "uploads.github.com",
                f"releases/{release_id}/assets?name={quote(name)}",
                "POST",
                stream,
                {"Content-Type": "application/octet-stream", "Content-Length": str(path.stat().st_size)},
            )


def check_assets(release, expected):
    got = {}
    for asset in release["assets"]:
        name = asset["name"]
        if name in got or name not in expected:
            raise ValueError(f"Unexpected or duplicate draft asset: {name}")
        if asset["state"] != "uploaded" or asset.get("digest") != "sha256:" + expected[name][1]:
            raise ValueError(f"Existing draft asset {name} has a different or unavailable digest; not overwriting")
        got[name] = asset
    return got


def publish(api, sha, expected, run_id):
    if not re.fullmatch(r"[0-9a-f]{40}", sha) or not re.fullmatch(r"[0-9]+", run_id):
        raise ValueError("Invalid workflow identity")
    tag = f"build-{sha}"
    api.check_tag(tag, sha)
    release = api.find_release(tag)
    if release is not None and not release["draft"]:
        api.check_tag(tag, sha, required=True)
        print(f"Already published; leaving title, notes and assets untouched: {release['html_url']}")
        return
    if release is None:
        release = api.api(
            "releases",
            "POST",
            {
                "tag_name": tag,
                "target_commitish": sha,
                "name": f"WithLand build {sha[:12]}",
                "body": (
                    f"Preliminary build from [main commit {sha[:12]}]"
                    f"(https://github.com/{api.repo}/commit/{sha}).\n\n"
                    f"[Workflow and test results](https://github.com/{api.repo}/actions/runs/{run_id}).\n\n"
                    "Linux x86_64, macOS Apple Silicon and Windows x64 packages are attached. "
                    "Check them against SHA256SUMS.txt. The macOS build is not notarized."
                ),
                "draft": True,
                "prerelease": True,
                "make_latest": "false",
            },
        )
    if not release["draft"] or release["tag_name"] != tag or release["target_commitish"] != sha:
        raise ValueError(f"Draft {tag} does not match the main commit")
    release_id = release["id"]
    present = check_assets(release, expected)
    for name, (path, _) in expected.items():
        if name not in present:
            api.upload(release_id, name, path)

    # Re-fetch remote digests before switching from invisible draft to public prerelease.
    current = api.api(f"releases/{release_id}")
    if not current["draft"] or current["tag_name"] != tag or current["target_commitish"] != sha:
        raise ValueError("Release changed while assets were staged")
    if set(check_assets(current, expected)) != set(expected):
        raise ValueError("Draft is still incomplete; it will not be published")
    api.check_tag(tag, sha)
    released = api.api(
        f"releases/{release_id}", "PATCH", {"draft": False, "prerelease": True, "make_latest": "false"}
    )
    if released["draft"] or not released["prerelease"]:
        raise ValueError("GitHub did not mark the release as a public prerelease")
    api.check_tag(tag, sha, required=True)
    print(f"Published {released['html_url']}")


def main():
    if os.environ.get("GITHUB_EVENT_NAME") != "push" or os.environ.get("GITHUB_REF") != "refs/heads/main":
        raise SystemExit("Only a successful main push may publish a prerelease")
    assets = verified_assets(Path("verified-builds"), Path("release-manifest"))
    publish(GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]),
            os.environ["GITHUB_SHA"], assets, os.environ["GITHUB_RUN_ID"])


if __name__ == "__main__":
    main()
