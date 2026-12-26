import hashlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import update_binary_formula as ubf

DIGEST_A = "a" * 63 + "1"
DIGEST_B = "b" * 63 + "2"
DIGEST_C = "c" * 63 + "3"
DIGEST_D = "d" * 63 + "4"


class UpdateBinaryFormulaTests(unittest.TestCase):
    def test_renders_valid_three_target_formula(self):
        rendered = ubf.render_formula(
            formula="sample-cli",
            repo="ExampleOrg/sample-cli",
            tag="v1.2.3",
            desc="Example command-line tool",
            sha256s={
                "darwin_arm64": DIGEST_A,
                "darwin_amd64": DIGEST_B,
                "linux_amd64": DIGEST_C,
            },
            test_args="--version",
            test_match="sample-cli 1.2.3",
        )
        self.assertIn("class SampleCli < Formula", rendered)
        self.assertNotIn("version ", rendered)
        self.assertIn("depends_on arch: :x86_64", rendered)
        self.assertIn("on_macos do", rendered)
        self.assertIn("on_linux do", rendered)
        self.assertIn(f'sha256 "{DIGEST_A}"', rendered)
        self.assertIn(f'sha256 "{DIGEST_B}"', rendered)
        self.assertIn(f'sha256 "{DIGEST_C}"', rendered)
        self.assertNotIn("aarch64-unknown-linux-gnu", rendered)
        self.assertIn(
            'assert_match "sample-cli 1.2.3", shell_output("#{bin}/sample-cli --version")',
            rendered,
        )

        if shutil.which("ruby"):
            with tempfile.NamedTemporaryFile("w", suffix=".rb", delete=False) as tmp:
                tmp.write(rendered)
                tmp_path = Path(tmp.name)
            try:
                proc = subprocess.run(
                    ["ruby", "-c", str(tmp_path)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
            finally:
                tmp_path.unlink(missing_ok=True)

    def test_renders_optional_linux_arm64_target(self):
        rendered = ubf.render_formula(
            formula="sample",
            repo="ExampleOrg/sample",
            tag="v2.0.0",
            desc="Example tool",
            sha256s={
                "darwin_arm64": DIGEST_A,
                "darwin_amd64": DIGEST_B,
                "linux_amd64": DIGEST_C,
                "linux_arm64": DIGEST_D,
            },
        )
        self.assertIn("aarch64-unknown-linux-gnu", rendered)
        self.assertIn(f'sha256 "{DIGEST_D}"', rendered)
        self.assertNotIn("depends_on arch", rendered)

    def test_rejects_prerelease_by_default(self):
        for bad_tag in ("v1.0.0-alpha.1", "v1.0.0-beta.2", "v2.3.4-rc.1"):
            with self.assertRaises(ubf.FormulaError):
                ubf.render_formula(
                    formula="sample",
                    repo="ExampleOrg/sample",
                    tag=bad_tag,
                    desc="Example tool",
                    sha256s={
                        "darwin_arm64": DIGEST_A,
                        "darwin_amd64": DIGEST_B,
                        "linux_amd64": DIGEST_C,
                    },
                )

    def test_allows_prerelease_when_requested(self):
        rendered = ubf.render_formula(
            formula="sample",
            repo="ExampleOrg/sample",
            tag="v1.0.0-alpha.1",
            desc="Example tool",
            sha256s={
                "darwin_arm64": DIGEST_A,
                "darwin_amd64": DIGEST_B,
                "linux_amd64": DIGEST_C,
            },
            allow_prerelease=True,
        )
        self.assertIn("/v1.0.0-alpha.1/", rendered)
        self.assertIn('assert_match "1.0.0-alpha.1"', rendered)

    def test_rejects_placeholder_and_invalid_sha256(self):
        bad_values = [
            "",
            "abc123",
            "0" * 64,
            "f" * 64,
            "REPLACE_WITH_SHA256",
            "g" * 64,
            "placeholder_" + "1" * 52,
        ]
        for bad in bad_values:
            with self.assertRaises(ubf.FormulaError, msg=f"Should reject {bad!r}"):
                ubf.validate_sha256(bad, "darwin_arm64")

    def test_parses_sha256_sidecar_uppercase_and_filename(self):
        raw = f"\n  {DIGEST_A.upper()}  sample-v1.0.0-aarch64-apple-darwin.tar.gz\r\n"
        self.assertEqual(ubf.parse_sha256_sidecar(raw, "darwin_arm64"), DIGEST_A)

    def test_cli_writes_formula_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "Formula" / "sample.rb"
            code = ubf.main(
                [
                    "--formula",
                    "sample",
                    "--repo",
                    "ExampleOrg/sample",
                    "--tag",
                    "v1.5.0",
                    "--desc",
                    "Sample binary",
                    "--sha256-darwin-arm64",
                    DIGEST_A,
                    "--sha256-darwin-amd64",
                    DIGEST_B,
                    "--sha256-linux-amd64",
                    DIGEST_C,
                    "--output",
                    str(out),
                ]
            )
            self.assertEqual(code, 0)
            self.assertTrue(out.exists())
            self.assertIn("class Sample < Formula", out.read_text(encoding="utf-8"))

    def test_cli_rejects_prerelease_exit_code_nonzero(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "Formula" / "sample.rb"
            code = ubf.main(
                [
                    "--formula",
                    "sample",
                    "--repo",
                    "ExampleOrg/sample",
                    "--tag",
                    "v1.0.0-alpha.1",
                    "--desc",
                    "Sample binary",
                    "--sha256-darwin-arm64",
                    DIGEST_A,
                    "--sha256-darwin-amd64",
                    DIGEST_B,
                    "--sha256-linux-amd64",
                    DIGEST_C,
                    "--output",
                    str(out),
                ]
            )
            self.assertNotEqual(code, 0)
            self.assertFalse(out.exists())

    def render_sample(self, **overrides):
        options = {
            "formula": "sample",
            "repo": "ExampleOrg/sample",
            "tag": "v1.0.0",
            "desc": "Example tool",
            "sha256s": {
                "darwin_arm64": DIGEST_A,
                "darwin_amd64": DIGEST_B,
                "linux_amd64": DIGEST_C,
            },
        }
        return ubf.render_formula(**{**options, **overrides})

    def test_rejects_unsafe_inputs(self):
        unsafe = [
            {"tag": "v1.0.0junk"},
            {"tag": 'v1.0.0"'},
            {"tag": "v1.0.0-", "allow_prerelease": True},
            {"tag": "v1.0.0-rc.1\nsystem", "allow_prerelease": True},
            {"binary": 'a"b'},
            {"binary": "a b"},
            {"binary": "../a"},
            {"archive_prefix": "a/b"},
            {"repo": "ExampleOrg/sample\n"},
            {"test_args": "--version\nsystem"},
        ]
        for overrides in unsafe:
            with self.subTest(overrides), self.assertRaises(ubf.FormulaError):
                self.render_sample(**overrides)

    def test_escapes_quotes_and_interpolation_in_test_arguments(self):
        rendered = self.render_sample(test_args='--name "a b" #{exit} #$HOME')
        self.assertIn(
            r'shell_output("#{bin}/sample --name \"a b\" \#{exit} \#$HOME")', rendered
        )

    def fetch_with(self, responses):
        def fetch(url):
            target = next(t for t in ubf.DEFAULT_TARGETS.values() if t in url)
            result = responses.get(target, b"archive")
            if isinstance(result, Exception):
                raise result
            if url.endswith(".sha256"):
                return f"{hashlib.sha256(b'archive').hexdigest()}  sample.tar.gz\n".encode()
            return result

        with mock.patch.object(ubf, "fetch_url", fetch):
            return ubf.fetch_release_sha256s(
                "ExampleOrg/sample", "v1.0.0", "sample", ubf.DEFAULT_TARGETS
            )

    def test_skips_optional_platform_only_when_it_is_not_published(self):
        arm_linux = "aarch64-unknown-linux-gnu"
        self.assertNotIn(
            "linux_arm64", self.fetch_with({arm_linux: ubf.NotPublishedError("404")})
        )
        with self.assertRaisesRegex(ubf.FormulaError, "503"):
            self.fetch_with({arm_linux: ubf.FormulaError("HTTP 503")})

    def test_requires_every_mandatory_platform(self):
        with self.assertRaises(ubf.NotPublishedError):
            self.fetch_with({"x86_64-apple-darwin": ubf.NotPublishedError("404")})

    def test_rejects_archive_that_does_not_match_its_published_digest(self):
        self.assertEqual(set(self.fetch_with({})), set(ubf.DEFAULT_TARGETS))
        with self.assertRaisesRegex(ubf.FormulaError, "does not match"):
            self.fetch_with({"x86_64-unknown-linux-gnu": b"replaced"})


if __name__ == "__main__":
    unittest.main()
