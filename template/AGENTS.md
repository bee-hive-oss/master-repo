# Agent guide for REPO-NAME

One-line description of this repo.

## Rules

1. Edit only the files the ticket lists under Allowed files. Protected files (`AGENTS.md`, `LICENSE`, `.gitleaksignore`, `Containerfile`, `.forgejo/`, anything under `tests/`, any test count) change only when the ticket names them.
2. Never weaken, delete, skip or comment out a test.
3. Honeypot is the sole tester. Do not run tests before pushing, and do not install packages. Running an already-installed formatter such as `cargo fmt` is allowed. Never add a per-repo check runner, check script, `[tests]` command or test workflow.
4. Read `repo-index.toml` before editing: `[modules]` maps each path to its job, `[[coupled]]` lists companion files and invariants, and `[[suites]]` lists what Honeypot runs.
5. Tickets use the 5 sections of `.forgejo/issue_template/ticket.yaml`: Goal, Allowed files, Coupled invariants, Acceptance, Needs. A PR goes into `main`, its body says `Closes #N` (never `Refs #N`), and one ticket makes one PR. Never open a Draft PR or use a `WIP:` prefix, because Honeypot ignores draft and WIP pull requests.
6. Honeypot automerges every PR that passes. Never merge, close or delete a PR or ticket yourself.
7. Work only on Forgejo, never GitHub. Author commits as `Bee <bee@localhost>`, with no legal name. No force push, no `--no-verify`, no `sudo`, no history rewrites.
8. Never print, log or commit secrets or personal data. No machine names or private paths. No em or en dashes.
9. When Honeypot catches a cross-file miss, add one `[[coupled]]` rule to `repo-index.toml` so the next ticket names it up front.
10. If something blocks the ticket, say so in the PR or ticket right away. Do not swap in other work.

