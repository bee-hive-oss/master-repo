# master-repo

The one place that holds what every Forgejo repo starts from. When a repo is created or dropped into Forgejo, it gets its baseline files from here, so every project has the same layout and every bot finds the same rules in the same place.

## Quick start

You need a POSIX shell and Git. From the master-repo folder, run:

```sh
sh bootstrap.sh <existing-git-repo> <repo-name>
```

The first argument is an existing folder inside a Git repository. The repo name may contain only letters, numbers, dots, dashes and underscores. The script copies `template/`, fills in the repo name and never overwrites an existing file. Then fill in the remaining placeholders in the new `README.md` and `AGENTS.md` and add the test suites to `repo-index.toml`. See [docs/NEW-REPO.md](docs/NEW-REPO.md) and [docs/ADOPT-EXISTING-REPO.md](docs/ADOPT-EXISTING-REPO.md).

### Add a variant

Read the variant's `README.md`, then copy the files you want from `variants/hosted/` or `variants/rust-port/` into the new repo. Replace the template's copy only for the files that variant says to replace, and fill in any remaining placeholders. For example, to use the license for a hosted project:

```sh
cp variants/hosted/LICENSE <existing-git-repo>/LICENSE
```

### Public mirrors

New repos created from `template/repo-index.toml` default to publishing under `bee-hive-oss` (`github = "bee-hive-oss/<repo-name>"` under `[publish]`). Change that value to your own destination, or set `github = false` to keep the repo on Forgejo only. See [docs/PUBLIC-READY.md](docs/PUBLIC-READY.md) before publishing.

## Layout

| Path | What it is |
|------|------------|
| `template/` | Everything copied into a new repo, as is. Placeholders such as `REPO-NAME` are filled in during the copy. |
| `docs/` | Checklists: starting a new repo, adopting an existing repo, and getting a repo ready to go public. |
| `variants/` | Optional add-ons for one kind of repo (for example a Rust port or a hosted project), copied on top of `template/`. |
| `bootstrap.sh` | Copies `template/` into a new repo and fills in the name. |
| `repo-index.toml`, `.forgejo/`, `README.md`, `AGENTS.md` | master-repo's own files. They are not copied. |

Rule of thumb: anything under `template/` belongs to every new repo; anything outside it belongs to master-repo itself.

## The one CI rule

Every repo is tested by one shared CI. A repo configures it only through its root `repo-index.toml` (`[selection]`, `[env]` and `[[suites]]`). No repo gets its own check runner: no check script, no `[tests]` command and no per-repo workflow that runs tests. One runner picks up tickets for every repo.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## Changing the template

Every change to master-repo comes through a ticket written with the ticket template in `.forgejo/issue_template/`, and one PR into `main` per ticket.

## The v2 layout

- `.forgejo/issue_template/ticket.yaml` is the ticket form. Every ticket has the same 5 required sections: Goal, Allowed files, Coupled invariants, Acceptance, Needs. master-repo's own copy is the canonical one, and `template/` carries the same file into every new repo.
- `[modules]` in `repo-index.toml` maps each path to what lives there and its entrypoint, so a bot can learn the repo from one file.
- `[[coupled]]` in `repo-index.toml` lists files that must change together, with a one-line rule for each group. Ticket writers copy those companion files and rules into the ticket.
- The ratchet: when the shared CI catches a cross-file miss, one `[[coupled]]` rule is added, so the same class of miss is named in the ticket before any code is written.
- `template/AGENTS.md` is short and says the shared CI is the sole tester.

## License

master-repo is licensed under AGPL-3.0-or-later. The files under `template/` and `variants/` are also available under 0BSD, and a commercial license is available. See [LICENSING.md](LICENSING.md).
