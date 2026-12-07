import json
from typing import Any, Dict, List, NamedTuple

from . import rules


class InputError(Exception):
    pass


class Finding(NamedTuple):
    path: str
    rule: str
    rulebook: str
    severity: str
    message: str


class Entry(NamedTuple):
    key: str
    value: str
    quoted: bool
    readable: bool
    colon: bool
    line: int


def sort_findings(found: List[Finding]) -> List[Finding]:
    return sorted(found, key=lambda f: (rules.RULE_ORDER.index(f.rule), rules.RULEBOOKS.index(f.rulebook)))


def counts(found: List[Finding]) -> Dict[str, int]:
    return {s: sum(1 for f in found if f.severity == s) for s in rules.SEVERITIES}


def blocks(found: List[Finding]) -> bool:
    return any(f.severity == "error" and f.rulebook in ("spec", "ref-validator") for f in found)


def render_text(found: List[Finding], skills: int) -> str:
    lines = ["%s %s %s %s: %s" % (f.path, f.rule, f.rulebook, f.severity, f.message) for f in found]
    n = counts(found)
    lines.append("skills: %d, findings: %d errors, %d warnings, %d infos" % (skills, n["error"], n["warning"], n["info"]))
    return chr(10).join(lines) + chr(10)


def render_json(found: List[Finding], skills: int) -> str:
    n = counts(found)
    doc: Dict[str, Any] = {
        "findings": [dict(f._asdict()) for f in found],
        "summary": {"errors": n["error"], "infos": n["info"], "skills": skills, "warnings": n["warning"]},
    }
    return json.dumps(doc, indent=2, sort_keys=True) + chr(10)
