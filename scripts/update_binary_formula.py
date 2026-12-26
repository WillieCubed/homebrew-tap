#!/usr/bin/env python3
"""Render or update a Homebrew formula for multi-platform prebuilt binaries."""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_TARGETS = {
    "darwin_arm64": "aarch64-apple-darwin",
    "darwin_amd64": "x86_64-apple-darwin",
    "linux_amd64": "x86_64-unknown-linux-gnu",
    "linux_arm64": "aarch64-unknown-linux-gnu",
}

REQUIRED_SHA_KEYS = ("darwin_arm64", "darwin_amd64", "linux_amd64")
FORMULA_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
FILE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z]+([.-][0-9A-Za-z]+)*)?$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
PLACEHOLDER_MARKERS = ("replace", "placeholder", "todo", "changeme", "xxx")


class FormulaError(ValueError):
    """Raised when formula inputs or digests fail validation."""


class NotPublishedError(FormulaError):
    """Raised when a release does not contain the requested file."""


def formula_class_name(formula: str) -> str:
    """Convert a kebab-case or snake_case formula name to a Ruby class name."""
    if not FORMULA_NAME_RE.fullmatch(formula):
        raise FormulaError(
            f"Invalid formula name {formula!r}: use lowercase letters, digits, '-' or '_'."
        )
    parts = [part for part in re.split(r"[-_]+", formula) if part]
    return "".join(part.capitalize() for part in parts)


def normalize_tag(tag: str, *, allow_prerelease: bool = False) -> tuple[str, str]:
    """Validate a release tag and return (tag, bare_version)."""
    cleaned = tag.strip()
    if not cleaned:
        raise FormulaError("Release tag must not be empty.")
    version = cleaned[1:] if cleaned.startswith("v") else cleaned
    if not VERSION_RE.fullmatch(version):
        raise FormulaError(
            f"Release tag {cleaned!r} must look like v1.2.3 or v1.2.3-rc.1."
        )
    if "-" in version and not allow_prerelease:
        raise FormulaError(
            f"Refusing prerelease tag {cleaned!r}; pass --allow-prerelease to override."
        )
    return cleaned, version


def validate_sha256(value: str, label: str) -> str:
    """Validate and normalize a SHA256 hex digest, rejecting placeholders."""
    raw = value.strip()
    lower = raw.lower()
    if any(marker in lower for marker in PLACEHOLDER_MARKERS):
        raise FormulaError(f"SHA256 for {label} appears to be a placeholder: {value!r}")
    if not HEX64_RE.match(lower):
        raise FormulaError(
            f"SHA256 for {label} must be 64 hexadecimal characters, got {value!r}."
        )
    if len(set(lower)) == 1:
        raise FormulaError(
            f"SHA256 for {label} cannot be a repeated single hex character: {value!r}"
        )
    return lower


def parse_sha256_sidecar(text: str, label: str) -> str:
    """Extract and validate the digest from a `<hex>  <filename>` sidecar file."""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        token = stripped.split()[0]
        return validate_sha256(token, label)
    raise FormulaError(f"Empty SHA256 sidecar for {label}.")


def validate_file_name(value: str, label: str) -> str:
    """Accept only names that are safe inside a URL, a shell command, and a Ruby string."""
    if not FILE_NAME_RE.fullmatch(value):
        raise FormulaError(
            f"Invalid {label} {value!r}: use letters, digits, '.', '-' or '_'."
        )
    return value


def ruby_escape(value: str) -> str:
    """Escape text for use between double quotes in Ruby."""
    if "\n" in value or "\r" in value:
        raise FormulaError(f"String literal must be single-line: {value!r}")
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("#", "\\#")


def ruby_string(value: str) -> str:
    """Render text as a double-quoted Ruby string literal."""
    return f'"{ruby_escape(value)}"'


def release_archive_url(repo: str, tag: str, prefix: str, target: str) -> str:
    return f"https://github.com/{repo}/releases/download/{tag}/{prefix}-{tag}-{target}.tar.gz"


def fetch_url(url: str) -> bytes:
    """Download a public file, distinguishing a missing file from a failed request."""
    request = urllib.request.Request(url, headers={"User-Agent": "homebrew-tap-updater"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise NotPublishedError(f"{url} is not published.") from exc
        raise FormulaError(f"HTTP {exc.code} while fetching {url}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise FormulaError(f"Failed to fetch {url}: {exc}") from exc


def fetch_release_sha256s(
    repo: str,
    tag: str,
    prefix: str,
    targets: dict[str, str],
) -> dict[str, str]:
    """Read each target's published digest and confirm that its archive matches."""
    digests: dict[str, str] = {}
    for key, target in targets.items():
        archive_url = release_archive_url(repo, tag, prefix, target)
        try:
            sidecar = fetch_url(archive_url + ".sha256")
        except NotPublishedError:
            # Only a definite 404 means the platform is unsupported. Any other failure must stop
            # the update, or a brief outage would drop the platform from the formula.
            if key in REQUIRED_SHA_KEYS:
                raise
            continue
        expected = parse_sha256_sidecar(sidecar.decode("utf-8", errors="replace"), key)
        actual = hashlib.sha256(fetch_url(archive_url)).hexdigest()
        if actual != expected:
            raise FormulaError(
                f"SHA256 for {key} does not match {archive_url}: "
                f"published {expected}, downloaded {actual}."
            )
        digests[key] = expected
    return digests


def render_formula(
    *,
    formula: str,
    repo: str,
    tag: str,
    desc: str,
    sha256s: dict[str, str],
    license_name: str = "MIT",
    homepage: str | None = None,
    binary: str | None = None,
    archive_prefix: str | None = None,
    test_args: str = "--version",
    test_match: str | None = None,
    targets: dict[str, str] | None = None,
    allow_prerelease: bool = False,
) -> str:
    """Render a Homebrew formula Ruby file for prebuilt release binaries."""
    if not REPO_RE.fullmatch(repo):
        raise FormulaError(f"Invalid GitHub repository {repo!r}: expected 'owner/repo'.")
    class_name = formula_class_name(formula)
    clean_tag, version = normalize_tag(tag, allow_prerelease=allow_prerelease)
    if not desc.strip():
        raise FormulaError("Formula description (--desc) must not be empty.")

    target_map = dict(DEFAULT_TARGETS)
    if targets:
        target_map.update(targets)

    normalized_shas: dict[str, str] = {}
    for key in REQUIRED_SHA_KEYS:
        if key not in sha256s or not sha256s[key]:
            raise FormulaError(f"Missing required SHA256 for {key}.")
        normalized_shas[key] = validate_sha256(sha256s[key], key)

    if sha256s.get("linux_arm64"):
        normalized_shas["linux_arm64"] = validate_sha256(sha256s["linux_arm64"], "linux_arm64")

    prefix = validate_file_name(archive_prefix or formula, "archive prefix")
    bin_name = validate_file_name(binary or formula, "binary name")
    home = homepage or f"https://github.com/{repo}"
    expected_match = test_match if test_match is not None else version

    linux_amd64_source = [
        f'url "{release_archive_url(repo, clean_tag, prefix, target_map["linux_amd64"])}"',
        f'sha256 "{normalized_shas["linux_amd64"]}"',
    ]
    if "linux_arm64" in normalized_shas:
        default_source = []
        linux_blocks = [
            "    on_arm do",
            f'      url "{release_archive_url(repo, clean_tag, prefix, target_map["linux_arm64"])}"',
            f'      sha256 "{normalized_shas["linux_arm64"]}"',
            "    end",
            "",
            "    on_intel do",
            *(f"      {line}" for line in linux_amd64_source),
            "    end",
        ]
    else:
        # Homebrew rejects the whole formula on a platform that has no URL. Making the Intel build
        # the default gives ARM Linux a valid formula, and the requirement then refuses to install.
        default_source = [f"  {line}" for line in linux_amd64_source]
        linux_blocks = ["    depends_on arch: :x86_64"]

    command = f"#{{bin}}/{bin_name}"
    if test_args.strip():
        command = f"{command} {ruby_escape(test_args.strip())}"

    lines = [
        f"class {class_name} < Formula",
        f"  desc {ruby_string(desc.strip())}",
        f"  homepage {ruby_string(home)}",
        *default_source,
        f"  license {ruby_string(license_name)}",
        "",
        "  on_macos do",
        "    on_arm do",
        f'      url "{release_archive_url(repo, clean_tag, prefix, target_map["darwin_arm64"])}"',
        f'      sha256 "{normalized_shas["darwin_arm64"]}"',
        "    end",
        "",
        "    on_intel do",
        f'      url "{release_archive_url(repo, clean_tag, prefix, target_map["darwin_amd64"])}"',
        f'      sha256 "{normalized_shas["darwin_amd64"]}"',
        "    end",
        "  end",
        "",
        "  on_linux do",
        *linux_blocks,
        "  end",
        "",
        "  def install",
        f"    bin.install {ruby_string(bin_name)}",
        "  end",
        "",
        "  test do",
        f'    assert_match {ruby_string(expected_match)}, shell_output("{command}")',
        "  end",
        "end",
        "",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Render or update a multi-platform binary Homebrew formula."
    )
    parser.add_argument("--formula", required=True, help="Formula filename stem (e.g. burnlog).")
    parser.add_argument("--repo", required=True, help="GitHub repo (owner/name).")
    parser.add_argument("--tag", required=True, help="Release tag (e.g. v1.0.0).")
    parser.add_argument("--desc", required=True, help="One-line Homebrew description.")
    parser.add_argument("--license", default="MIT", dest="license_name", help="SPDX license ID.")
    parser.add_argument("--homepage", default=None, help="Homepage URL (defaults to GitHub repo).")
    parser.add_argument("--bin", default=None, dest="binary", help="Installed binary name.")
    parser.add_argument(
        "--archive-prefix",
        default=None,
        help="Archive filename prefix (defaults to --formula).",
    )
    parser.add_argument("--test-args", default="--version", help="Arguments for brew test command.")
    parser.add_argument(
        "--test-match",
        default=None,
        help="Substring expected in brew test output (defaults to version).",
    )
    parser.add_argument("--sha256-darwin-arm64", default=None)
    parser.add_argument("--sha256-darwin-amd64", default=None)
    parser.add_argument("--sha256-linux-amd64", default=None)
    parser.add_argument("--sha256-linux-arm64", default=None)
    parser.add_argument(
        "--fetch-from-release",
        action="store_true",
        help="Read .sha256 files from the GitHub Release and check them against the archives.",
    )
    parser.add_argument(
        "--allow-prerelease",
        action="store_true",
        help="Allow prerelease tags containing a hyphen.",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output path (defaults to Formula/<formula>.rb).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the rendered formula to stdout without writing a file.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        clean_tag, _ = normalize_tag(args.tag, allow_prerelease=args.allow_prerelease)
        prefix = args.archive_prefix or args.formula
        if not REPO_RE.fullmatch(args.repo):
            raise FormulaError(f"Invalid GitHub repository {args.repo!r}: expected 'owner/repo'.")
        validate_file_name(prefix, "archive prefix")

        if args.fetch_from_release:
            sha256s = fetch_release_sha256s(
                args.repo,
                clean_tag,
                prefix,
                DEFAULT_TARGETS,
            )
        else:
            sha256s = {}

        flag_map = {
            "darwin_arm64": args.sha256_darwin_arm64,
            "darwin_amd64": args.sha256_darwin_amd64,
            "linux_amd64": args.sha256_linux_amd64,
            "linux_arm64": args.sha256_linux_arm64,
        }
        for key, value in flag_map.items():
            if value:
                sha256s[key] = value

        rendered = render_formula(
            formula=args.formula,
            repo=args.repo,
            tag=clean_tag,
            desc=args.desc,
            sha256s=sha256s,
            license_name=args.license_name,
            homepage=args.homepage,
            binary=args.binary,
            archive_prefix=prefix,
            test_args=args.test_args,
            test_match=args.test_match,
            allow_prerelease=args.allow_prerelease,
        )
    except FormulaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        sys.stdout.write(rendered)
        return 0

    output_path = Path(args.output) if args.output else Path("Formula") / f"{args.formula}.rb"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(rendered, encoding="utf-8")
    print(f"Wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
