# Starting a new repo on Forgejo

Follow these steps in order. Every new repo starts from master-repo, so every repo has the same layout and the same rules.

1. Create the empty repo on Forgejo and give contributors and any automation the access they need. Default branch `main`, issues and pull requests on, wiki off.
2. Clone the new repo, then run `bootstrap.sh <dir> <repo-name>` from master-repo. It copies everything under `template/` and fills in the repo name.
3. Fill in the placeholders in `README.md` and `AGENTS.md`. Add the repo's real `[[suites]]` to `repo-index.toml` (see `docs/REPO-INDEX-EXAMPLES.md`); no check script and no test workflow. Pick the license: keep `LICENSE`, or use `variants/hosted/LICENSE` for a hosted project. Add a variant from `variants/` if one fits this kind of repo.
4. Commit and push to `main`. Having `repo-index.toml` on `main` is what turns the repo on for the runner.
5. If you use a shared runner or a public mirror, add the repo there. Let the mirror sync do the copying. Keep `github = false` in `repo-index.toml` until the repo passes `docs/PUBLIC-READY.md`.
6. File the first tickets with the ticket template in `.forgejo/issue_template/ticket.yaml`.

## Never

- No check script or per-repo check runner.
- No per-repo workflow that runs tests.
- No direct GitHub work.
- No secrets, tokens or personal information in the repo.
