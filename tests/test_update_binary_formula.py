import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        self.assertIn('version "1.2.3"', rendered)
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
        self.assertIn('version "1.0.0-alpha.1"', rendered)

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


if __name__ == "__main__":
    unittest.main()
