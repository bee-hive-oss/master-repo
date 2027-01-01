#!/bin/sh
# bootstrap.sh <target-dir> <repo-name>
# Copies everything under template/ into a new repo, fills in the repo name,
# and never overwrites a file that already exists. No network, no GitHub.
set -eu

usage() {
  echo "usage: bootstrap.sh <target-dir> <repo-name>" >&2
  exit 2
}

[ "$#" -eq 2 ] || usage
target=$1
name=$2
if [ -z "$target" ] || [ -z "$name" ]; then
  usage
fi

here=$(cd "$(dirname "$0")" && pwd)
src="$here/template"

if [ ! -d "$target" ]; then
  echo "bootstrap: $target does not exist or is not a folder" >&2
  exit 2
fi
if ! git -C "$target" rev-parse --git-dir >/dev/null 2>&1; then
  echo "bootstrap: $target is not a git repo" >&2
  exit 2
fi
case $name in
  *[!A-Za-z0-9._-]*)
    echo "bootstrap: the repo name may only use letters, digits, dots, dashes and underscores" >&2
    exit 2
    ;;
esac

# Refuse a repo that already has its own check runner, before copying anything.
legacy=""
[ -e "$target/check.sh" ] && legacy="$legacy check.sh"
for p in "$target"/scripts/check*; do
  [ -e "$p" ] && legacy="$legacy scripts/$(basename "$p")"
done
[ -e "$target/suites.json" ] && legacy="$legacy suites.json"
if [ -f "$target/repo-index.toml" ] && grep -q '^[[:space:]]*\[tests\]' "$target/repo-index.toml"; then
  legacy="$legacy repo-index.toml([tests])"
fi
if [ -n "$legacy" ]; then
  echo "bootstrap: refusing, this repo already has its own check runner:$legacy" >&2
  echo "bootstrap: follow docs/ADOPT-EXISTING-REPO.md in master-repo instead." >&2
  exit 3
fi

list=$(mktemp)
trap 'rm -f "$list"' EXIT
(cd "$src" && find . -type f | sed 's|^\./||' | sort) >"$list"

skipped=0
while IFS= read -r rel; do
  dest="$target/$rel"
  if [ -e "$dest" ]; then
    echo "skipped (already exists): $rel"
    skipped=$((skipped + 1))
    continue
  fi
  mkdir -p "$(dirname "$dest")"
  cp "$src/$rel" "$dest"
  if grep -q 'REPO-NAME' "$dest"; then
    tmp="$dest.bootstrap-tmp"
    sed "s/REPO-NAME/$name/g" "$dest" >"$tmp"
    cat "$tmp" >"$dest"
    rm -f "$tmp"
  fi
  echo "copied: $rel"
done <"$list"

echo
echo "Next steps:"
echo "  1. Fill in the placeholders in README.md and AGENTS.md, then add this repo's [[suites]], [modules] and [[coupled]] to repo-index.toml."
echo "  2. Commit, then push to main on Forgejo. File tickets with .forgejo/issue_template/ticket.yaml; the shared CI tests every PR."

if [ "$skipped" -gt 0 ]; then
  echo "bootstrap: $skipped file(s) already existed and were not overwritten" >&2
  exit 1
fi
