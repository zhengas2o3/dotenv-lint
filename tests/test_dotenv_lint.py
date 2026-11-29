"""Tests for dotenv-lint."""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from dotenv_lint.core import compare_keys, lint_env, parse_env
from dotenv_lint.cli import main


def parse(text):
    entries, issues = parse_env(text)
    return entries, issues


class TestParse(unittest.TestCase):
    def test_basic(self):
        entries, issues = parse("FOO=bar\nBAZ=qux\n")
        self.assertEqual(issues, [])
        self.assertEqual([(e.key, e.value) for e in entries],
                         [("FOO", "bar"), ("BAZ", "qux")])

    def test_comments_and_blanks_ignored(self):
        entries, issues = parse("# comment\n\nFOO=bar\n  # indented\n")
        self.assertEqual(issues, [])
        self.assertEqual(len(entries), 1)

    def test_export_prefix(self):
        entries, _ = parse("export FOO=bar\n")
        self.assertEqual(entries[0].key, "FOO")

    def test_double_quoted_value(self):
        entries, _ = parse('FOO="hello world"\n')
        self.assertEqual(entries[0].value, "hello world")
        self.assertEqual(entries[0].quoted, "double")

    def test_single_quoted_value(self):
        entries, _ = parse("FOO='hello world'\n")
        self.assertEqual(entries[0].value, "hello world")
        self.assertEqual(entries[0].quoted, "single")

    def test_quoted_hash_kept(self):
        entries, _ = parse('FOO="a#b"\n')
        self.assertEqual(entries[0].value, "a#b")

    def test_inline_comment_stripped(self):
        entries, _ = parse("FOO=bar # note\n")
        self.assertEqual(entries[0].value, "bar")

    def test_hash_without_space_kept(self):
        entries, _ = parse("FOO=bar#baz\n")
        self.assertEqual(entries[0].value, "bar#baz")

    def test_value_with_equals(self):
        entries, _ = parse("FOO=a=b=c\n")
        self.assertEqual(entries[0].value, "a=b=c")

    def test_empty_value_parsed(self):
        entries, issues = parse("FOO=\n")
        self.assertEqual(entries[0].value, "")
        self.assertEqual(issues, [])

    def test_no_equals(self):
        _, issues = parse("JUSTAKEY\n")
        self.assertEqual([i.code for i in issues], ["no-equals"])

    def test_invalid_key(self):
        _, issues = parse("1BAD=value\n")
        self.assertEqual([i.code for i in issues], ["invalid-key"])

    def test_key_with_dash_invalid(self):
        _, issues = parse("MY-KEY=value\n")
        self.assertEqual([i.code for i in issues], ["invalid-key"])

    def test_unbalanced_quote(self):
        _, issues = parse('FOO="bar\n')
        self.assertEqual([i.code for i in issues], ["unbalanced-quote"])

    def test_unquoted_spaces_warning(self):
        _, issues = parse("FOO=hello world\n")
        self.assertEqual([i.code for i in issues], ["unquoted-spaces"])
        self.assertEqual(issues[0].severity, "warning")


class TestLint(unittest.TestCase):
    def test_clean(self):
        entries, issues = parse("FOO=bar\nBAZ=qux\n")
        self.assertEqual(lint_env(entries, issues), [])

    def test_duplicate_key(self):
        entries, issues = parse("FOO=1\nFOO=2\n")
        result = lint_env(entries, issues)
        self.assertEqual([i.code for i in result], ["duplicate-key"])

    def test_empty_value_warning(self):
        entries, issues = parse("FOO=\n")
        result = lint_env(entries, issues)
        self.assertEqual([i.code for i in result], ["empty-value"])
        self.assertEqual(result[0].severity, "warning")

    def test_template_missing_and_extra(self):
        template, _ = parse("A=1\nB=2\nC=3\n")
        entries, issues = parse("A=1\nB=2\nD=4\n")
        result = lint_env(entries, issues, template)
        codes = sorted(i.code for i in result)
        self.assertEqual(codes, ["extra-key", "missing-key"])

    def test_compare_keys(self):
        template, _ = parse("A=1\nB=2\n")
        entries, _ = parse("B=x\nC=y\n")
        self.assertEqual(compare_keys(template, entries),
                         {"missing": ["A"], "extra": ["C"]})


class TestCli(unittest.TestCase):
    def _write(self, content):
        fd, path = tempfile.mkstemp(suffix=".env")
        with os.fdopen(fd, "w") as handle:
            handle.write(content)
        self.addCleanup(os.unlink, path)
        return path

    def _run(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, buf.getvalue()

    def test_check_clean(self):
        path = self._write("FOO=bar\n")
        code, out = self._run(["check", path])
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_check_error_exit_one(self):
        path = self._write("FOO=1\nFOO=2\n")
        code, out = self._run(["check", path])
        self.assertEqual(code, 1)
        self.assertIn("duplicate-key", out)

    def test_check_warning_only_exit_zero(self):
        path = self._write("FOO=\n")
        code, _ = self._run(["check", path])
        self.assertEqual(code, 0)

    def test_check_strict_warning_exit_one(self):
        path = self._write("FOO=\n")
        code, _ = self._run(["check", "--strict", path])
        self.assertEqual(code, 1)

    def test_check_json(self):
        path = self._write("FOO=1\nFOO=2\n")
        code, out = self._run(["check", "--json", path])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data[0]["code"], "duplicate-key")

    def test_check_template(self):
        env = self._write("A=1\n")
        template = self._write("A=1\nB=2\n")
        code, out = self._run(["check", "--template", template, env])
        self.assertEqual(code, 1)
        self.assertIn("missing-key", out)

    def test_compare_match(self):
        template = self._write("A=1\nB=2\n")
        env = self._write("A=x\nB=y\n")
        code, out = self._run(["compare", template, env])
        self.assertEqual(code, 0)
        self.assertIn("match", out)

    def test_compare_mismatch(self):
        template = self._write("A=1\nB=2\n")
        env = self._write("A=x\nC=y\n")
        code, out = self._run(["compare", template, env])
        self.assertEqual(code, 1)
        self.assertIn("Missing keys", out)
        self.assertIn("Extra keys", out)

    def test_missing_file_exit_two(self):
        code, _ = self._run(["check", "/nonexistent/.env"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
