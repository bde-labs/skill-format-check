# skill-format-check

See which agent skill folders the Agent Skills spec rejects, which the reference validator rejects, and which most agents will still load.

[![Checks](https://github.com/bde-labs/skill-format-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/skill-format-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/skill-format-check skill-format-check path/to/skill-folder

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/skill-format-check
skill-format-check path/to/skill-folder

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/skill-format-check.git && cd skill-format-check
python3 -B -m skill_format_check samples/bad-skill
python3 -B -m skill_format_check samples/pdf-processing
bash check
```

Output of `python3 -B -m skill_format_check samples/bad-skill` (exit code 1):

```text
samples/bad-skill frontmatter ref-validator error: a --- inside the frontmatter ends it early for the reference validator, which cuts at the first --- it sees; quote or reword the value
samples/bad-skill frontmatter ref-validator error: line 3: an unquoted value contains a colon and a space; strict YAML rejects it, so quote the value
samples/bad-skill frontmatter client-guide warning: line 3: an unquoted value contains a colon and a space; clients may retry with quotes
samples/bad-skill name spec error: name has an uppercase letter
samples/bad-skill name spec error: name starts or ends with a hyphen or has two hyphens in a row
samples/bad-skill name spec error: name does not equal the folder name
samples/bad-skill name ref-validator error: name must be lowercase
samples/bad-skill name ref-validator error: name starts or ends with a hyphen or has two hyphens in a row
samples/bad-skill name ref-validator error: name does not equal the folder name after NFKC
samples/bad-skill name client-guide warning: name does not equal the folder name; clients warn and load the skill
samples/bad-skill fields spec warning: line 8: a metadata value is unquoted and looks like a number or boolean; the spec says string values and other YAML parsers type it
samples/bad-skill fields spec info: line 4: a top-level key is not one of the six named fields; the spec text does not forbid it
samples/bad-skill fields ref-validator error: line 4: a top-level key is not one of the six named fields
samples/bad-skill unsupported-yaml spec warning: line 6: not in the flat key: value subset this tool reads (lists, multi-line and nested values are not read)
samples/bad-skill size spec warning: 1 Markdown link(s) point two or more folders deep; the spec says one level deep
skills: 1, findings: 9 errors, 5 warnings, 1 infos
```

An offline check of an agent skill folder (a folder with a `SKILL.md` file that starts with a short settings block called frontmatter) against the open Agent Skills format. Every finding says which rulebook it comes from: `spec` (the written specification), `ref-validator` (the project's own reference validator, as read from its source) or `client-guide` (the client guide, which tells agents to load skills leniently). So an author can see "the spec rejects this, but most agents will still load it". It only reads files, uses no network, and does not scan skill contents for risk. Python 3.9 or later, standard library only.

A clean result does not mean any particular agent will load the skill. The reference library calls itself "demonstration purposes only". The rules are a dated list (Nov 27, 2026, re-read Dec 1, 2026). All samples are invented.

## Use

Run from this folder:

    python3 -B -m skill_format_check samples/bad-skill
    python3 -B -m skill_format_check samples/pdf-processing samples/bad-skill --json
    bash check

Output: one line per finding, `DIR RULE RULEBOOK SEVERITY: message`, then `skills: N, findings: E errors, W warnings, I infos`. With `--json` one document with `findings` and `summary`, keys sorted. Messages show lengths and line numbers, never a field value.

Exit codes: 1 if any `spec` or `ref-validator` finding is an `error`, else 0 (a `client-guide` finding never changes the exit code); 2 for bad usage, a path that is not a folder, a folder with no `SKILL.md` or `skill.md`, or a file that is unreadable, over 1,000,000 bytes or not UTF-8.

## The YAML subset

There is no YAML library. The tool reads flat `key: value` lines, plus one level of indented keys under `metadata:`, with quoted or unquoted text values. A list, a multi-line or block value (`>` or `|`), a flow list or map, or deeper nesting is reported as `unsupported-yaml` (a warning) and is not guessed.

## Rules

- `frontmatter`: the file must start with a line that is exactly `---` and have a closing `---` line (error for `spec` and `ref-validator`; clients skip such a skill). A `---` anywhere inside the frontmatter is an error for `ref-validator`, which cuts at the first `---` it sees. An unquoted value containing a colon and a space is an error for `ref-validator` (strict YAML) and a warning for `client-guide` (clients may retry with quotes). A file named `skill.md` is a warning for `spec` and accepted by `ref-validator`.
- `name`: `spec`: 1 to 64 characters, no uppercase letter, only letters, digits and hyphens, no leading or trailing hyphen, no `--`, equal to the folder name; a non-ASCII lowercase letter is only a warning, because the spec's wording is ambiguous (its summary table says lowercase letters, numbers and hyphens, its list says unicode lowercase alphanumeric with `a-z`). `ref-validator`: the same limits after NFKC normalization, with any character for which `isalnum()` is true allowed (an `info` says the spec's `a-z` range differs). `client-guide`: a mismatch with the folder name or a length over 64 is a warning (the skill loads anyway).
- `fields`: `description` present, not empty and at most 1,024 characters (an empty one is also an error for `client-guide`, which skips the skill); `compatibility` at most 500 characters; an unquoted `metadata` value that looks like a number or boolean is a `spec` warning; a top-level key outside the six named fields (`name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`) is an error for `ref-validator` and an `info` for `spec`, whose text does not forbid it.
- `size` (always a warning): `SKILL.md` over 500 lines; a body estimated over 5,000 tokens at 4 characters per token (a rule of thumb, not a tokenizer); Markdown links that point two or more folders deep from `SKILL.md`.
- `unsupported-yaml`: see above.

## Limits and facts not checked

- Nothing was run against `skills-ref`; the rules were read from its source (`validator.py` and `parser.py`), the specification and the client guide at agentskills commit 83021e2b (Apache-2.0; implemented from the rules, no code copied, quotes brief with attribution).
- Whether the spec's "unicode" wording for `name` is intended, which clients implement the lenient fallbacks, and whether any client accepts extra top-level keys were not checked or claimed.
- Not covered: scanning skill contents for risky instructions, checking scripts, fetching or resolving anything, scanning skill trees across scopes, name collisions between folders, trust gating and full YAML parsing.

## Contributing

Bug reports, new made-up skill folders and rule corrections that cite the spec, reference validator or client guide are welcome.
Open an issue at https://github.com/bde-labs/skill-format-check/issues or start a thread at https://github.com/bde-labs/skill-format-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.
