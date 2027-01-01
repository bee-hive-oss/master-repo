"""Checks for master-repo's tracked content. Run from the repo root:
python3 -W error -m unittest discover -s tests -p test_repo_checks.py -v
"""

from __future__ import annotations

import copy
import os
import posixpath
import re
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import yaml

ROOT = Path(__file__).resolve().parents[1]
TICKET_FORMS = (
    ".forgejo/issue_template/ticket.yaml",
    "template/.forgejo/issue_template/ticket.yaml",
)
CONFIG_FORMS = (
    ".forgejo/issue_template/config.yaml",
    "template/.forgejo/issue_template/config.yaml",
)
SECTIONS = (
    ("goal", "Goal"),
    ("allowed_files", "Allowed files"),
    ("invariants", "Coupled invariants"),
    ("acceptance", "Acceptance"),
    ("needs", "Needs"),
)
REQUIRED_INDEXES = (
    "repo-index.toml",
    "template/repo-index.toml",
    "variants/rust-port/repo-index.toml",
)


def git(root: Path, *args: str) -> bytes:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    return subprocess.run(
        ["git", "-C", str(root), *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
    ).stdout


def tracked_files(root: Path) -> list[str]:
    if not (root / ".git").exists():
        raise AssertionError(f"{root}: no git metadata")
    try:
        raw = git(root, "ls-files", "-z")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise AssertionError(f"{root}: cannot list tracked files: {type(exc).__name__}") from exc
    files = [os.fsdecode(p) for p in raw.split(b"\0") if p]
    if not files:
        raise AssertionError(f"{root}: no tracked files")
    return files


def read_bytes(root: Path, name: str) -> bytes:
    path = root / name
    if path.is_symlink():
        return os.fsencode(os.readlink(path))
    return path.read_bytes()


class StrictLoader(yaml.SafeLoader):
    pass


def unique_mapping(loader: StrictLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in result
        except TypeError as exc:
            raise ValueError("unhashable YAML key") from exc
        if duplicate:
            raise ValueError(f"duplicate YAML key: {key!r}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


def load_mapping(root: Path, name: str) -> dict:
    docs = list(yaml.load_all(read_bytes(root, name).decode("utf-8"), Loader=StrictLoader))
    if len(docs) != 1:
        raise ValueError("expected exactly one YAML document")
    if not isinstance(docs[0], dict):
        raise ValueError("YAML root is not a mapping")
    return docs[0]


def check_tickets(root: Path) -> list[str]:
    errors = []
    forms = []
    for name in (*TICKET_FORMS, *CONFIG_FORMS):
        try:
            doc = load_mapping(root, name)
        except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError) as exc:
            errors.append(f"{name}: cannot parse: {exc}")
            continue
        if name not in TICKET_FORMS:
            continue
        forms.append(doc)
        body = doc.get("body")
        if not isinstance(body, list) or len(body) != len(SECTIONS):
            errors.append(f"{name}: body must contain exactly {len(SECTIONS)} sections")
            continue
        for pos, (entry, (want_id, want_label)) in enumerate(zip(body, SECTIONS), 1):
            if not isinstance(entry, dict):
                errors.append(f"{name}: section {pos} is not a mapping")
                continue
            attrs = entry.get("attributes")
            validations = entry.get("validations")
            if entry.get("type") != "textarea":
                errors.append(f"{name}: section {pos} is not a textarea")
            if entry.get("id") != want_id:
                errors.append(f"{name}: section {pos} id must be {want_id!r}")
            if not isinstance(attrs, dict) or attrs.get("label") != want_label:
                errors.append(f"{name}: section {pos} label must be {want_label!r}")
            if not isinstance(validations, dict) or validations.get("required") is not True:
                errors.append(f"{name}: section {pos} must be required: true")
    if len(forms) == 2 and forms[0] != forms[1]:
        errors.append(f"{TICKET_FORMS[0]}: differs from {TICKET_FORMS[1]}")
    return errors


def blank(text: str) -> str:
    return "".join("\n" if c == "\n" else " " for c in text)


def mask_code(text: str) -> str:
    out = []
    fence = None
    for line in text.splitlines(keepends=True):
        if fence is not None:
            out.append(blank(line))
            close = re.match(r"^ {0,3}(\x60{3,}|~{3,})[ \t]*\r?\n?$", line)
            if close and close.group(1)[0] == fence[0] and len(close.group(1)) >= len(fence):
                fence = None
            continue
        opening = re.match(r"^ {0,3}(\x60{3,}|~{3,})(.*)$", line.rstrip("\r\n"))
        if opening and not (opening.group(1)[0] == chr(96) and chr(96) in opening.group(2)):
            fence = opening.group(1)
            out.append(blank(line))
        else:
            out.append(line)
    chars = list("".join(out))
    runs = list(re.finditer(chr(96) + "+", "".join(chars)))
    i = 0
    while i < len(runs):
        run = runs[i]
        j = i + 1
        while j < len(runs) and len(runs[j].group()) != len(run.group()):
            j += 1
        if j < len(runs) and not escaped(text, run.start()):
            for k in range(run.start(), runs[j].end()):
                if chars[k] != "\n":
                    chars[k] = " "
            i = j + 1
        else:
            i += 1
    return "".join(chars)


def escaped(text: str, pos: int) -> bool:
    count = 0
    pos -= 1
    while pos >= 0 and text[pos] == "\\":
        count += 1
        pos -= 1
    return count % 2 == 1


def normalize_label(label: str) -> str:
    return " ".join(label.split()).casefold()


def skip_space(text: str, pos: int) -> int:
    while pos < len(text) and text[pos].isspace():
        pos += 1
    return pos


def parse_destination(text: str, pos: int) -> tuple[str, int] | None:
    if pos < len(text) and text[pos] == "<":
        end = pos + 1
        while end < len(text) and text[end] not in ">\n":
            end += 1
        if end >= len(text) or text[end] != ">":
            return None
        return text[pos + 1:end], end + 1
    start = pos
    depth = 0
    while pos < len(text):
        c = text[pos]
        if c == "\\" and pos + 1 < len(text):
            pos += 2
            continue
        if c.isspace():
            break
        if c == "(":
            depth += 1
        elif c == ")":
            if depth == 0:
                break
            depth -= 1
        pos += 1
    return text[start:pos], pos


TITLE = re.compile(r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\((?:\\.|[^()\\])*\))""", re.S)


def parse_inline_tail(text: str, pos: int) -> tuple[str, int] | None:
    """Parse an inline link after its opening parenthesis at pos - 1."""
    pos = skip_space(text, pos)
    parsed = parse_destination(text, pos)
    if parsed is None:
        return None
    dest, end = parsed
    after = skip_space(text, end)
    if after > end:
        title = TITLE.match(text, after)
        if title:
            after = skip_space(text, title.end())
    if after < len(text) and text[after] == ")":
        return dest, after + 1
    return None


def markdown_links(text: str) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Return (links, undefined reference labels), each with a line number."""
    masked = mask_code(text)

    def line_of(pos: int) -> int:
        return text.count("\n", 0, pos) + 1

    links: list[tuple[int, str]] = []
    undefined: list[tuple[int, str]] = []
    definitions: dict[str, str] = {}
    chars = list(masked)
    definition = re.compile(r"^ {0,3}\[([^\]\n]+)\]:[ \t]*(?:\r?\n[ \t]*)?", re.M)
    offset = 0
    for match in definition.finditer(masked):
        if match.start() < offset:
            continue
        label = match.group(1)
        if label.startswith("^"):
            continue
        parsed = parse_destination(masked, match.end())
        if parsed is None:
            continue
        dest, end = parsed
        definitions.setdefault(normalize_label(label), dest)
        links.append((line_of(match.start()), dest))
        end_line = masked.find("\n", end)
        if end_line < 0:
            end_line = len(masked)
        for k in range(match.start(), end_line):
            chars[k] = " "
        offset = end_line
    masked = "".join(chars)

    stack: list[int] = []
    consumed = -1
    i = 0
    while i < len(masked):
        c = masked[i]
        if c == "[" and not escaped(masked, i):
            stack.append(i)
        elif c == "]" and stack and not escaped(masked, i):
            start = stack.pop()
            inner = masked[start + 1:i]
            nxt = i + 1
            if nxt < len(masked) and masked[nxt] == "(":
                parsed = parse_inline_tail(masked, nxt + 1)
                if parsed is not None:
                    dest, end = parsed
                    links.append((line_of(start), dest))
                    # Skip destination text, but keep any nested links already found.
                    i = end
                    continue
            elif i == consumed:
                pass
            elif nxt < len(masked) and masked[nxt] == "[":
                close = masked.find("]", nxt + 1)
                if close >= 0 and "[" not in masked[nxt + 1:close]:
                    ref = masked[nxt + 1:close] or inner
                    key = normalize_label(ref)
                    if key in definitions:
                        links.append((line_of(start), definitions[key]))
                    else:
                        undefined.append((line_of(start), ref))
                    consumed = close
            elif normalize_label(inner) in definitions:
                links.append((line_of(start), definitions[normalize_label(inner)]))
        i += 1
    return links, undefined


def resolve(source: str, path: str) -> str | None:
    parts = [] if path.startswith("/") else [p for p in posixpath.dirname(source).split("/") if p]
    for part in path.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


class FileSet:
    def __init__(self, files):
        self.files = set(files)
        self.dirs = {""}
        for name in self.files:
            parent = posixpath.dirname(name)
            while parent:
                self.dirs.add(parent)
                parent = posixpath.dirname(parent)

    def has(self, path: str) -> bool:
        return path in self.files or path in self.dirs


SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def check_links(root: Path) -> list[str]:
    files = tracked_files(root)
    tree = FileSet(files)
    overlays: dict[str, FileSet] = {}
    errors = []
    for name in files:
        if not name.endswith(".md"):
            continue
        try:
            text = read_bytes(root, name).decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{name}: cannot read: {type(exc).__name__}")
            continue
        links, undefined = markdown_links(text)
        for line, label in undefined:
            errors.append(f"{name}:{line}: undefined reference [{label}]")
        for line, dest in links:
            dest = re.sub(r"\\([!-/:-@\[-\x60{-~])", r"\1", dest)
            if dest.startswith("//") or SCHEME.match(dest):
                continue
            path = re.split(r"[#?]", dest, maxsplit=1)[0]
            if not path:
                continue
            path = unquote(path)
            where = f"{name}:{line}: {dest}"
            target = resolve(name, path)
            if target is None:
                errors.append(f"{where}: link escapes the repository")
                continue
            if path.startswith("/") and name.startswith("template/"):
                # A root-relative link in the copied template refers to the generated repo.
                target = "template/" + target if target else "template"
            if name.startswith("template/"):
                if target != "template" and not target.startswith("template/"):
                    errors.append(f"{where}: template link leaves template/")
                    continue
            found = tree.has(target)
            variant = re.match(r"^(variants/(?:hosted|rust-port)/)(.*)$", name)
            if variant and not found:
                prefix, inner = variant.groups()
                if prefix not in overlays:
                    combined = [f[len("template/"):] for f in files if f.startswith("template/")]
                    combined += [f[len(prefix):] for f in files if f.startswith(prefix)]
                    overlays[prefix] = FileSet(combined)
                virtual = resolve(inner, path)
                found = virtual is not None and overlays[prefix].has(virtual)
            if not found:
                errors.append(f"{where}: target does not exist")
    return errors


def check_dashes(root: Path) -> list[str]:
    errors = []
    for name in tracked_files(root):
        try:
            data = read_bytes(root, name)
        except OSError as exc:
            errors.append(f"{name}: cannot read: {type(exc).__name__}")
            continue
        if b"\0" in data:
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"{name}: not valid UTF-8")
            continue
        for number, line in enumerate(text.split("\n"), 1):
            if chr(0x2013) in line or chr(0x2014) in line:
                errors.append(f"{name}:{number}: em or en dash")
    return errors


def glob_to_regex(pattern: str) -> re.Pattern:
    """Same glob rules as Honeypot's suite selection."""
    out = []
    i = 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def match_module(key: str, files: list[str]) -> list[str]:
    if key.endswith("/"):
        prefix = glob_to_regex(key.rstrip("/")).pattern
        regex = re.compile(prefix[:-2] + r"/.*\Z")
        return [f for f in files if regex.match(f)]
    regex = glob_to_regex(key)
    return [f for f in files if regex.match(f)]


def invalid_key(key: str) -> str | None:
    if not key or key.startswith("/") or "\\" in key or re.match(r"^[A-Za-z]:", key):
        return "must be a relative repository path"
    if ".." in key.split("/"):
        return "must not contain .."
    return None


def check_index(root: Path) -> list[str]:
    files = tracked_files(root)
    errors = []
    indexes = sorted({f for f in files if posixpath.basename(f) == "repo-index.toml"} | set(REQUIRED_INDEXES))
    parsed = {}
    for name in indexes:
        if name not in files:
            errors.append(f"{name}: index is missing")
            continue
        try:
            doc = tomllib.loads(read_bytes(root, name).decode("utf-8"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
            errors.append(f"{name}: cannot parse: {exc}")
            continue
        parsed[name] = doc
        suites = doc.get("suites")
        if not isinstance(suites, list) or not suites or not all(isinstance(s, dict) for s in suites):
            errors.append(f"{name}: [[suites]] must be a non-empty list of tables")

    root_doc = parsed.get("repo-index.toml")
    if root_doc is None:
        return errors
    modules = root_doc.get("modules")
    if not isinstance(modules, dict) or not modules:
        errors.append("repo-index.toml: [modules] must be a non-empty mapping")
        modules = {}
    mapped: set[str] = set()
    for key, value in modules.items():
        problem = invalid_key(key)
        if problem:
            errors.append(f"repo-index.toml: module {key!r} {problem}")
            continue
        if re.fullmatch(r"[*?/]+", key):
            errors.append(f"repo-index.toml: module {key!r} is a catch-all pattern")
            continue
        if not isinstance(value, str) or not value.strip():
            errors.append(f"repo-index.toml: module {key!r} needs a non-empty description")
        hits = match_module(key, files)
        if not hits:
            errors.append(f"repo-index.toml: module {key!r} matches no tracked file")
        mapped.update(hits)
    for name in files:
        if name not in mapped:
            errors.append(f"{name}: not mapped by [modules] in repo-index.toml")

    coupled = root_doc.get("coupled", [])
    if not isinstance(coupled, list):
        errors.append("repo-index.toml: [[coupled]] must be a list")
        coupled = []
    for pos, entry in enumerate(coupled, 1):
        where = f"repo-index.toml: coupled entry {pos}"
        if not isinstance(entry, dict):
            errors.append(f"{where} is not a table")
            continue
        rule = entry.get("rule")
        if not isinstance(rule, str) or not rule.strip():
            errors.append(f"{where} needs a non-empty rule")
        group = entry.get("files")
        if not isinstance(group, list) or not group:
            errors.append(f"{where} needs a non-empty files list")
            continue
        for key in group:
            if not isinstance(key, str) or invalid_key(key):
                errors.append(f"{where} has invalid path {key!r}")
            elif not match_module(key, files):
                errors.append(f"{where}: {key!r} matches no tracked file")
    return errors


class Fixture:
    def __init__(self, test: unittest.TestCase):
        tmp = tempfile.TemporaryDirectory(prefix="master-repo-test-")
        test.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        git(self.root, "init", "-q")

    def write(self, name: str, data: str | bytes = "", track: bool = True) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
        if track:
            git(self.root, "add", "-f", "--", name)


INDEX = '[[suites]]\nname = "secret-scan"\nalways = true\nbuiltin = "secret-scan"\n'


class RepoChecks(unittest.TestCase):
    def assertClean(self, errors):
        self.assertEqual(errors, [])

    def assertReported(self, errors, name):
        self.assertTrue(
            any(e.startswith(name + ":") for e in errors),
            f"expected an error for {name}, got {errors!r}",
        )

    def ticket_fixture(self) -> tuple[Fixture, dict]:
        fx = Fixture(self)
        for name in (*TICKET_FORMS, *CONFIG_FORMS):
            fx.write(name, read_bytes(ROOT, name))
        return fx, load_mapping(ROOT, TICKET_FORMS[0])

    def write_forms(self, fx: Fixture, doc: dict) -> None:
        for name in TICKET_FORMS:
            fx.write(name, yaml.safe_dump(doc, sort_keys=False, allow_unicode=True))

    def index_fixture(self) -> Fixture:
        fx = Fixture(self)
        for name in REQUIRED_INDEXES:
            fx.write(name, INDEX)
        fx.write("a/README.md", "")
        self.set_modules(fx, {
            **{name: "Index" for name in REQUIRED_INDEXES},
            "a/": "Documents",
        })
        return fx

    def set_modules(self, fx: Fixture, modules: dict, coupled=None) -> None:
        import json
        lines = ["[modules]"]
        for key, value in modules.items():
            lines.append(f"{json.dumps(key)} = {json.dumps(value)}")
        for entry in coupled or []:
            lines += ["", "[[coupled]]",
                      f"files = {json.dumps(entry['files'])}",
                      f"rule = {json.dumps(entry['rule'])}"]
        fx.write("repo-index.toml", "\n".join(lines) + "\n\n" + INDEX)

    def test_ticket_templates_valid(self):
        self.assertClean(check_tickets(ROOT))

    def test_ticket_template_rejects_invalid(self):
        fx, original = self.ticket_fixture()
        self.assertClean(check_tickets(fx.root))
        for name in TICKET_FORMS:
            for label, bad in (
                ("malformed", "body: [\n"),
                ("empty", ""),
                ("list", "- one\n- two\n"),
                ("multiple", "name: a\n---\nname: b\n"),
                ("duplicate", yaml.safe_dump(original, sort_keys=False) + "name: duplicate\n"),
            ):
                with self.subTest(form=name, case=label):
                    fx.write(name, bad)
                    self.assertReported(check_tickets(fx.root), name)
                    self.write_forms(fx, original)

            def change(fn):
                doc = copy.deepcopy(original)
                fn(doc["body"])
                self.write_forms(fx, doc)
                self.assertReported(check_tickets(fx.root), name)
                self.write_forms(fx, original)

            changes = {
                "missing section": lambda b: b.pop(2),
                "renamed section": lambda b: b[0]["attributes"].update(label="Other"),
                "reordered sections": lambda b: b.reverse(),
                "extra section": lambda b: b.append(copy.deepcopy(b[0])),
                "wrong id": lambda b: b[1].update(id="other"),
                "required false": lambda b: b[2]["validations"].update(required=False),
                "required missing": lambda b: b[2]["validations"].pop("required"),
                "required string": lambda b: b[2]["validations"].update(required="true"),
            }
            for label, fn in changes.items():
                with self.subTest(form=name, case=label):
                    change(fn)

        different = copy.deepcopy(original)
        different["name"] = "Different"
        fx.write(TICKET_FORMS[1], yaml.safe_dump(different, sort_keys=False))
        self.assertReported(check_tickets(fx.root), TICKET_FORMS[0])
        self.write_forms(fx, original)

        for name in CONFIG_FORMS:
            saved = read_bytes(fx.root, name)
            for bad in ("- item\n", "broken: [\n", ""):
                with self.subTest(config=name, content=bad):
                    fx.write(name, bad)
                    self.assertReported(check_tickets(fx.root), name)
            fx.write(name, saved)
        self.assertClean(check_tickets(fx.root))

    def test_relative_markdown_links_resolve(self):
        self.assertClean(check_links(ROOT))

    def test_markdown_links_reject_broken(self):
        cases = {
            "missing file": "[x](missing.md)",
            "wrong case": "[x](docs/Target.md)",
            "wrong case directory": "[x](Docs/)",
            "missing image": "![x](docs/missing.png)",
            "undefined full reference": "[x][unknown]",
            "undefined collapsed reference": "[unknown][]",
            "missing definition": "[x][ref]\n\n[ref]: missing.md",
            "unused missing definition": "[ref]: missing.md",
            "escape root": "[x](../outside.md)",
            "encoded escape": "[x](%2e%2e/outside.md)",
            "untracked target": "[x](untracked.md)",
            "titled missing target": '[x](missing.md "Title")',
            "angle missing target": "[x](<missing file.md>)",
        }
        for label, content in cases.items():
            with self.subTest(case=label):
                fx = Fixture(self)
                fx.write("docs/target.md", "target")
                fx.write("untracked.md", "untracked", track=False)
                fx.write("README.md", "# Heading\n\n" + content + "\n")
                errors = check_links(fx.root)
                self.assertReported(errors, "README.md")
                if label == "missing definition":
                    self.assertEqual(errors, ["README.md:5: missing.md: target does not exist",
                                              "README.md:3: missing.md: target does not exist"])
                elif label != "unused missing definition":
                    self.assertTrue(all(e.startswith("README.md:3:") for e in errors), errors)
        fx = Fixture(self)
        fx.write("variants/rust-port/README.md", "[x](missing.md)")
        fx.write("template/AGENTS.md", "")
        self.assertReported(check_links(fx.root), "variants/rust-port/README.md")

    def test_markdown_links_accept_valid(self):
        fx = Fixture(self)
        fx.write("README.md", "")
        fx.write("docs/a file.md", "")
        fx.write("docs/paren(1).md", "")
        fx.write("docs/image.png", b"\x89PNG\0")
        tick = chr(96)
        fx.write("docs/guide.md", "\n".join([
            "[parent](../README.md)",
            "[directory](../docs/)",
            "[root](..)",
            "[encoded](a%20file.md)",
            "[angle](<a file.md>)",
            '[title](paren(1).md "A title")',
            "[single title](../README.md 'A title')",
            "[fragment](../README.md#heading)",
            "[query](../README.md?plain=1#heading)",
            "[local](#heading)",
            "![image](image.png)",
            "[![nested](image.png)](../README.md)",
            "[external](https://example.com/missing)",
            "[mail](mailto:someone@example.com)",
            "[protocol](//example.com/missing)",
            "[full][My Ref] [my ref][] [My Ref]",
            "",
            "[my ref]: <a file.md> \"Title\"",
            "",
            f"Inline {tick}[x](missing.md){tick} and {tick}{tick}[y](also.md){tick}{tick}.",
            tick * 3 + "md",
            "[x](missing.md)",
            "[x][undefined]",
            tick * 3,
            "~~~",
            "![x](missing.png)",
            "~~~",
            "",
        ]))
        fx.write("template/AGENTS.md", "[home](README.md) [dir](.forgejo/)")
        fx.write("template/README.md", "")
        fx.write("template/.forgejo/config.yaml", "")
        fx.write("variants/hosted/README.md", "[overlay](AGENTS.md) [own](LICENSE)")
        fx.write("variants/hosted/LICENSE", "")
        fx.write("variants/rust-port/README.md", "[overlay](.forgejo/) [actual](../../README.md)")
        self.assertClean(check_links(fx.root))

        fx.write("variants/rust-port/nested/doc.md", "[parent](../AGENTS.md)")
        self.assertClean(check_links(fx.root))

        fx.write("template/AGENTS.md", "[outside](../README.md)")
        self.assertReported(check_links(fx.root), "template/AGENTS.md")

    def test_tracked_text_has_no_dashes(self):
        self.assertClean(check_dashes(ROOT))

    def test_dashes_rejects_each_dash(self):
        for codepoint in (0x2013, 0x2014):
            for name in (".hidden", "nested/deeper/file.md", ".folder/LICENSE"):
                with self.subTest(codepoint=hex(codepoint), file=name):
                    fx = Fixture(self)
                    fx.write(name, "first\nsecond " + chr(codepoint) + " third\nfourth\n")
                    self.assertEqual(check_dashes(fx.root), [f"{name}:2: em or en dash"])

    def test_dashes_accepts_hyphens_binary_and_untracked(self):
        fx = Fixture(self)
        dash = chr(0x2014)
        fx.write("README.md", "well-known - text -- more\n")
        fx.write("empty.txt", "")
        fx.write("image.bin", b"\0\xff" + dash.encode("utf-8"))
        fx.write(".cache/ci/file.txt", dash, track=False)
        fx.write("untracked.md", dash, track=False)
        self.assertClean(check_dashes(fx.root))
        fx.write("bad.txt", b"\xff\xfe text")
        self.assertEqual(check_dashes(fx.root), ["bad.txt: not valid UTF-8"])

    def test_repo_index_maps_every_tracked_file(self):
        self.assertClean(check_index(ROOT))

    def test_repo_index_rejects_invalid(self):
        for name in REQUIRED_INDEXES:
            with self.subTest(invalid=name):
                fx = self.index_fixture()
                self.assertClean(check_index(fx.root))
                fx.write(name, "[broken\n")
                self.assertReported(check_index(fx.root), name)

        for name in REQUIRED_INDEXES:
            with self.subTest(no_suites=name):
                fx = self.index_fixture()
                fx.write(name, "")
                self.assertReported(check_index(fx.root), name)

        base = {**{name: "Index" for name in REQUIRED_INDEXES}, "a/": "Documents"}
        cases = [
            ("stale.md", "Missing", "module 'stale.md' matches no tracked file"),
            ("a/", " ", "needs a non-empty description"),
            ("**", "Everything", "catch-all"),
            ("**/*", "Everything", "catch-all"),
            ("/absolute", "Absolute", "relative repository path"),
            ("a/../a/", "Parent", "must not contain .."),
        ]
        for key, value, expected in cases:
            with self.subTest(module=key):
                fx = self.index_fixture()
                self.set_modules(fx, {**base, key: value})
                errors = check_index(fx.root)
                self.assertTrue(any(expected in e for e in errors), errors)

        fx = self.index_fixture()
        fx.write(".hidden", "")
        self.assertReported(check_index(fx.root), ".hidden")
        self.set_modules(fx, {**base, ".hidden": "Hidden file"})
        self.assertClean(check_index(fx.root))

        fx.write("a/nested/x.md", "")
        self.set_modules(fx, {**{n: "Index" for n in REQUIRED_INDEXES}, "a/*.md": "Markdown"})
        self.assertReported(check_index(fx.root), "a/nested/x.md")
        self.set_modules(fx, {**{n: "Index" for n in REQUIRED_INDEXES}, "a/**/*.md": "Markdown",
                                  ".hidden": "Hidden file"})
        self.assertClean(check_index(fx.root))

        fx = self.index_fixture()
        self.set_modules(fx, base, [{"files": ["a/", "missing.md"], "rule": "Together"}])
        self.assertTrue(any("'missing.md' matches no tracked file" in e for e in check_index(fx.root)))
        self.set_modules(fx, base, [{"files": [], "rule": "Together"}])
        self.assertTrue(any("non-empty files list" in e for e in check_index(fx.root)))
        self.set_modules(fx, base, [{"files": ["a/"], "rule": ""}])
        self.assertTrue(any("non-empty rule" in e for e in check_index(fx.root)))
        self.set_modules(fx, base, [{"files": ["a/", "repo-index.toml"], "rule": "Together"}])
        self.assertClean(check_index(fx.root))

        fx.write("repo-index.toml", INDEX)
        self.assertTrue(any("[modules]" in e for e in check_index(fx.root)))

    def test_tracked_files_boundary(self):
        fx = self.index_fixture()
        fx.write("untracked/file.txt", "x", track=False)
        fx.write(".cache/ci/cache", "x", track=False)
        self.assertClean(check_index(fx.root))

        unusual = "space and\nnewline .txt"
        fx.write(unusual, "")
        self.assertIn(unusual, tracked_files(fx.root))
        self.assertReported(check_index(fx.root), unusual)

        with mock.patch(__name__ + ".git", side_effect=subprocess.CalledProcessError(128, "git")):
            with self.assertRaises(AssertionError):
                check_index(fx.root)
        with mock.patch(__name__ + ".git", side_effect=FileNotFoundError("git")):
            with self.assertRaises(AssertionError):
                tracked_files(fx.root)

        empty = Fixture(self)
        with self.assertRaises(AssertionError):
            tracked_files(empty.root)
        (empty.root / ".git").rename(empty.root / "removed-git")
        with self.assertRaises(AssertionError):
            tracked_files(empty.root)


if __name__ == "__main__":
    unittest.main()
