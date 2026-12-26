#!/usr/bin/env bash
# Check the tap, then install and test the named formulae, or every formula when none is named.
# Run it where Homebrew has this checkout tapped and trusted, as the check-formulae workflow does.
set -euo pipefail

tap="williecubed/tap"
root="$(cd "$(dirname "$0")/.." && pwd)"

if (($# > 0))
then
  names=("$@")
else
  names=()
  for path in "${root}"/Formula/*.rb
  do
    names+=("$(basename "${path}" .rb)")
  done
fi

brew style "${tap}"
# Reading each formula as every platform catches one that has no download for a platform.
brew readall --aliases --os=all --arch=all "${tap}"
brew audit --strict --online --tap "${tap}"

for name in "${names[@]}"
do
  brew install "${tap}/${name}"
  brew test "${tap}/${name}"
done
