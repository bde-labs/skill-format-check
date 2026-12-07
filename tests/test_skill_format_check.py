import contextlib
import io
import json
import os
import unittest
from typing import List, Optional, Tuple

from skill_format_check import cli
from skill_format_check.checks import check_skill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOOD_NAME = "pdf-processing"
GOOD_DESC = "description: Extract text from PDF files. Use when working with PDFs."
Hit = Tuple[str, str, str]


def doc(lines: List[str], body: str = "Body text.") -> str:
    return chr(10).join(["---"] + lines + ["---", body]) + chr(10)


def base(name: str = GOOD_NAME, desc: str = GOOD_DESC, extra: Optional[List[str]] = None) -> str:
    return doc(["name: " + name, desc] + (extra or []))


def hits(text: str, folder: str = GOOD_NAME, filename: str = "SKILL.md") -> List[Hit]:
    return [(f.rule, f.rulebook, f.severity) for f in check_skill("d", folder, filename, text)]


def run(argv: List[str]) -> Tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


def sample(name: str) -> str:
    return os.path.join(ROOT, "samples", name)


class NameTests(unittest.TestCase):
    def test_clean_skill_has_no_findings(self) -> None:
        self.assertEqual(hits(base()), [])

    def test_uppercase_name(self) -> None:
        got = hits(base("PDF-processing"))
        self.assertIn(("name", "spec", "error"), got)
        self.assertIn(("name", "ref-validator", "error"), got)

    def test_leading_hyphen(self) -> None:
        got = hits(base("-pdf"), folder="-pdf")
        self.assertEqual([h for h in got if h[2] == "error"], [("name", "spec", "error"), ("name", "ref-validator", "error")])

    def test_double_hyphen(self) -> None:
        got = hits(base("pdf--processing"), folder="pdf--processing")
        self.assertEqual([h for h in got if h[2] == "error"], [("name", "spec", "error"), ("name", "ref-validator", "error")])

    def test_folder_mismatch_is_an_error_for_spec_and_a_warning_for_clients(self) -> None:
        got = hits(base(), folder="other-folder")
        self.assertEqual(got, [("name", "spec", "error"), ("name", "ref-validator", "error"), ("name", "client-guide", "warning")])

    def test_name_of_65_characters(self) -> None:
        name = "a" * 65
        got = hits(base(name), folder=name)
        self.assertEqual(got, [("name", "spec", "error"), ("name", "ref-validator", "error"), ("name", "client-guide", "warning")])

    def test_name_of_64_characters_passes(self) -> None:
        name = "a" * 64
        self.assertEqual(hits(base(name), folder=name), [])

    def test_non_ascii_lowercase_name_warns_and_does_not_fail(self) -> None:
        name = "caf" + chr(233)
        got = hits(base(name), folder=name)
        self.assertEqual(got, [("name", "spec", "warning"), ("name", "ref-validator", "info")])

    def test_name_with_underscore_and_space(self) -> None:
        self.assertIn(("name", "spec", "error"), hits(base("pdf_processing"), folder="pdf_processing"))
        self.assertIn(("name", "ref-validator", "error"), hits(base("pdf processing"), folder="pdf processing"))

    def test_missing_name(self) -> None:
        got = hits(doc([GOOD_DESC]))
        self.assertEqual(got, [("name", "spec", "error"), ("name", "ref-validator", "error")])

    def test_quoted_name_is_read(self) -> None:
        self.assertEqual(hits(doc(["name: " + chr(34) + GOOD_NAME + chr(34), GOOD_DESC])), [])


class FieldTests(unittest.TestCase):
    def test_empty_description(self) -> None:
        got = hits(base(desc="description:"))
        self.assertEqual(got, [("fields", "spec", "error"), ("fields", "ref-validator", "error"), ("fields", "client-guide", "error")])

    def test_missing_description(self) -> None:
        got = hits(doc(["name: " + GOOD_NAME]))
        self.assertEqual(got, [("fields", "spec", "error"), ("fields", "ref-validator", "error"), ("fields", "client-guide", "error")])

    def test_description_of_1025_characters(self) -> None:
        got = hits(base(desc="description: " + "x" * 1025))
        self.assertEqual(got, [("fields", "spec", "error"), ("fields", "ref-validator", "error")])

    def test_description_of_1024_characters_passes(self) -> None:
        self.assertEqual(hits(base(desc="description: " + "x" * 1024)), [])

    def test_compatibility_of_501_characters(self) -> None:
        got = hits(base(extra=["compatibility: " + "x" * 501]))
        self.assertEqual(got, [("fields", "spec", "error"), ("fields", "ref-validator", "error")])

    def test_compatibility_of_500_characters_passes(self) -> None:
        self.assertEqual(hits(base(extra=["compatibility: " + "x" * 500])), [])

    def test_unknown_key_is_an_error_for_the_reference_validator_only(self) -> None:
        got = hits(base(extra=["argument-hint: path"]))
        self.assertEqual(got, [("fields", "spec", "info"), ("fields", "ref-validator", "error")])

    def test_list_valued_allowed_tools_is_unsupported_yaml(self) -> None:
        got = hits(base(extra=["allowed-tools:", "  - Read", "  - Bash"]))
        self.assertEqual(got, [("unsupported-yaml", "spec", "warning"), ("unsupported-yaml", "spec", "warning")])

    def test_allowed_tools_as_one_string_passes(self) -> None:
        self.assertEqual(hits(base(extra=["allowed-tools: Read Bash"])), [])

    def test_flow_list_and_block_scalar_are_unsupported_yaml(self) -> None:
        self.assertEqual(hits(base(extra=["allowed-tools: [Read, Bash]"])), [("unsupported-yaml", "spec", "warning")])
        self.assertEqual(hits(base(desc="description: >", extra=["  Folded text."])), [("unsupported-yaml", "spec", "warning"), ("unsupported-yaml", "spec", "warning")])

    def test_unquoted_numeric_metadata_value_is_a_warning(self) -> None:
        got = hits(base(extra=["metadata:", "  version: 2", "  flag: true", "  note: text"]))
        self.assertEqual(got, [("fields", "spec", "warning"), ("fields", "spec", "warning")])

    def test_quoted_numeric_metadata_value_passes(self) -> None:
        self.assertEqual(hits(base(extra=["metadata:", "  version: " + chr(34) + "2" + chr(34)])), [])


class FrontmatterTests(unittest.TestCase):
    def test_dashes_inside_a_description(self) -> None:
        got = hits(base(desc="description: Fast --- and safe."))
        self.assertEqual(got, [("frontmatter", "ref-validator", "error")])

    def test_unquoted_colon(self) -> None:
        got = hits(base(desc="description: Use when: working with PDFs."))
        self.assertEqual(got, [("frontmatter", "ref-validator", "error"), ("frontmatter", "client-guide", "warning")])

    def test_quoted_colon_passes(self) -> None:
        self.assertEqual(hits(base(desc="description: " + chr(34) + "Use when: working." + chr(34))), [])

    def test_lowercase_file_name(self) -> None:
        self.assertEqual(hits(base(), filename="skill.md"), [("frontmatter", "spec", "warning")])

    def test_no_frontmatter(self) -> None:
        got = hits("# Title" + chr(10))
        self.assertEqual(got, [("frontmatter", "spec", "error"), ("frontmatter", "ref-validator", "error"), ("frontmatter", "client-guide", "error")])

    def test_frontmatter_not_closed(self) -> None:
        got = hits("---" + chr(10) + "name: " + GOOD_NAME + chr(10))
        self.assertEqual(got, [("frontmatter", "spec", "error"), ("frontmatter", "ref-validator", "error"), ("frontmatter", "client-guide", "error")])

    def test_windows_line_endings(self) -> None:
        self.assertEqual(hits(base().replace(chr(10), chr(13) + chr(10))), [])


class SizeTests(unittest.TestCase):
    def test_file_over_500_lines(self) -> None:
        self.assertEqual(hits(doc(["name: " + GOOD_NAME, GOOD_DESC], chr(10).join(["x"] * 500))), [("size", "spec", "warning")])

    def test_file_of_500_lines_passes(self) -> None:
        self.assertEqual(hits(doc(["name: " + GOOD_NAME, GOOD_DESC], chr(10).join(["x"] * 495))), [])

    def test_body_over_5000_tokens(self) -> None:
        self.assertEqual(hits(doc(["name: " + GOOD_NAME, GOOD_DESC], "x" * 20004)), [("size", "spec", "warning")])

    def test_links_two_folders_deep(self) -> None:
        body = "See [a](references/x.md), [b](./references/y.md), [c](https://example.com/a/b/c) and [d](#top)."
        self.assertEqual(hits(doc(["name: " + GOOD_NAME, GOOD_DESC], body)), [])
        deep = "See [a](references/api/x.md#part) and [b](a/b/c/d.md)."
        self.assertEqual(hits(doc(["name: " + GOOD_NAME, GOOD_DESC], deep)), [("size", "spec", "warning")])

    def test_size_findings_are_never_errors(self) -> None:
        text = doc(["name: " + GOOD_NAME, GOOD_DESC], chr(10).join(["x" * 100] * 600) + " [a](a/b/c.md)")
        self.assertEqual({h[2] for h in hits(text)}, {"warning"})


class CliTests(unittest.TestCase):
    def test_clean_sample_exits_0(self) -> None:
        code, out, _ = run([sample("pdf-processing")])
        self.assertEqual((code, out), (0, "skills: 1, findings: 0 errors, 0 warnings, 0 infos" + chr(10)))

    def test_lowercase_file_sample_exits_0_with_a_warning(self) -> None:
        code, out, _ = run([sample("lower-case-file")])
        self.assertEqual(code, 0)
        self.assertIn("frontmatter spec warning: the file is named skill.md", out)

    def test_bad_sample_exits_1(self) -> None:
        code, out, _ = run([sample("bad-skill")])
        self.assertEqual(code, 1)
        self.assertIn("name spec error: name has an uppercase letter", out)
        self.assertTrue(out.endswith("skills: 1, findings: 9 errors, 5 warnings, 1 infos" + chr(10)))

    def test_no_frontmatter_sample_exits_1(self) -> None:
        code, out, _ = run([sample("no-frontmatter")])
        self.assertEqual(code, 1)
        self.assertIn("frontmatter spec error: the file must start with a line that is exactly ---", out)

    def test_client_guide_error_alone_does_not_fail(self) -> None:
        self.assertEqual({h[1] for h in hits(base(desc="description:")) if h[2] == "error"}, {"spec", "ref-validator", "client-guide"})

    def test_several_folders_and_json(self) -> None:
        code, out, _ = run([sample("pdf-processing"), sample("no-frontmatter"), "--json"])
        doc_out = json.loads(out)
        self.assertEqual((code, doc_out["summary"]), (1, {"errors": 3, "infos": 0, "skills": 2, "warnings": 0}))
        self.assertEqual(sorted(doc_out["findings"][0]), ["message", "path", "rule", "rulebook", "severity"])

    def test_usage_errors(self) -> None:
        for argv in ([], ["--json"], ["--bogus", "x"], [""], ["a", "--json", "--json"]):
            code, out, err = run(argv)
            self.assertEqual((code, out, err), (2, "", "error: expected SKILL_DIR [SKILL_DIR ...] [--json]" + chr(10)))

    def test_not_a_folder_and_empty_folder_exit_2(self) -> None:
        code, out, err = run([sample("pdf-processing"), sample("missing")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.endswith("missing: not a folder" + chr(10)))
        code, out, err = run([os.path.join(ROOT, "tests")])
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.endswith("no SKILL.md or skill.md in the folder" + chr(10)))


if __name__ == "__main__":
    unittest.main()
