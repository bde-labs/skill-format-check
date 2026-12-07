import unicodedata
from typing import Dict, List, Optional

from . import rules
from .model import Entry, Finding, sort_findings
from .yamlish import parse


class Sink:
    def __init__(self, path: str) -> None:
        self.path = path
        self.found: List[Finding] = []

    def add(self, rule: str, rulebook: str, severity: str, message: str) -> None:
        self.found.append(Finding(self.path, rule, rulebook, severity, message))

    def both(self, rule: str, severity: str, message: str) -> None:
        self.add(rule, "spec", severity, message)
        self.add(rule, "ref-validator", severity, message)


def hyphen_problem(name: str) -> bool:
    return name.startswith("-") or name.endswith("-") or "--" in name


def name_findings(sink: Sink, name: str, folder: str) -> None:
    long_name = len(name) > rules.NAME_MAX
    if name == "" or long_name:
        sink.add("name", "spec", "error", "name is %d characters, the limit is 1 to %d" % (len(name), rules.NAME_MAX))
    if any(c.isalpha() and c != c.lower() for c in name):
        sink.add("name", "spec", "error", "name has an uppercase letter")
    if any(ord(c) > 127 and c.isalnum() and c == c.lower() for c in name):
        sink.add("name", "spec", "warning", "name has a non-ASCII lowercase letter; the spec wording is ambiguous (its summary says lowercase letters, numbers and hyphens, its list says unicode lowercase alphanumeric with a-z), and the strict ASCII reading rejects it")
    if any(c not in rules.ASCII_OK and not c.isalnum() for c in name):
        sink.add("name", "spec", "error", "name has a character other than letters, digits and hyphens")
    if hyphen_problem(name):
        sink.add("name", "spec", "error", "name starts or ends with a hyphen or has two hyphens in a row")
    if name != folder:
        sink.add("name", "spec", "error", "name does not equal the folder name")
    norm = unicodedata.normalize("NFKC", name)
    if norm == "" or len(norm) > rules.NAME_MAX:
        sink.add("name", "ref-validator", "error", "name is %d characters after NFKC, the limit is 1 to %d" % (len(norm), rules.NAME_MAX))
    if norm != norm.lower():
        sink.add("name", "ref-validator", "error", "name must be lowercase")
    if any(not (c.isalnum() or c == "-") for c in norm):
        sink.add("name", "ref-validator", "error", "name has a character that is not alphanumeric or a hyphen")
    elif any(ord(c) > 127 for c in norm):
        sink.add("name", "ref-validator", "info", "the reference code accepts any character for which isalnum() is true, so a non-ASCII letter passes; the spec a-z range differs")
    if hyphen_problem(norm):
        sink.add("name", "ref-validator", "error", "name starts or ends with a hyphen or has two hyphens in a row")
    if norm != unicodedata.normalize("NFKC", folder):
        sink.add("name", "ref-validator", "error", "name does not equal the folder name after NFKC")
    if name != folder:
        sink.add("name", "client-guide", "warning", "name does not equal the folder name; clients warn and load the skill")
    if long_name:
        sink.add("name", "client-guide", "warning", "name is over %d characters; clients warn and load the skill" % rules.NAME_MAX)


def looks_typed(value: str) -> bool:
    text = value.strip()
    if text.lower() in rules.BOOLEANS:
        return True
    try:
        float(text)
    except ValueError:
        return False
    return True


def field_findings(sink: Sink, top: List[Entry], meta: List[Entry]) -> None:
    seen: Dict[str, Entry] = {}
    for e in top:
        seen.setdefault(e.key, e)
    desc = seen.get("description")
    if desc is None or (desc.readable and desc.value.strip() == ""):
        sink.both("fields", "error", "description is missing or empty")
        sink.add("fields", "client-guide", "error", "clients skip a skill with an empty description")
    elif desc.readable and len(desc.value) > rules.DESCRIPTION_MAX:
        sink.both("fields", "error", "description is %d characters, the limit is %d" % (len(desc.value), rules.DESCRIPTION_MAX))
    comp = seen.get("compatibility")
    if comp is not None and comp.readable and len(comp.value) > rules.COMPATIBILITY_MAX:
        sink.both("fields", "error", "compatibility is %d characters, the limit is %d" % (len(comp.value), rules.COMPATIBILITY_MAX))
    for e in meta:
        if not e.quoted and looks_typed(e.value):
            sink.add("fields", "spec", "warning", "line %d: a metadata value is unquoted and looks like a number or boolean; the spec says string values and other YAML parsers type it" % e.line)
    for e in top:
        if e.key not in rules.SIX_FIELDS:
            sink.add("fields", "spec", "info", "line %d: a top-level key is not one of the six named fields; the spec text does not forbid it" % e.line)
            sink.add("fields", "ref-validator", "error", "line %d: a top-level key is not one of the six named fields" % e.line)


def link_depth_count(body: str) -> int:
    count = 0
    pos = body.find("](")
    while pos != -1:
        end = body.find(")", pos)
        if end == -1:
            break
        target = body[pos + 2:end].strip()
        pos = body.find("](", end)
        if target == "" or target.startswith("#") or "://" in target or target.startswith("mailto:"):
            continue
        target = target.split("#")[0]
        while target.startswith("./"):
            target = target[2:]
        if target.count("/") >= 2:
            count += 1
    return count


def size_findings(sink: Sink, text: str, body: str) -> None:
    lines = len(text.splitlines())
    if lines > rules.LINES_MAX:
        sink.add("size", "spec", "warning", "SKILL.md has %d lines; the spec advises at most %d" % (lines, rules.LINES_MAX))
    tokens = len(body) // rules.CHARS_PER_TOKEN
    if tokens > rules.TOKENS_MAX:
        sink.add("size", "spec", "warning", "the body is about %d tokens at %d characters per token (a rule of thumb); the spec advises under %d" % (tokens, rules.CHARS_PER_TOKEN, rules.TOKENS_MAX))
    deep = link_depth_count(body)
    if deep:
        sink.add("size", "spec", "warning", "%d Markdown link(s) point two or more folders deep; the spec says one level deep" % deep)


def frontmatter_lines(lines: List[str]) -> Optional[int]:
    if not lines or lines[0].rstrip() != "---":
        return None
    for index in range(1, len(lines)):
        if lines[index].rstrip() == "---":
            return index
    return -1


def check_skill(path: str, folder: str, filename: str, text: str) -> List[Finding]:
    sink = Sink(path)
    lines = text.replace(chr(13) + chr(10), chr(10)).split(chr(10))
    if filename == "skill.md":
        sink.add("frontmatter", "spec", "warning", "the file is named skill.md; the spec names it SKILL.md (the reference validator accepts both)")
    close = frontmatter_lines(lines)
    if close is None or close == -1:
        why = "the file must start with a line that is exactly ---" if close is None else "the frontmatter has no closing --- line"
        sink.both("frontmatter", "error", why)
        sink.add("frontmatter", "client-guide", "error", "clients skip a skill whose frontmatter cannot be read")
        return sort_findings(sink.found)
    inner = lines[1:close]
    if "---" in chr(10).join(inner):
        sink.add("frontmatter", "ref-validator", "error", "a --- inside the frontmatter ends it early for the reference validator, which cuts at the first --- it sees; quote or reword the value")
    parsed = parse(inner, 2)
    for line_no in parsed.unsupported:
        sink.add("unsupported-yaml", "spec", "warning", "line %d: not in the flat key: value subset this tool reads (lists, multi-line and nested values are not read)" % line_no)
    for e in parsed.top + parsed.meta:
        if e.colon:
            sink.add("frontmatter", "ref-validator", "error", "line %d: an unquoted value contains a colon and a space; strict YAML rejects it, so quote the value" % e.line)
            sink.add("frontmatter", "client-guide", "warning", "line %d: an unquoted value contains a colon and a space; clients may retry with quotes" % e.line)
    names = [e for e in parsed.top if e.key == "name"]
    if not names:
        sink.both("name", "error", "name is missing")
    elif names[0].readable:
        name_findings(sink, names[0].value, folder)
    field_findings(sink, parsed.top, parsed.meta)
    size_findings(sink, text, chr(10).join(lines[close + 1:]).strip())
    return sort_findings(sink.found)
