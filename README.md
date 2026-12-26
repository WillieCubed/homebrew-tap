# WillieCubed's Homebrew tap

Homebrew formulae for my command-line tools.

## Usage

Install a tool by its full name:

```bash
brew install WillieCubed/tap/<formula>
```

The full name matters the first time. Homebrew does not load formulae from third-party taps until
you trust them, and installing by full name [trusts that one formula](https://docs.brew.sh/Tap-Trust).
After that, the short name works too.

Update and remove as usual:

```bash
brew upgrade <formula>
brew uninstall <formula>
brew untap WillieCubed/tap
```

## Formulae

- [`burnlog`](Formula/burnlog.rb): single-binary profiler for AI coding agent spend, context bloat,
  and ROI. `brew install WillieCubed/tap/burnlog`
- [`claude-lms`](Formula/claude-lms.rb): run Claude Code against local models in LM Studio.
  `brew install WillieCubed/tap/claude-lms`
- [`disk-janitor`](Formula/disk-janitor.rb): keep git worktrees from filling your disk with
  duplicated build artifacts. `brew install WillieCubed/tap/disk-janitor`

## How it's maintained

This tap is the single source of truth for formulae. Tool repositories do not keep placeholder
copies of a formula.

### Source-tarball formulae

Single-tarball tools such as `claude-lms` update their formula directly with
`mislav/bump-homebrew-formula-action` in their release workflow, gated behind
`vars.HOMEBREW_BUMP == 'true'` and `secrets.HOMEBREW_TAP_TOKEN`.

### Multi-platform binary formulae

Compiled tools that publish per-platform archives with `.sha256` sidecars dispatch the
`update-binary-formula` event to this repository:

```json
{
  "event_type": "update-binary-formula",
  "client_payload": {
    "formula": "mytool",
    "repo": "WillieCubed/mytool",
    "tag": "v1.0.0",
    "desc": "One-line description",
    "license": "MIT",
    "bin": "mytool",
    "test_args": "--version",
    "test_match": "1.0.0"
  }
}
```

The [`update-binary-formula`](.github/workflows/update-binary-formula.yml) workflow then does three
things in order:

1. It renders the formula with
   [`scripts/update_binary_formula.py`](scripts/update_binary_formula.py), which downloads every
   archive and stops if one does not match its published SHA256. It also stops on a prerelease tag
   unless `allow_prerelease` is true.
2. It runs the same Homebrew checks as CI on macOS and Linux, including installing and testing the
   new formula.
3. It commits the formula to `main` only when those checks pass.

macOS on both architectures and Linux on x86_64 are required. ARM Linux is included when the release
publishes an archive for it. Otherwise the formula tells ARM Linux users that it needs x86_64.

To try an update without committing it, start the workflow by hand with `dry_run` enabled.

## Validation

CI runs [`scripts/check_formulae.sh`](scripts/check_formulae.sh) on macOS and Linux. It checks style,
reads every formula as every platform Homebrew supports, audits the tap, and then installs and tests
each formula.

Run the quick checks locally before opening a pull request:

```bash
python3 -m unittest discover -s tests -v
brew style Formula/*.rb
```

## License

[MIT](LICENSE)
