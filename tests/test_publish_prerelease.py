from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.publish_prerelease import PACKAGES, check_assets, publish, sha256, verified_assets

SHA = "a" * 40
TAG = f"build-{SHA}"
EXPECTED = {
    name: (Path(name), digit * 64)
    for name, digit in (("linux.tar.gz", "1"), ("macos.tar.gz", "2"), ("windows.zip", "3"), ("SHA256SUMS.txt", "4"))
}


class FakeGitHub:
    repo = "Sharzhukov/WithLand"

    def __init__(self):
        self.release = None
        self.tag_sha = None
        self.patches = []
        self.uploads = []

    def check_tag(self, tag, sha, required=False):
        assert tag == TAG
        if (required or self.tag_sha) and self.tag_sha != sha:
            raise ValueError("wrong tag")

    def find_release(self, tag):
        assert tag == TAG
        return deepcopy(self.release)

    def api(self, path, method="GET", payload=None):
        if method == "POST":
            assert path == "releases" and self.release is None
            self.release = {**payload, "id": 20, "assets": [], "html_url": "https://example.test/release"}
        elif method == "PATCH":
            assert path == "releases/20"
            self.patches.append(payload)
            self.release.update(payload)
            self.tag_sha = self.release["target_commitish"]
        elif path != "releases/20":
            raise AssertionError(path)
        return deepcopy(self.release)

    def upload(self, release_id, name, path):
        assert release_id == 20 and self.release["draft"]
        assert name not in {asset["name"] for asset in self.release["assets"]}
        self.uploads.append(name)
        self.release["assets"].append({
            "name": name, "state": "uploaded", "digest": "sha256:" + EXPECTED[name][1],
        })


class ReleaseTests(unittest.TestCase):
    def test_create_and_preserve_manually_edited_public_release_on_retry(self):
        api = FakeGitHub()
        publish(api, SHA, EXPECTED, "10")
        self.assertEqual(api.uploads, list(EXPECTED))
        self.assertEqual(api.patches, [{"draft": False, "prerelease": True, "make_latest": "false"}])
        api.release.update(name="Edited title", body="Edited notes")
        snapshot = deepcopy(api.release)
        publish(api, SHA, EXPECTED, "11")
        self.assertEqual(api.release, snapshot)
        self.assertEqual(len(api.uploads), 4)
        self.assertEqual(len(api.patches), 1)

    def test_resume_existing_draft_without_a_duplicate(self):
        api = FakeGitHub()
        api.api("releases", "POST", {"tag_name": TAG, "target_commitish": SHA, "draft": True,
                                     "name": "Edited draft", "body": "Preserve draft notes"})
        api.upload(20, "linux.tar.gz", Path("linux.tar.gz"))
        publish(api, SHA, EXPECTED, "10")
        self.assertEqual(api.uploads, list(EXPECTED))
        self.assertEqual(api.release["name"], "Edited draft")
        self.assertEqual(api.release["body"], "Preserve draft notes")

    def test_does_not_publish_bad_digest(self):
        api = FakeGitHub()
        api.api("releases", "POST", {"tag_name": TAG, "target_commitish": SHA, "draft": True})
        api.release["assets"].append({"name": "linux.tar.gz", "state": "uploaded", "digest": "sha256:wrong"})
        with self.assertRaisesRegex(ValueError, "not overwriting"):
            publish(api, SHA, EXPECTED, "10")
        self.assertTrue(api.release["draft"])
        self.assertEqual(api.patches, [])

    def test_refuses_missing_remote_asset_after_upload(self):
        api = FakeGitHub()
        api.upload = lambda *_: None
        with self.assertRaisesRegex(ValueError, "incomplete"):
            publish(api, SHA, EXPECTED, "10")
        self.assertTrue(api.release["draft"])

    def test_rejects_wrong_existing_tag(self):
        api = FakeGitHub()
        api.tag_sha = "b" * 40
        with self.assertRaisesRegex(ValueError, "wrong tag"):
            publish(api, SHA, EXPECTED, "10")
        self.assertIsNone(api.release)

    def test_rejects_unexpected_draft_asset(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            check_assets({"assets": [{"name": "unknown.zip"}]}, EXPECTED)


class ChecksumTests(unittest.TestCase):
    def make_inputs(self, root):
        for folder, name in PACKAGES.items():
            package = root / folder / name
            package.parent.mkdir(parents=True)
            package.write_bytes(name.encode("ascii"))
            (package.parent / "SHA256SUMS.txt").write_text(f"{sha256(package)}  ./{name}\n", encoding="ascii")

    def test_creates_combined_manifest(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            self.make_inputs(path)
            assets = verified_assets(path, path / "out")
            self.assertEqual(set(assets), {*PACKAGES.values(), "SHA256SUMS.txt"})
            manifest = assets["SHA256SUMS.txt"][0].read_text()
            for name in PACKAGES.values():
                self.assertIn(f"{assets[name][1]}  {name}\n", manifest)

    def test_rejects_modified_package(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)
            self.make_inputs(path)
            folder, name = next(iter(PACKAGES.items()))
            (path / folder / name).write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "Invalid SHA-256"):
                verified_assets(path, path / "out")
