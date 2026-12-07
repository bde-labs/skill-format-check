import os
import sys
from typing import List, Optional, Tuple

from . import rules
from .checks import check_skill
from .model import Finding, InputError, blocks, render_json, render_text


def read_skill(path: str) -> Tuple[str, str, str]:
    if not os.path.isdir(path):
        raise InputError("%s: not a folder" % path)
    for filename in rules.FILE_NAMES:
        full = os.path.join(path, filename)
        if os.path.isfile(full):
            try:
                with open(full, "rb") as fh:
                    blob = fh.read(rules.MAX_BYTES + 1)
            except OSError:
                raise InputError("%s: cannot read %s" % (path, filename))
            if len(blob) > rules.MAX_BYTES:
                raise InputError("%s: %s is too large (limit is %d bytes)" % (path, filename, rules.MAX_BYTES))
            try:
                return filename, blob.decode("utf-8"), os.path.basename(os.path.abspath(path))
            except UnicodeDecodeError:
                raise InputError("%s: %s is not UTF-8 text" % (path, filename))
    raise InputError("%s: no SKILL.md or skill.md in the folder" % path)


def parse_args(argv: List[str]) -> Optional[Tuple[List[str], bool]]:
    as_json = False
    paths: List[str] = []
    for arg in argv:
        if arg == "--json" and not as_json:
            as_json = True
        elif arg == "" or arg.startswith("-"):
            return None
        else:
            paths.append(arg)
    return (paths, as_json) if paths else None


def main(argv: List[str]) -> int:
    parsed = parse_args(argv)
    if parsed is None:
        sys.stderr.write(rules.USAGE + chr(10))
        return 2
    paths, as_json = parsed
    found: List[Finding] = []
    try:
        loaded = [(path,) + read_skill(path) for path in paths]
    except InputError as exc:
        sys.stderr.write("error: %s%s" % (exc, chr(10)))
        return 2
    for path, filename, text, folder in loaded:
        found += check_skill(path, folder, filename, text)
    sys.stdout.write(render_json(found, len(paths)) if as_json else render_text(found, len(paths)))
    return 1 if blocks(found) else 0
