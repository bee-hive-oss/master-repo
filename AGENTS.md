# Agent guide for master-repo

master-repo holds the files every Forgejo repo starts from. Files under `template/` are copied into new repos.

## Rules

1. Edit only the files the ticket lists under Allowed files. Protected files (`AGENTS.md`, `LICENSE`, `.gitleaksignore`, `Containerfile`, `.forgejo/`, anything under `tests/`, any test count) change only when the ticket names them.
2. Never weaken, delete, skip or comment out a test. A new or changed test is called out in the PR body.
3. One shared CI tests every repo. This repo configures it only through the root `repo-index.toml` (`[selection]`, `[env]`, `[[suites]]`). Never add a check script (`check.sh`, `scripts/check/`, `suites.json`), a `[tests]` command, a per-repo test workflow or any other per-repo test runner. If a suite is missing, the ticket adds a `[[suites]]` entry, nothing else.
4. One runner (hive-runner) picks up tickets for every repo. Do not start another.
5. Work only on Forgejo. Never push to or call GitHub; the GitHub copy is a mirror made by a sync. If a ticket says GitHub, read it as Forgejo.
6. Tickets and PRs use the ticket template. A PR goes into `main`, its body says `Closes #N` (never `Refs #N`), and one ticket makes one PR. Never open a PR into another ticket's branch.
7. Honeypot is the sole tester. Do not run tests before pushing. No force push, no `--no-verify`, no `sudo`, no history rewrites.
8. Never print, log or commit tokens, passwords, keys or personal information. Use environment variables for secrets and `.env.example` for names only.
9. Keep the repo public-ready: no laptop or machine names (use a model number if one is needed), no private paths, no personal or identifying data.
10. No em or en dashes in tickets, PRs, docs or user-facing copy. Use commas or periods.
11. Never merge, close or delete a PR or ticket. The owner merges.
12. If something blocks the ticket, say so in the PR or ticket right away. Do not swap in other work.

Tickets use the format in .forgejo/issue_template/ticket.yaml.

## This repo

- Every edit to `template/`, `variants/` and `docs/` comes through a ticket.
- master-repo never gets a check runner of its own. Its checks are the `[[suites]]` in its root `repo-index.toml`.

## Layout

| Path | Purpose |
|------|---------|
| `template/` | Copied into every new repo |
| `variants/` | Optional add-ons for one kind of repo |
| `docs/` | Checklists for new, adopted and public repos |
| `repo-index.toml` | master-repo's own settings for the shared CI |
