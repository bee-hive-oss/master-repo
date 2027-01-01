# Public-ready checklist

A repo passes every item below before its owner makes it public.

- No secrets, tokens, keys, passwords or EIN anywhere in the tree or its history. The `secret-scan` suite is in `repo-index.toml`.
- No personal or identifying information: no names of people who did not agree, no addresses, no IP addresses, no Wi-Fi names, and no laptop or machine names (use a model number if one is needed).
- No private paths, internal hostnames or tunnel URLs.
- `LICENSE` and `LICENSING.md` are present and agree with each other. Hosted projects use AGPL.
- `README.md`, `AGENTS.md`, `SECURITY.md` and `CONTRIBUTING.md` are present and filled in, with no `REPO-NAME` or other placeholder text left.
- Dependencies are checked: outdated or end-of-life packages and tool versions are listed and flagged in the PR, never left silent.
- If history carries secrets, rebuild the repo clean from the current tree instead of rewriting pushed history.
- `repo-index.toml` is in the suites format, with no `[tests]` table, no check script and no per-repo test workflow.
- `publish.github` is set to `bee-hive-oss/<repo>` only when the owner says go.

## Publishing master-repo

- Create the public master-repo copy from the cleaned tree as one fresh root commit. Do not carry over the old history, old branches, old tags or private issues. Do not rewrite the existing private history.
- Keep root `repo-index.toml` `[publish] github = false` in the private repo. Set it to `bee-hive-oss/master-repo` only for the fresh public copy when the owner says go, after confirming the mirror cannot publish the old history.
