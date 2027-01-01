# Security

## Reporting a vulnerability

Please report security problems in **master-repo** privately, not in a public issue. Use the repository's private vulnerability reporting on its public mirror: open the **Security** tab, then **Report a vulnerability**. Reports go to the maintainer, Bee.

- **Do not** post exploit details, credentials, or anyone's personal data in issues or pull requests.
- Say which version or commit you used and how to reproduce the problem.

## What counts

- A way to make the project do something its docs say it blocks.
- Credentials or personal data committed anywhere in the repository.
- A rule, doc or default that tells someone to leak secrets or skip safety checks.

The repo owner adds items that are specific to this project.

## Secrets in the repository

Do not commit API keys, tokens, passwords, or deploy keys. Test values must be clearly fake. The shared CI scans every change for secrets.

## Supported versions

Fixes land on `main`.
