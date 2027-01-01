#!/bin/sh
# Template rules: keeps template/ and variants/ free of per-repo runners, machine names and dashes.
# Run from the repo root: sh tests/test-template-rules.sh
set -u
pass=0
fail=0
set -- template variants
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

ok() { pass=$((pass + 1)); }
bad() { fail=$((fail + 1)); echo "FAIL: $1"; }

# 1. No per-repo check runner files.
found=$(find "$@" \( -name check.sh -o -name suites.json -o -path '*/scripts/check*' \) -print 2>/dev/null)
if [ -n "$found" ]; then bad "per-repo check runner files: $found"; else ok; fi

# 2. No [tests] table in any repo-index.toml.
found=$(find "$@" -name repo-index.toml -exec grep -l '^[[:space:]]*\[tests\]' {} + 2>/dev/null)
if [ -n "$found" ]; then bad "[tests] table in: $found"; else ok; fi

# 3. No workflow folder.
found=$(find "$@" -type d -path '*/.github/workflows' -print 2>/dev/null)
if [ -n "$found" ]; then bad "workflow folder: $found"; else ok; fi

# 4. No machine names from tests/machine-names.txt (blank lines skipped).
if [ -f tests/machine-names.txt ]; then
  grep -v '^[[:space:]]*$' tests/machine-names.txt >"$tmp" || true
  if [ -s "$tmp" ]; then
    found=$(grep -r -i -l -F -f "$tmp" "$@" 2>/dev/null)
    if [ -n "$found" ]; then bad "machine name found in: $found"; else ok; fi
  else
    ok
  fi
else
  bad "tests/machine-names.txt is missing"
fi

# 5. No em or en dashes.
printf '\342\200\223\n\342\200\224\n' >"$tmp"
found=$(grep -r -l -F -f "$tmp" "$@" 2>/dev/null)
if [ -n "$found" ]; then bad "em or en dash in: $found"; else ok; fi

# 6. No "Refs #", except warning lines that tell the reader never to use it.
found=$(grep -r -n -F 'Refs #' "$@" 2>/dev/null | grep -v -i 'never')
if [ -n "$found" ]; then bad "Refs # found: $found"; else ok; fi

# 7. Required template files are present.
for f in template/repo-index.toml template/AGENTS.md template/LICENSE template/LICENSING.md \
  template/README.md template/SECURITY.md template/CONTRIBUTING.md template/.gitignore \
  template/.gitleaksignore template/.forgejo/issue_template/ticket.yaml \
  template/.forgejo/pull_request_template.md; do
  if [ -f "$f" ]; then ok; else bad "missing $f"; fi
done

# 8. The ticket form has the 5 required sections, each marked required.
form=template/.forgejo/issue_template/ticket.yaml
for label in "Goal" "Allowed files" "Coupled invariants" "Acceptance" "Needs"; do
  if [ -f "$form" ] && awk -v want="label: $label" '
    /^[[:space:]]*-[[:space:]]*type:/ { if (seen && req) found=1; seen=0; req=0 }
    { line=$0; sub(/^[[:space:]]+/, "", line) }
    line == want { seen=1 }
    seen && line == "required: true" { req=1 }
    END { if (seen && req) found=1; exit !found }
  ' "$form"; then ok; else bad "ticket.yaml is missing required field: $label"; fi
done

# 9. The legacy ticket.md templates are gone, so the New Issue chooser shows only the YAML form.
for f in .forgejo/issue_template/ticket.md template/.forgejo/issue_template/ticket.md; do
  if [ -e "$f" ]; then bad "legacy template still present: $f"; else ok; fi
done

# 10. template/AGENTS.md forbids Draft and WIP PRs and keeps Honeypot as the sole tester.
agents=template/AGENTS.md
if [ -f "$agents" ] && grep -q 'Draft' "$agents" && grep -q 'WIP:' "$agents"; then ok; else bad "template/AGENTS.md does not forbid Draft/WIP PRs"; fi
if [ -f "$agents" ] && grep -q 'Honeypot is the sole tester' "$agents"; then ok; else bad "template/AGENTS.md does not keep Honeypot as the sole tester"; fi

if [ "$fail" -gt 0 ]; then
  echo "FAIL $fail of $((pass + fail))"
  exit 1
fi
echo "PASS $pass"
