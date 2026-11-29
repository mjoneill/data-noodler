"""Comments, docstrings and test names say what the code does and why.

They do not say where a change came from: no tracker number, no account of
how a change was checked or by whom, no pointer to a recorded choice, and
nothing about whose computer something was seen on. That history belongs to
whoever keeps it, and a public repository is not that place.

This reads every tracked code file. In Python it reads comments, docstrings,
and the names of functions, classes and test files. In shell, YAML, TOML and
the installer's text files it reads comments. String literals are left
alone: they are the program's words, and other tests cover them.
"""

import io
import os
import re
import subprocess
import tokenize
import unittest

TOP = os.environ.get("COMMENT_RULE_TOP") or os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TEXT_RULES = [
    ("a tracker number",
     re.compile(r"(?<![&\w])#\d+\b|\b(?:PR|card|issue|ticket|pull request) #?\d+\b",
                re.I)),
    ("a pointer to a recorded choice",
     re.compile(r"\bdecision [0-9a-f]{6,8}\b")),
    ("how a change was checked",
     re.compile(r"\breview(?:er|ed|s)?(?:'s)?\b|\bround \d|\bsurvivor\b", re.I)),
    ("whose computer it was",
     re.compile(r"\bcolleague|\bpartner Mac\b|\bthis Mac\b"
                r"|\bmaintainer'?s? (?:own )?(?:machine|Mac|laptop)", re.I)),
]
NAME_RULES = [
    ("a tracker number or a checking story in a name",
     re.compile(r"(?:^|_)review|round_?\d|(?:^|_)(?:card|issue|ticket|pr)_?\d+",
                re.I)),
]


def code_files(top=TOP):
    r = subprocess.run(["git", "ls-files"], cwd=top, capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise RuntimeError("git ls-files failed: %s" % r.stderr.strip()[:200])
    out = []
    for f in r.stdout.split("\n"):
        if not f:
            continue
        if (f.endswith((".py", ".sh", ".yml", ".yaml", ".toml"))
                or f.startswith(("data-noodler/bin/", "tools/hooks/"))
                or (f.endswith(".txt")
                    and f.startswith("data-noodler/installer/"))):
            out.append(f)
    return out


def python_parts(src):
    """(line, kind, text) for each comment, docstring, and def or class name."""
    previous = None
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type == tokenize.COMMENT:
            yield tok.start[0], "comment", tok.string
        elif tok.type == tokenize.STRING:
            if previous is None or previous[0] in (
                    tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT):
                yield tok.start[0], "docstring", tok.string
        elif (tok.type == tokenize.NAME and previous
              and previous[0] == tokenize.NAME
              and previous[1] in ("def", "class")):
            yield tok.start[0], "name", tok.string
        if tok.type not in (tokenize.COMMENT, tokenize.NL, tokenize.ENCODING):
            previous = (tok.type, tok.string)


def other_parts(src):
    """(line, "comment", text) for each comment in a non-Python file."""
    for n, line in enumerate(src.split("\n"), 1):
        m = re.search(r"(?:^|\s)#(?!!).*", line)
        if m:
            yield n, "comment", m.group(0)


def findings_in(path, src):
    found = []
    if path.endswith(".py"):
        base = os.path.basename(path)
        for label, rx in NAME_RULES:
            if rx.search(base):
                found.append("%s:1: %s: the file's own name" % (path, label))
        parts = python_parts(src)
    else:
        parts = other_parts(src)
    for line, kind, text in parts:
        rules = NAME_RULES if kind == "name" else TEXT_RULES
        for offset, piece in enumerate(text.split("\n")):
            for label, rx in rules:
                if rx.search(piece):
                    found.append("%s:%d: %s: %s" % (
                        path, line + offset, label, piece.strip()[:110]))
    return found


def findings(top=TOP):
    found = []
    for f in code_files(top):
        with open(os.path.join(top, f), encoding="utf-8") as fh:
            found += findings_in(f, fh.read())
    return found


class TestCommentsSayWhatTheCodeDoes(unittest.TestCase):
    def test_no_code_file_carries_where_a_change_came_from(self):
        found = findings()
        self.assertEqual(found, [], "say what the code does and why it needs "
                         "it, and leave the history out:\n" + "\n".join(found))

    def test_the_scan_reads_a_real_set_of_files(self):
        # An empty file list would pass the test above without reading
        # anything.
        files = code_files()
        self.assertGreater(len(files), 50)
        self.assertIn("tools/tests/" + os.path.basename(__file__), files)


class TestEachRuleFires(unittest.TestCase):
    """A rule that cannot fire reads the same as a clean tree."""

    def _labels(self, path, src):
        return {f.split(": ")[1] for f in findings_in(path, src)}

    def test_a_tracker_number_in_a_comment(self):
        for line in ("x = 1  # " + "#" + "1999: moved",
                     "# see " + "PR " + "#" + "5",
                     "# " + "Issue " + "#" + "6 again",
                     "# fixed in " + "card " + "68"):
            self.assertIn("a tracker number", self._labels("a.py", line + "\n"),
                          line)

    def test_a_tracker_number_in_a_docstring(self):
        src = 'def f():\n    """' + "#" + '2007: the fix."""\n'
        self.assertIn("a tracker number", self._labels("a.py", src))

    def test_a_recorded_choice(self):
        src = "# (" + "decision " + "ce112917)\n"
        self.assertIn("a pointer to a recorded choice",
                      self._labels("a.py", src))

    def test_a_checking_story(self):
        for words in ("found in " + "review", "the " + "reviewer" + "'s note",
                      "round " + "3, defect 1", "a " + "survivor"):
            self.assertIn("how a change was checked",
                          self._labels("a.py", "# " + words + "\n"), words)

    def test_whose_computer(self):
        for words in ("a " + "colleague" + "'s laptop", "a partner " + "Mac",
                      "on this " + "Mac", "the maintainer's " + "machine"):
            self.assertIn("whose computer it was",
                          self._labels("a.py", "# " + words + "\n"), words)

    def test_a_name(self):
        label = "a tracker number or a checking story in a name"
        self.assertIn(label, self._labels(
            "a.py", "def test_" + "review" + "_nits():\n    pass\n"))
        self.assertIn(label, self._labels(
            "a.py", "def test_" + "card_" + "131_options():\n    pass\n"))
        self.assertIn(label, self._labels(
            "tests/test_" + "review" + "_2007.py", "x = 1\n"))

    def test_a_comment_in_a_shell_file(self):
        src = "set -e  # " + "#" + "153: pinned\n"
        self.assertIn("a tracker number", self._labels("bin/launch", src))

    def test_what_is_left_alone(self):
        # The program's own words, a word that only contains a rule's word,
        # a color, an HTML entity, a shebang, an ordinary numbered list, and
        # a status code or a year in a test's name.
        src = ('x = "see ' + "#" + '12 in the tracker"\n'
               "# the preview holds 20 rows\n"
               'y = "' + "#" + 'fff"\n'
               "# an entity: &" + "#" + "39;\n"
               "# 1. first step\n"
               "def test_a_403_keeps_the_message():\n    pass\n"
               "def test_the_2026_11_set_is_refused():\n    pass\n"
               "def test_preview_rows():\n    pass\n")
        self.assertEqual(findings_in("a.py", src), [])
        self.assertEqual(findings_in("bin/launch", "#!/bin/sh\n"), [])


if __name__ == "__main__":
    unittest.main()
