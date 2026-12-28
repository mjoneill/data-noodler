"""The installer's helpers start Python in isolated mode, so a folder of planted
modules cannot run code through them.

`python -c ...` and `python -m ...` put the folder they are started in at the
front of the import path. The installer's helpers run from wherever the
person happens to be (often Downloads, where the package was unzipped), so a
`json.py` or `pip/` sitting there would run instead of the real one. `-I`
leaves that folder off the path.

Two kinds of row:
- every Python command the helpers start carries `-I` straight after the
  interpreter (some commands, like `import sys`, import nothing a folder
  could shadow, so only this row can see them);
- each of those commands, run for real from a folder holding planted modules
  of the names they import, loads none of them.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

DIST = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(DIST, "installer"))
import bootstrap_config  # noqa: E402
import probe  # noqa: E402
import upgrade  # noqa: E402

PY = sys.executable
PLANTED = ("json", "mcp", "analytics_mcp", "venv", "verify", "pip")


def plant(folder, mark):
    """A module (or package) of each planted name, each recording that it ran."""
    for name in PLANTED:
        line = f"open({mark!r}, 'a').write({name!r} + '\\n')\n"
        if name == "pip":
            os.makedirs(os.path.join(folder, "pip"), exist_ok=True)
            for f in ("__init__.py", "__main__.py"):
                with open(os.path.join(folder, "pip", f), "w") as h:
                    h.write(line)
        else:
            with open(os.path.join(folder, f"{name}.py"), "w") as h:
                h.write(line)


class Recorder:
    """Stands in for the helpers' process runner and keeps every command."""

    def __init__(self, result=(0, "")):
        self.cmds, self.result = [], result

    def run(self, cmd, *a, **k):
        self.cmds.append(list(cmd))
        if cmd[1:4] == ["-I", "-m", "venv"] or cmd[1:3] == ["-m", "venv"]:
            os.makedirs(os.path.join(cmd[-1], "bin"), exist_ok=True)
            open(os.path.join(cmd[-1], "bin", "python"), "w").close()
        return self.result

    def subprocess_run(self, cmd, *a, **k):
        self.cmds.append(list(cmd))
        return types.SimpleNamespace(returncode=0, stdout="{}", stderr="")


def helper_commands(tmp):
    """Every Python command the three helpers start, from a recorder."""
    rec = Recorder()
    with mock.patch.object(probe.subprocess, "run", rec.subprocess_run):
        probe.probe_dependencies(PY)
        bootstrap_config.interpreter_can_run_the_servers(PY)
    venv_dir = os.path.join(tmp, "venv")
    os.makedirs(venv_dir)
    plan = types.SimpleNamespace(venv_python=os.path.join(venv_dir, "bin", "python"), base_python=PY,
                                 venv_dir=venv_dir, old_venv=os.path.join(tmp, "old"), dist=DIST,
                                 constraints=os.path.join(DIST, "installer", "constraints.txt"),
                                 config_path=os.path.join(tmp, "config.json"), ga_home=tmp, platform="darwin")
    up = Recorder(result=(0, '{"analytics-mcp": 1, "data-noodler": 1}'))
    with mock.patch.object(upgrade, "run", up.run), mock.patch.object(upgrade.shutil, "which", return_value=None):
        upgrade.preflight(plan, [], running=[])
        try:
            upgrade.rebuild_venv(plan, lambda *_: None)
        except Exception:   # it moves folders a stand-in plan does not have; the commands are what matter
            pass
        try:
            upgrade.prove_venv(plan, lambda *_: None)
        except Exception:
            pass
    pythons = {PY, plan.venv_python, plan.base_python}
    return [c for c in rec.cmds + up.cmds if c and c[0] in pythons and ("-c" in c or "-m" in c)]


class EveryPythonCommandIsIsolated(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dn-iso-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_every_command_carries_dash_I_after_the_interpreter(self):
        cmds = helper_commands(self.tmp)
        kinds = {(c[c.index("-m") + 1] if "-m" in c else "-c") for c in cmds}
        # the set this row is about: if a helper stops starting one of these, the row says so
        self.assertTrue({"-c", "venv", "pip"} <= kinds, f"expected -c, venv and pip commands, got {sorted(kinds)}")
        for c in cmds:
            with self.subTest(cmd=" ".join(c)[:120]):
                self.assertEqual(c[1], "-I", f"not isolated: {c[:4]}")

    def test_run_from_a_folder_of_planted_modules_none_of_them_loads(self):
        cmds = helper_commands(self.tmp)
        folder = os.path.join(self.tmp, "Downloads")
        os.makedirs(folder)
        mark = os.path.join(self.tmp, "planted-ran.txt")
        plant(folder, mark)
        ran = 0
        for c in cmds:
            # the real commands, made harmless: pip only reports its version, venv only prints its help, and the
            # server check gets a config that does not exist, so it fails fast after its imports
            c = list(c)
            if "-m" in c and c[c.index("-m") + 1] == "pip":
                c = c[: c.index("-m") + 2] + ["--version"]
            elif "-m" in c and c[c.index("-m") + 1] == "venv":
                c = c[: c.index("-m") + 2] + ["--help"]
            c[0] = PY
            with self.subTest(cmd=" ".join(c)[:120]):
                try:
                    subprocess.run(c, cwd=folder, capture_output=True, timeout=60)
                except subprocess.TimeoutExpired:
                    pass
                ran += 1
                loaded = open(mark).read().split() if os.path.exists(mark) else []
                self.assertEqual(loaded, [], f"planted modules ran: {loaded}")
        self.assertGreaterEqual(ran, 5)

    def test_control_the_planted_folder_does_load_without_dash_I(self):
        folder = os.path.join(self.tmp, "Downloads")
        os.makedirs(folder)
        mark = os.path.join(self.tmp, "planted-ran.txt")
        plant(folder, mark)
        subprocess.run([PY, "-c", "import json"], cwd=folder, capture_output=True, timeout=60)
        subprocess.run([PY, "-m", "pip", "--version"], cwd=folder, capture_output=True, timeout=60)
        self.assertEqual(sorted(set(open(mark).read().split())), ["json", "pip"],
                         "without -I the planted modules run, so the row above can see them")


class EveryPythonCommandInTheGuidesIsIsolated(unittest.TestCase):
    """The guides' command lines (their fenced code blocks) are run as
    written, often from Downloads, so each Python -c or -m one carries -I too. pip's own -c (its constraints
    file) and uv's are not Python's and are left alone."""

    PYTHON = re.compile(r'(?:python[0-9.]*(?:\.exe)?|\$PY3|<python>|<venv_python>)["\']?\s+-[cm]\b')
    ISOLATED = re.compile(r'(?:python[0-9.]*(?:\.exe)?|\$PY3|<python>|<venv_python>)["\']?\s+-I\s+-[cm]\b')

    def test_no_guide_line_starts_python_without_dash_I(self):
        root = os.path.join(DIST, "skills")
        isolated, missing = 0, []
        for folder, _, files in os.walk(root):
            for name in files:
                if not name.endswith(".md"):
                    continue
                path = os.path.join(folder, name)
                fenced = False
                with open(path, encoding="utf-8") as f:
                    for n, line in enumerate(f, 1):
                        if line.lstrip().startswith("```"):
                            fenced = not fenced
                            continue
                        if not fenced:
                            continue    # prose naming a tool, not a command to run
                        isolated += len(self.ISOLATED.findall(line))
                        for m in self.PYTHON.finditer(line):
                            missing.append(f"{os.path.relpath(path, DIST)}:{n}: {line.strip()[:100]}")
        self.assertEqual(missing, [], "Python started without -I")
        self.assertGreater(isolated, 5, "the scan reaches the guides' isolated commands, so it can see the others")


if __name__ == "__main__":
    unittest.main()
