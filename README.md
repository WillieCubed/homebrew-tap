# WillieCubed's Homebrew tap

Homebrew formulae for my command-line tools. Tap it once, then install anything in it the same
way you install any other Homebrew package.

## Usage

```bash
brew tap WillieCubed/tap
brew install <formula>
```

Or in a single step:

```bash
brew install WillieCubed/tap/<formula>
```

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

The [`update-binary-formula`](.github/workflows/update-binary-formula.yml) workflow calls
[`scripts/update_binary_formula.py`](scripts/update_binary_formula.py) with `--fetch-from-release`,
rejects prerelease tags unless `allow_prerelease` is true, rejects placeholder or invalid SHA256
digests, checks Ruby syntax with `ruby -c`, and commits the updated formula (or opens a pull
request when `open_pr` is true).

## Validation

Run the local checks before opening a pull request:

```bash
ruby -c Formula/*.rb
python3 -m unittest discover -s tests -v
brew style Formula/*.rb
```

## License

[MIT](LICENSE)
