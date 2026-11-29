"""Codex on native Windows gets its servers added directly.

The plugin starts its servers through /bin/sh, which native Windows does
not have. On Windows the install empties the installed plugin's server
list, so the plugin carries only the skill, and the installer prints the
`codex mcp add` commands that add both servers with the same interpreter,
script and environment the Claude apps get there. Elsewhere nothing
changes.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installer"))

import install  # noqa: E402
import register  # noqa: E402

DN_HOME = r"C:\Users\example\.config\data-noodler"
VENV_PY = r"C:\Users\example\.config\data-noodler\venv\Scripts\python.exe"
ADC = r"C:\Users\example\.config\gcloud\data-noodler-credential.json"
CODEX = r"C:\Users\Jane Doe\AppData\Roaming\npm\codex.cmd"


def windows_entries():
    return register.server_entries(DN_HOME, platform="win32",
                                   venv_python=VENV_PY, adc_file=ADC)


class TestTheCodexCommands(unittest.TestCase):

    def setUp(self):
        self.entries = windows_entries()
        self.commands = {argv[3]: argv for argv in
                         register.codex_add_commands(CODEX, self.entries)}

    def test_one_command_per_server(self):
        self.assertEqual(set(self.commands), {"analytics-mcp", "data-noodler"})
        for argv in self.commands.values():
            self.assertEqual(argv[:3], [CODEX, "mcp", "add"])

    def test_each_command_starts_what_the_claude_entry_starts(self):
        for name, entry in self.entries.items():
            argv = self.commands[name]
            after = argv[argv.index("--") + 1:]
            self.assertEqual(after, [entry["command"], *entry["args"]], name)
            self.assertNotIn("/bin/sh", " ".join(argv))

    def test_each_command_carries_the_whole_environment(self):
        for name, entry in self.entries.items():
            argv = self.commands[name]
            before = argv[:argv.index("--")]
            given = {before[i + 1] for i, a in enumerate(before) if a == "--env"}
            self.assertEqual(given, {f"{k}={v}" for k, v in entry["env"].items()},
                             name)
            self.assertIn(f"GOOGLE_APPLICATION_CREDENTIALS={ADC}", given)

    def test_the_installer_prints_them_on_windows_only(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            install.print_codex_commands(self.entries, platform="win32",
                                         find=lambda p: (CODEX, "path"))
        self.assertIn("codex mcp list", out.getvalue())
        lines = [l for l in out.getvalue().splitlines() if " mcp add " in l]
        self.assertEqual(len(lines), 2)
        for line in lines:
            # PowerShell reads a line starting with a quoted path as an
            # expression; the call operator makes it a command.
            self.assertTrue(line.strip().startswith('& "C:\\Users\\Jane Doe'), line)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            install.print_codex_commands(self.entries, platform="darwin",
                                         find=lambda p: (CODEX, "path"))
        self.assertNotIn("mcp add", out.getvalue())

    def test_no_codex_prints_no_commands(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            install.print_codex_commands(self.entries, platform="win32",
                                         find=lambda p: (None, None))
        self.assertIn("not installed", out.getvalue())
        self.assertNotIn("mcp add", out.getvalue())


class TestTheInstalledPluginOnWindows(unittest.TestCase):

    def _installed_servers(self, platform):
        with tempfile.TemporaryDirectory() as home:
            ga_home = os.path.join(home, ".config", "data-noodler")
            install.install_payload(os.path.dirname(ROOT), ga_home, home=home,
                                    platform=platform)
            market = os.path.join(ga_home, "marketplace")
            with open(os.path.join(market, *install.PLUGIN_SERVERS),
                      encoding="utf-8") as f:
                servers = json.load(f)
            with open(os.path.join(market, "plugins", "data-noodler",
                                   ".codex-plugin", "plugin.json"),
                      encoding="utf-8") as f:
                manifest = json.load(f)
        return servers, manifest

    def test_on_windows_the_plugin_declares_no_servers(self):
        servers, manifest = self._installed_servers("win32")
        self.assertEqual(servers, {"mcpServers": {}})
        # plugin.json still names the file, so the file must still be there.
        self.assertEqual(manifest["mcpServers"], "./.mcp.json")

    def test_elsewhere_the_plugin_keeps_its_servers(self):
        servers, _ = self._installed_servers("darwin")
        self.assertEqual(set(servers["mcpServers"]), {"analytics-mcp", "data-noodler"})

    def test_the_shipped_plugin_is_unchanged(self):
        with open(os.path.join(ROOT, "marketplace", *install.PLUGIN_SERVERS),
                  encoding="utf-8") as f:
            shipped = json.load(f)
        self.assertEqual(set(shipped["mcpServers"]), {"analytics-mcp", "data-noodler"})

    def test_printing_the_commands_installs_nothing(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as home:
            ga_home = os.path.join(home, ".config", "data-noodler")
            r = sp.run([sys.executable, "-I", os.path.join(ROOT, "installer", "install.py"),
                        "--home", ga_home, "--codex-commands"],
                       capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, HOME=home, USERPROFILE=home))
            out = r.stdout + r.stderr
            self.assertNotIn("Traceback", out)
            if sys.platform.startswith("win"):
                # No machine config in an empty home: a Windows registration
                # needs its paths, so it refuses and names the step that
                # writes them.
                self.assertIn("bootstrap_config.py", out)
            else:
                self.assertEqual(r.returncode, 0, out)
            self.assertFalse(os.path.exists(ga_home), "the payload was installed")

    def test_on_windows_the_inputs_load_without_an_earlier_step(self):
        # Run in a fresh interpreter so nothing else has put the server
        # folder on the path first; a missing config is the expected stop.
        import subprocess as sp
        code = ("import sys; sys.path.insert(0, %r); import install\n"
                "try:\n    install.registration_inputs(%r, platform='win32')\n"
                "except install.InstallError as e:\n    print('refused:', e)\n"
                % (os.path.join(ROOT, "installer"),
                   os.path.join(tempfile.gettempdir(), "no-such", "config.json")))
        r = sp.run([sys.executable, "-I", "-c", code], capture_output=True,
                   text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("refused:", r.stdout)


class TestTheSkillSaysSo(unittest.TestCase):

    def test_the_skill_uses_the_printed_commands(self):
        with open(os.path.join(ROOT, "skills", "data-noodler-setup", "SKILL.md"),
                  encoding="utf-8") as f:
            skill = " ".join(f.read().split())
        self.assertIn("install.py\" --codex-commands", skill)
        self.assertIn("empty server list", skill)
        self.assertNotIn("try `codex mcp add` first", skill)


if __name__ == "__main__":
    unittest.main()
