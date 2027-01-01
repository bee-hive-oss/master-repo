# repo-index.toml suite examples

Copy the block for your stack into the repo's `repo-index.toml`, under the `secret-scan` suite that every repo keeps. Each suite is a command plus the files it covers. `setup = true` marks a step that runs before the suites, and `env = { ... }` adds environment values to one suite.

## Node

```toml
[[suites]]
name = "setup-install"
setup = true
run = "npm ci"
files = ["package.json", "package-lock.json"]

[[suites]]
name = "unit"
run = "node --test"
files = ["src/**", "tests/**", "package.json", "package-lock.json"]
```

The shared CI runs these suites and picks which ones to run from the changed files. Do not wrap them in a script.

## Python

```toml
[[suites]]
name = "unit"
run = "python -m unittest discover"
files = ["**/*.py"]
```

The shared CI runs these suites and picks which ones to run from the changed files. Do not wrap them in a script.

## Rust

```toml
[[suites]]
name = "clippy"
run = "cargo clippy --all-targets -- -D warnings"
files = ["src/**", "Cargo.toml", "Cargo.lock", "tests/**"]

[[suites]]
name = "cargo-test"
run = "cargo test"
files = ["src/**", "Cargo.toml", "Cargo.lock", "tests/**"]
```

The shared CI runs these suites and picks which ones to run from the changed files. Do not wrap them in a script.

## Docs only repo

```toml
[[suites]]
name = "secret-scan"
always = true
builtin = "secret-scan"
```

A docs only repo keeps just the always `secret-scan` suite. The shared CI runs these suites and picks which ones to run from the changed files. Do not wrap them in a script.
