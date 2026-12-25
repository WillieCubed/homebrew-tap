#!/usr/bin/env python3
"""Render or update a Homebrew formula for multi-platform prebuilt binaries."""

from __future__ import annotations

import argparse
import os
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
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
PLACEHOLDER_MARKERS = ("replace", "placeholder", "todo", "changeme", "xxx")


class FormulaError(ValueError):
    """Raised when formula inputs or digests fail validation."""


def formula_class_name(formula: str) -> str:
    """Convert a kebab-case or snake_case formula name to a Ruby class name."""
    if not FORMULA_NAME_RE.match(formula):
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
    if not re.match(r"^[0-9]+\.[0-9]+\.[0-9]+", version):
        raise FormulaError(f"Release tag {cleaned!r} does not start with a semantic version.")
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


def ruby_string(value: str) -> str:
    """Escape a Python string as a double-quoted Ruby string literal."""
    if "\n" in value or "\r" in value:
        raise FormulaError(f"String literal must be single-line: {value!r}")
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("#{", "\\#{")
    return f'"{escaped}"'


def release_archive_url(repo: str, tag: str, prefix: str, target: str) -> str:
    return f"https://github.com/{repo}/releases/download/{tag}/{prefix}-{tag}-{target}.tar.gz"


def fetch_url_text(url: str, token: str | None = None) -> str:
    headers = {"User-Agent": "WillieCubed-homebrew-tap"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raise FormulaError(f"HTTP {exc.code} while fetching {url}") from exc
    except urllib.error.URLError as exc:
        raise FormulaError(f"Failed to fetch {url}: {exc.reason}") from exc


def fetch_release_sha256s(
    repo: str,
    tag: str,
    prefix: str,
    targets: dict[str, str],
    token: str | None = None,
) -> dict[str, str]:
    """Fetch `.sha256` sidecar files published on a GitHub release."""
    digests: dict[str, str] = {}
    for key, target in targets.items():
        sidecar_url = release_archive_url(repo, tag, prefix, target) + ".sha256"
        try:
            body = fetch_url_text(sidecar_url, token=token)
        except FormulaError:
            if key in REQUIRED_SHA_KEYS:
                raise
            continue
        digests[key] = parse_sha256_sidecar(body, key)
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
    if not REPO_RE.match(repo):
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

    prefix = archive_prefix or formula
    bin_name = binary or formula
    home = homepage or f"https://github.com/{repo}"
    expected_match = test_match if test_match is not None else version

    linux_blocks = [
        "    on_intel do",
        f'      url "{release_archive_url(repo, clean_tag, prefix, target_map["linux_amd64"])}"',
        f'      sha256 "{normalized_shas["linux_amd64"]}"',
        "    end",
    ]
    if "linux_arm64" in normalized_shas:
        linux_blocks.extend(
            [
                "",
                "    on_arm do",
                f'      url "{release_archive_url(repo, clean_tag, prefix, target_map["linux_arm64"])}"',
                f'      sha256 "{normalized_shas["linux_arm64"]}"',
                "    end",
            ]
        )

    command = f"#{{bin}}/{bin_name}"
    if test_args.strip():
        command = f"{command} {test_args.strip()}"

    lines = [
        f"class {class_name} < Formula",
        f"  desc {ruby_string(desc.strip())}",
        f"  homepage {ruby_string(home)}",
        f"  version {ruby_string(version)}",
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
        help="Download .sha256 sidecar files from the GitHub Release.",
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
    parser.add_argument(
        "--open-pr",
        action="store_true",
        help="Ignored here; handled by the update-binary-formula workflow.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        clean_tag, _ = normalize_tag(args.tag, allow_prerelease=args.allow_prerelease)
        prefix = args.archive_prefix or args.formula

        if args.fetch_from_release:
            token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            sha256s = fetch_release_sha256s(
                args.repo,
                clean_tag,
                prefix,
                DEFAULT_TARGETS,
                token=token,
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
