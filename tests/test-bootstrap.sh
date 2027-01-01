#!/bin/sh
# Tests for bootstrap.sh. Run from the repo root: sh tests/test-bootstrap.sh
set -u
root=$(pwd)
pass=0
fail=0
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

ok() { pass=$((pass + 1)); echo "ok: $1"; }
bad() { fail=$((fail + 1)); echo "FAIL: $1"; }

newrepo() {
  d="$work/$1"
  mkdir -p "$d"
  git -C "$d" init -q
  echo "$d"
}

# 1. Missing arguments are refused.
if sh "$root/bootstrap.sh" >/dev/null 2>&1; then bad "missing arguments"; else ok "missing arguments refused"; fi

# 2. A bad repo name is refused.
d=$(newrepo badname)
if sh "$root/bootstrap.sh" "$d" 'bad name!' >/dev/null 2>&1; then bad "bad repo name"; else ok "bad repo name refused"; fi

# 3. A folder that is not a git repo is refused.
mkdir -p "$work/plain"
if sh "$root/bootstrap.sh" "$work/plain" demo >/dev/null 2>&1; then bad "non-git target"; else ok "non-git target refused"; fi

# 4. A clean target gets every file under template/.
d=$(newrepo clean)
if sh "$root/bootstrap.sh" "$d" demo-tool >/dev/null 2>&1; then ok "clean run exits 0"; else bad "clean run exit code"; fi
want=$(cd "$root/template" && find . -type f | sort)
got=$(cd "$d" && find . -path ./.git -prune -o -type f -print | sort)
if [ "$want" = "$got" ]; then ok "every template file copied"; else bad "copied file list differs"; fi

# 5. REPO-NAME no longer appears, and the name is filled in.
if grep -r -q 'REPO-NAME' --exclude-dir=.git "$d"; then bad "REPO-NAME left behind"; else ok "REPO-NAME replaced"; fi
if grep -q 'demo-tool' "$d/repo-index.toml"; then ok "repo name filled in"; else bad "repo name missing from repo-index.toml"; fi

# 6. An existing file is not overwritten, and the exit is non-zero.
d=$(newrepo existing)
echo "keep me" >"$d/repo-index.toml"
if sh "$root/bootstrap.sh" "$d" demo >/dev/null 2>&1; then bad "existing file run exited 0"; else ok "existing file run exits non-zero"; fi
if [ "$(cat "$d/repo-index.toml")" = "keep me" ]; then ok "existing file kept"; else bad "existing file overwritten"; fi

# 7. A target with check.sh is refused and nothing is copied.
d=$(newrepo legacy)
echo "#!/bin/sh" >"$d/check.sh"
if sh "$root/bootstrap.sh" "$d" demo >/dev/null 2>&1; then bad "check.sh target accepted"; else ok "check.sh target refused"; fi
if [ -e "$d/repo-index.toml" ]; then bad "files copied into a refused target"; else ok "nothing copied into a refused target"; fi

# 8. A target whose repo-index.toml has a [tests] table is refused.
d=$(newrepo legacytoml)
printf '[tests]\ncommand = "x"\n' >"$d/repo-index.toml"
if sh "$root/bootstrap.sh" "$d" demo >/dev/null 2>&1; then bad "[tests] target accepted"; else ok "[tests] target refused"; fi

if [ "$fail" -gt 0 ]; then
  echo "FAIL $fail of $((pass + fail))"
  exit 1
fi
echo "PASS $pass"
