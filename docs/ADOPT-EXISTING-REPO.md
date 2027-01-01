# Adopting an existing repo into Forgejo

When an existing repo is dropped into Forgejo, it must be brought onto the same baseline as every other repo before bots work on it.

1. Inventory first, change nothing. List any `check.sh`, `scripts/check*`, `suites.json`, `[tests]` command, test workflows under `.github/`, and any laptop, machine or personal name in files.
2. Replace every per-repo runner with `[[suites]]` entries in the root `repo-index.toml` that call the same underlying commands. Suites are data: a command and the files it covers. Do not keep or add a wrapper script.
3. Do not rewrite pushed history. If history carries secrets and the repo is going public, the repo is rebuilt clean from the current tree instead.
4. Add the missing baseline files from master-repo's `template/`: `AGENTS.md`, the ticket template, the PR template, `LICENSE`, `LICENSING.md`, `SECURITY.md`, `CONTRIBUTING.md`, `.gitignore` and `.gitleaksignore`. Never overwrite a file the repo already has without a ticket.
5. Open one ticket per fix with the ticket template in `.forgejo/issue_template/ticket.yaml`.

## Why

There is one shared CI and one runner for all repos, configured only by each repo's `repo-index.toml`. A repo with its own check runner duplicates the shared CI, runs every test on every change and drifts from the rules every other repo follows.
