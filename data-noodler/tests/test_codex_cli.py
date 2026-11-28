"""#2132 item 3: finding Codex and reading its marketplaces, shared by
probe.py and upgrade.py so the two can't disagree about what Codex has."""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installer"))

import codex_cli  # noqa: E402

LISTING = (
    "MARKETPLACE             ROOT\n"
    "openai-bundled          /h/.codex/.tmp/bundled-marketplaces/openai-bundled\n"
    "data-noodler            /h/.config/data-noodler/marketplace\n")


class TestFindCodex(unittest.TestCase):

    def test_codex_on_the_path_is_found_first(self):
        got = codex_cli.find_codex("darwin", which=lambda n: "/opt/bin/codex",
                                   exists=lambda p: True)
        self.assertEqual(got, ("/opt/bin/codex", "path"))

    def test_the_chatgpt_apps_own_copy_is_found_on_a_mac(self):
        got = codex_cli.find_codex(
            "darwin", which=lambda n: None,
            exists=lambda p: p == codex_cli.CHATGPT_APP_CODEX)
        self.assertEqual(got, (codex_cli.CHATGPT_APP_CODEX, "chatgpt_app"))

    def test_the_mac_app_path_is_never_used_on_windows(self):
        got = codex_cli.find_codex("win32", which=lambda n: None,
                                   exists=lambda p: True)
        self.assertEqual(got, (None, None))

    def test_nothing_found_is_none(self):
        got = codex_cli.find_codex("darwin", which=lambda n: None,
                                   exists=lambda p: False)
        self.assertEqual(got, (None, None))


class TestMarketplaces(unittest.TestCase):

    def test_names_are_the_first_word_of_each_row_without_the_header(self):
        names = codex_cli.marketplaces("/c", runner=lambda c: (0, LISTING))
        self.assertEqual(names, ["openai-bundled", "data-noodler"])

    def test_blank_lines_are_not_marketplaces(self):
        names = codex_cli.marketplaces("/c", runner=lambda c: (0, "\n" + LISTING + "\n\n"))
        self.assertEqual(names, ["openai-bundled", "data-noodler"])

    def test_a_failed_listing_is_none_not_empty(self):
        self.assertIsNone(codex_cli.marketplaces("/c", runner=lambda c: (2, "error")))
        self.assertIsNone(codex_cli.marketplaces("/c", runner=lambda c: None))

    def test_an_empty_listing_is_an_empty_list(self):
        self.assertEqual(codex_cli.marketplaces(
            "/c", runner=lambda c: (0, "MARKETPLACE  ROOT\n")), [])

    def test_the_runner_gets_the_codex_found(self):
        seen = []
        codex_cli.marketplaces("/x/codex", runner=lambda c: seen.append(c) or (0, ""))
        self.assertEqual(seen, ["/x/codex"])


if __name__ == "__main__":
    unittest.main()
