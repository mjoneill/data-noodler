"""Comments, docstrings and test names say what the code does and why.

They do not say where a change came from: no tracker number, no account of
how a change was checked or by whom, no pointer to a recorded choice, nothing
about whose computer something was seen on, and no day on which something
happened. A measurement of other software may carry its month ("measured in
October 2026"), which tells a reader how fresh it is. That history belongs to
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

# A bare number after "#" is a tracker number unless a counting word comes
# first ("row #12") or it is a single digit ("#3"), which is how people
# number ordinary things. After a tracker word, any number counts.
COUNTING_WORDS = {"row", "rows", "step", "item", "line", "number", "no",
                  "column", "page", "entry", "rule", "part", "option", "case",
                  "figure", "table", "note", "attempt", "rank", "position"}
TRACKER_WORD = re.compile(
    r"\b(?:PR|card|issue|ticket|pull request)s? #\d+\b", re.I)
BARE_NUMBER = re.compile(r"(?:(\w+)\s+)?(?<![&\w])#(\d+)\b")


def has_tracker_number(text):
    if TRACKER_WORD.search(text):
        return True
    for m in BARE_NUMBER.finditer(text):
        before, digits = (m.group(1) or "").lower(), m.group(2)
        if len(digits) >= 2 and before not in COUNTING_WORDS:
            return True
    return False


def _searcher(pattern, flags=0):
    return re.compile(pattern, flags).search


# The checking rule matches the shapes a history takes ("found in ...", a
# numbered round), and leaves the plain verb alone: a user can look a plan
# over, and the prose may say so.
TEXT_RULES = [
    ("a tracker number", has_tracker_number),
    ("a pointer to a recorded choice",
     _searcher(r"\bdecision [0-9a-f]{6,8}\b")),
    ("how a change was checked",
     _searcher(r"\breview of\b|\b(?:in|from|code|outside) review\b"
               r"|\breviewer(?:'s|s)?\b|\bround \d|\bR\d\b|\bsurvivor\b",
               re.I)),
    ("whose computer it was",
     _searcher(r"\bcolleague|\bpartner Mac\b|\bthis Mac\b"
               r"|\bmaintainer'?s? (?:own )?(?:machine|Mac|laptop)", re.I)),
    ("the day something happened",
     _searcher(r"\b20\d\d-\d\d-\d\d\b")),
]

# The pins file records the day each set was captured, written by the
# workflow that captures it; a reader checks the pins against that day.
DATES_ALLOWED_IN = ("data-noodler/installer/constraints.txt",)
NAME_RULES = [
    ("a tracker number or a checking story in a name",
     _searcher(r"^test_review_|review_(?:\d|round|nit)|round_?\d"
               r"|(?:^|_)(?:card|issue|ticket|pr)_?\d+", re.I)),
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
                or os.path.basename(f) in (".gitignore", ".gitattributes")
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
            if rx(base):
                found.append("%s:1: %s: the file's own name" % (path, label))
        parts = python_parts(src)
    else:
        parts = other_parts(src)
    for line, kind, text in parts:
        rules = NAME_RULES if kind == "name" else TEXT_RULES
        for offset, piece in enumerate(text.split("\n")):
            for label, rx in rules:
                if label == "the day something happened" \
                        and path in DATES_ALLOWED_IN:
                    continue
                if rx(piece):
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
                     "# fixed in " + "card " + "#" + "68",
                     "# (" + "#" + "163) pinned by hash",
                     "# Fixed in " + "#" + "12."):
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
                      "review" + " of the receipt change", "code " + "review",
                      "round " + "3, defect 1", "(" + "R" + "4)",
                      "a " + "survivor"):
            self.assertIn("how a change was checked",
                          self._labels("a.py", "# " + words + "\n"), words)

    def test_whose_computer(self):
        for words in ("a " + "colleague" + "'s laptop", "a partner " + "Mac",
                      "on this " + "Mac", "the maintainer's " + "machine"):
            self.assertIn("whose computer it was",
                          self._labels("a.py", "# " + words + "\n"), words)

    def test_a_day(self):
        for words in ("decided 2026" + "-10-25", "measured 2026" + "-10-07:"):
            self.assertIn("the day something happened",
                          self._labels("a.py", "# " + words + "\n"), words)
        self.assertEqual(findings_in("a.py", "# measured in October 2026\n"), [])
        self.assertEqual(findings_in(DATES_ALLOWED_IN[0],
                                     "# Captured 2026" + "-11-20\n"), [])
        # A date in the program's own data is left alone.
        self.assertEqual(findings_in("a.py", 'x = "2026' + '-09-03"\n'), [])

    def test_a_dotfile_is_read(self):
        self.assertIn(".gitignore", code_files())
        self.assertIn("a tracker number", self._labels(
            ".gitignore", "# kept out since " + "#" + "1999\n"))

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
        # a color, an HTML entity, a shebang, an ordinary numbered list, a
        # status code or a year in a test's name, the plain verb for looking
        # something over, and ordinary numbering after a counting word.
        src = ('x = "see ' + "#" + '12 in the tracker"\n'
               "# the preview holds 20 rows\n"
               'y = "' + "#" + 'fff"\n'
               "# an entity: &" + "#" + "39;\n"
               "# 1. first step\n"
               "def test_a_403_keeps_the_message():\n    pass\n"
               "def test_the_2026_11_set_is_refused():\n    pass\n"
               "def test_preview_rows():\n    pass\n"
               "# Show the plan so the user can review it\n"
               "# The receipt is for the user to review.\n"
               "def test_the_user_can_review_the_plan():\n    pass\n"
               "# Row #3 is the header in this fixture.\n"
               "# Row #12 is the last one.\n"
               "# A credential issue 2 days old\n"
               "# The #1 cause of a short export is a row limit.\n")
        self.assertEqual(findings_in("a.py", src), [])
        self.assertEqual(findings_in("bin/launch", "#!/bin/sh\n"), [])


if __name__ == "__main__":
    unittest.main()
