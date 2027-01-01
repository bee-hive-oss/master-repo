# Rust port variant

These files are added on top of `template/` for a Rust port of a GNU tool.
Replace `TOOL-NAME` with the tool's name, and copy `repo-index.toml` over the template's copy.
The GNU test suite is run as a `[[suites]]` entry in `repo-index.toml`, never through a wrapper script.
Fill in every `UNKNOWN` in `ORIGIN.md` from the official tarball before importing any upstream test.
