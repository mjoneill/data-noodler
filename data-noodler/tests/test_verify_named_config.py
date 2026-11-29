"""verify.py --config takes an app's name as well as a path.

A literal path is not always available to the person running the command: a
Microsoft Store Claude Desktop keeps its config under a folder whose name has
a per-install suffix (Packages\\Claude_<suffix>), and the path an agent sees
from inside the app can differ from the one the user's own PowerShell window
sees. `--config claude_desktop` resolves the path with the same function
install.py uses to register, so the check reads the file the registration
wrote.
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import two_hosts  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, "data-noodler", "installer"))

import harness_paths  # noqa: E402
import verify  # noqa: E402


class TestANamedConfigResolvesLikeTheInstall(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, self.root, True)

    def test_claude_desktop_uses_the_installs_resolver(self):
        want = os.path.join(self.root, "Claude", "claude_desktop_config.json")
        with mock.patch.object(harness_paths, "claude_desktop_config",
                               return_value=want) as resolver:
            out = io.StringIO()
            with redirect_stdout(out):
                got = verify.resolve_config("claude_desktop")
        self.assertEqual(got, want)
        resolver.assert_called_once_with()
        self.assertIn("claude_desktop: using " + want, out.getvalue())

    def test_claude_code_uses_the_installs_resolver(self):
        want = os.path.join(self.root, ".claude.json")
        with mock.patch.object(harness_paths, "claude_code_config",
                               return_value=want):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(verify.resolve_config("claude_code"), want)

    def test_no_desktop_install_is_said_plainly(self):
        with mock.patch.object(harness_paths, "claude_desktop_config",
                               return_value=None):
            with self.assertRaises(verify.VerifyError) as caught:
                verify.resolve_config("claude_desktop")
        self.assertIn("Claude Desktop", str(caught.exception))
        self.assertIn("CLAUDE_USER_DATA_DIR", str(caught.exception))

    def test_a_path_is_still_a_path(self):
        p = os.path.join(self.root, "x.json")
        self.assertEqual(verify.resolve_config(p), p)
        # expanduser keeps the separator the caller wrote, so on Windows
        # "~/x.json" comes back with one "/": compared as paths.
        got = verify.resolve_config("~/x.json")
        self.assertNotIn("~", got)
        self.assertTrue(two_hosts.same_path(
            got, os.path.join(os.path.expanduser("~"), "x.json")), got)

    def test_the_same_resolver_reads_a_store_install(self):
        # End to end through harness_paths, no mock: a Store-style folder with
        # a suffix is found by name, which is what a typed path cannot do.
        local = os.path.join(self.root, "AppData", "Local")
        roaming = os.path.join(local, "Packages", "Claude_abc123", "LocalCache",
                               "Roaming", "Claude")
        os.makedirs(roaming)
        env = {"LOCALAPPDATA": local, "APPDATA": os.path.join(
            self.root, "AppData", "Roaming")}
        with mock.patch.object(harness_paths.os, "environ", env), \
                mock.patch.object(harness_paths.sys, "platform", "win32"), \
                mock.patch.object(harness_paths.os.path, "expanduser",
                                  side_effect=lambda p: p.replace("~", self.root)):
            with redirect_stdout(io.StringIO()):
                got = verify.resolve_config("claude_desktop")
        self.assertEqual(got, os.path.join(roaming, "claude_desktop_config.json"))

    def test_the_command_reads_the_resolved_file(self):
        cfg = os.path.join(self.root, "claude_desktop_config.json")
        with open(cfg, "w", encoding="utf-8") as f:
            f.write('{"mcpServers": {}}')
        out = io.StringIO()
        with mock.patch.object(harness_paths, "claude_desktop_config",
                               return_value=cfg), \
                mock.patch.object(sys, "argv",
                                  ["verify.py", "--config", "claude_desktop"]), \
                redirect_stdout(out):
            verify.main()
        self.assertIn("claude_desktop: using " + cfg, out.getvalue())
        self.assertIn("No matching mcpServers entries in " + cfg, out.getvalue())


if __name__ == "__main__":
    unittest.main()
