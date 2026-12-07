from typing import List, NamedTuple, Optional, Tuple

from . import rules
from .model import Entry


class Parsed(NamedTuple):
    top: List[Entry]
    meta: List[Entry]
    unsupported: List[int]


def split_key_value(line: str) -> Optional[Tuple[str, str]]:
    pos = line.find(":")
    while pos != -1:
        if pos + 1 == len(line) or line[pos + 1] == " ":
            key = line[:pos].strip()
            if key == "" or " " in key or key[0] in rules.QUOTES:
                return None
            return key, line[pos + 1:].strip()
        pos = line.find(":", pos + 1)
    return None


def read_value(key: str, value: str, line_no: int) -> Optional[Entry]:
    if value == "":
        return Entry(key, "", False, True, False, line_no)
    if value[0] in rules.UNREADABLE_START:
        return None
    if value[0] in rules.QUOTES:
        if len(value) < 2 or value[-1] != value[0]:
            return None
        return Entry(key, value[1:-1], True, True, False, line_no)
    cut = value.find(" #")
    text = value if cut == -1 else value[:cut].rstrip()
    return Entry(key, text, False, True, ": " in text, line_no)


def parse(lines: List[str], first_line: int) -> Parsed:
    top: List[Entry] = []
    meta: List[Entry] = []
    unsupported: List[int] = []
    meta_open = False
    for offset, raw in enumerate(lines):
        line_no = first_line + offset
        line = raw.rstrip()
        if line.strip() == "" or line.lstrip().startswith("#"):
            continue
        pair = split_key_value(line.strip())
        indented = line[0] in " " + chr(9)
        entry = read_value(pair[0], pair[1], line_no) if pair else None
        if indented and meta_open and pair and entry is not None and entry.value != "":
            meta.append(entry)
        elif indented or pair is None or line.startswith("- "):
            unsupported.append(line_no)
        elif entry is None:
            top.append(Entry(pair[0], "", False, False, False, line_no))
            unsupported.append(line_no)
            meta_open = False
        else:
            top.append(entry)
            meta_open = pair[0] == "metadata" and entry.value == ""
    return Parsed(top, meta, unsupported)
