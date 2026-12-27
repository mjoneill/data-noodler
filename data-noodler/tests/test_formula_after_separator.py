"""A formula cannot start after a semicolon, tab or line break inside a cell.

Where a spreadsheet splits CSV files on ";" (much of Europe), a page title like
"Home;=1+1" opens as two cells, the second a formula. Quoting does not stop it:
split on ";", a quote only counts at the start of a field, and after the first
column ours sits in the middle of one. So a "'" now goes after any ";", tab or
line break that a formula character follows (spaces or '"' allowed between).

What is checked here is how the bytes split, read back by Python's CSV reader
and by a plain split on ";", tabs and line breaks. How Excel or Numbers then show the
cell is not tested here.
"""
import csv
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "server"))
import export  # noqa: E402

TRICKY = ["Home;=1+1", "Home; =1+1", 'Home;"=1+1', "Home\n=1+1", "Home\r\n=1+1", "Home;;@x",
          "Shoes; -20% off", "Home\t+cmd", 'Home; " =1+1', "Home; \n=1+1", "Home;\t=1+1", "Home\r=1+1"]
PLAIN = ["a;b", "C++; notes", "Café; menu", "plain title"]
FORMULA = ("=", "+", "-", "@")


def starts_a_formula(cell):
    return cell.lstrip(' "').startswith(FORMULA)


class NoCellStartsAFormula(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="dn-formula-")
        self.addCleanup(shutil.rmtree, self.d, True)

    def export(self, titles):
        # The title goes in the SECOND column: in the first, quoting looks like it works.
        path = os.path.join(self.d, f"out{len(os.listdir(self.d))}.csv")
        receipt = export.write_export(path, ["date", "pageTitle", "views"],
                                      [["20261227", t, "5"] for t in titles], {"source": "ga4"})
        with open(path, newline="", encoding="utf-8") as f:
            text = f.read()
        return receipt, text

    def test_split_on_semicolons_no_cell_starts_a_formula(self):
        for title in TRICKY:
            with self.subTest(title=title):
                _, text = self.export([title])
                by_reader = [c for row in csv.reader(text.splitlines(True), delimiter=";") for c in row]
                by_split = [c for line in text.splitlines() for part in line.split(";") for c in part.split("\t")]
                self.assertFalse([c for c in by_reader + by_split if starts_a_formula(c)],
                                 f"{title!r} wrote {text!r}")

    def test_read_normally_the_title_keeps_its_words_and_the_mark_is_counted(self):
        receipt, text = self.export(TRICKY)
        titles = [row[1] for row in list(csv.reader(text.splitlines(True)))[1:]]
        for before, after in zip(TRICKY, titles):
            self.assertEqual(after.replace("'", ""), before.replace("'", ""))
        self.assertEqual(receipt["formula_cells_neutralized"], len(TRICKY))

    def test_ordinary_titles_are_unchanged(self):
        receipt, text = self.export(PLAIN)
        titles = [row[1] for row in list(csv.reader(text.splitlines(True)))[1:]]
        self.assertEqual(titles, PLAIN)
        self.assertEqual(receipt["formula_cells_neutralized"], 0)

    def test_a_negative_number_is_still_a_number(self):
        self.assertEqual(export.neutralize_cell("-12.5"), "-12.5")


if __name__ == "__main__":
    unittest.main()
