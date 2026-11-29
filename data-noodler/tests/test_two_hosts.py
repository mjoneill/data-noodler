"""same_path() judges two spellings of one path by the host's own rules."""

import ntpath
import os
import posixpath
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import two_hosts  # noqa: E402


class TestSamePath(unittest.TestCase):
    def test_a_separator_kept_from_the_caller_is_the_same_path_on_windows(self):
        self.assertTrue(two_hosts.same_path(
            r"C:\Users\example/x.json", r"C:\Users\example\x.json", flavor=ntpath))

    def test_windows_folds_case_and_posix_does_not(self):
        self.assertTrue(two_hosts.same_path(
            r"C:\Users\Example\x.json", r"c:\users\example\X.JSON", flavor=ntpath))
        self.assertFalse(two_hosts.same_path(
            "/Users/Example/x.json", "/users/example/x.json", flavor=posixpath))

    def test_redundant_parts_do_not_matter(self):
        self.assertTrue(two_hosts.same_path(
            "/a/b/../c//d/", "/a/c/d", flavor=posixpath))

    def test_different_paths_stay_different(self):
        self.assertFalse(two_hosts.same_path(
            r"C:\Users\example\x.json", r"C:\Users\example\y.json", flavor=ntpath))
        self.assertFalse(two_hosts.same_path("/a/b", "/a/c", flavor=posixpath))

    def test_case_is_judged_by_the_path_module_and_the_disk_is_not_asked(self):
        # A macOS disk usually opens "/a/X" and "/a/x" as one file. The
        # helper reads nothing, so by POSIX rules they stay different.
        self.assertFalse(two_hosts.same_path("/a/X", "/a/x", flavor=posixpath))

    def test_a_link_is_not_followed(self):
        # /tmp and /private/tmp are one folder on macOS and two paths here:
        # the comparison reads nothing on disk.
        self.assertFalse(two_hosts.same_path(
            "/tmp/x", "/private/tmp/x", flavor=posixpath))

    def test_the_default_is_this_hosts_rules(self):
        here = os.path.join("a", "b")
        self.assertTrue(two_hosts.same_path(here, os.path.join("a", ".", "b")))


if __name__ == "__main__":
    unittest.main()
