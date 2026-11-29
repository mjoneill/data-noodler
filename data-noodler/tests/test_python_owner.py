"""Who owns the Python a venv is built on, read from files only.

A Homebrew Python that Homebrew installed only as another formula's
dependency can be removed by a later brew install or clean-up, and the venv
built on it stops starting. Reading the formula's install receipt tells the
two cases apart without running brew or fetching anything.
"""

import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installer"))

import python_owner  # noqa: E402


class FakeBrew(unittest.TestCase):

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def brew_python(self, on_request, formula="python@3.14",
                    version="3.14.10", receipt=True):
        keg = os.path.join(self.root, "homebrew", "Cellar", formula, version)
        real = os.path.join(keg, "Frameworks", "Python.framework",
                            "Versions", "3.14", "bin")
        os.makedirs(real)
        with open(os.path.join(real, "python3.14"), "w") as f:
            f.write("")
        os.makedirs(os.path.join(keg, "bin"))
        try:
            os.symlink(os.path.join(real, "python3.14"),
                       os.path.join(keg, "bin", "python3.14"))
        except (OSError, NotImplementedError):
            # No links here (Windows without the privilege); Homebrew does
            # not run there either, so the keg path itself is enough.
            return os.path.join(real, "python3.14")
        if receipt:
            with open(os.path.join(keg, "INSTALL_RECEIPT.json"), "w") as f:
                json.dump({"installed_on_request": on_request,
                           "installed_as_dependency": not on_request}, f)
        opt = os.path.join(self.root, "homebrew", "opt")
        os.makedirs(opt, exist_ok=True)
        try:
            os.symlink(keg, os.path.join(opt, formula))
        except (OSError, NotImplementedError):
            return os.path.join(keg, "bin", "python3.14")
        return os.path.join(opt, formula, "bin", "python3.14")


class TestOwner(FakeBrew):

    def test_a_homebrew_python_installed_on_request_is_kept(self):
        o = python_owner.owner(self.brew_python(True))
        self.assertEqual(o["kind"], "homebrew")
        self.assertEqual(o["formula"], "python@3.14")
        self.assertEqual(o["version"], "3.14.10")
        self.assertIs(o["installed_on_request"], True)
        self.assertFalse(python_owner.at_risk(o))

    def test_a_homebrew_python_only_a_dependency_is_at_risk(self):
        o = python_owner.owner(self.brew_python(False))
        self.assertIs(o["installed_on_request"], False)
        self.assertTrue(python_owner.at_risk(o))

    def test_a_missing_receipt_is_unknown_not_safe_or_at_risk(self):
        o = python_owner.owner(self.brew_python(None, receipt=False))
        self.assertEqual(o["kind"], "homebrew")
        self.assertIsNone(o["installed_on_request"])
        self.assertFalse(python_owner.at_risk(o))

    def test_a_receipt_value_that_is_not_true_or_false_is_unknown(self):
        py = self.brew_python(True)
        keg = os.path.join(self.root, "homebrew", "Cellar", "python@3.14",
                           "3.14.10")
        with open(os.path.join(keg, "INSTALL_RECEIPT.json"), "w") as f:
            json.dump({"installed_on_request": "false"}, f)
        self.assertIsNone(python_owner.owner(py)["installed_on_request"])

    def test_the_folder_a_venv_names_resolves_like_the_interpreter(self):
        py = self.brew_python(False)
        o = python_owner.owner(os.path.dirname(py))      # pyvenv.cfg's home
        self.assertEqual(o["formula"], "python@3.14")
        self.assertIs(o["installed_on_request"], False)

    def test_a_uv_managed_python(self):
        d = os.path.join(self.root, ".local", "share", "uv", "python",
                         "cpython-3.14.10-macos-aarch64-none", "bin")
        os.makedirs(d)
        o = python_owner.owner(os.path.join(d, "python3"))
        self.assertEqual(o["kind"], "uv")
        self.assertFalse(python_owner.at_risk(o))

    def test_anything_else_is_other(self):
        d = os.path.join(self.root, "pythons", "bin")
        os.makedirs(d)
        o = python_owner.owner(os.path.join(d, "python3"))
        self.assertEqual(o["kind"], "other")
        self.assertIsNone(o["formula"])

    def test_the_warning_names_the_formula_and_the_fix(self):
        o = python_owner.owner(self.brew_python(False))
        text = python_owner.warning(o)
        self.assertIn("python@3.14", text)
        # Marks it and changes nothing else; `brew install` would also
        # upgrade an outdated formula, which is the Python the venv runs on.
        self.assertIn("brew tab --installed-on-request python@3.14", text)
        self.assertNotIn("brew install python@3.14`", text)

    def test_uvs_own_tool_venv_is_not_a_uv_managed_python(self):
        d = os.path.join(self.root, ".local", "share", "uv", "tools",
                         "analytics-mcp", "bin")
        os.makedirs(d)
        self.assertEqual(
            python_owner.owner(os.path.join(d, "python"))["kind"], "other")

    def test_the_note_says_installed_on_request(self):
        o = python_owner.owner(self.brew_python(True))
        self.assertIn("installed on request", python_owner.note(o))


class TestVenvBase(FakeBrew):

    def test_the_base_is_read_from_pyvenv_cfg(self):
        py = self.brew_python(False)
        venv = os.path.join(self.root, "venv")
        os.makedirs(venv)
        with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
            f.write(f"home = {os.path.dirname(py)}\nversion = 3.14.9\n")
        o = python_owner.for_venv(venv)
        self.assertEqual(o["home"], os.path.dirname(py))
        self.assertEqual(o["formula"], "python@3.14")
        self.assertIs(o["installed_on_request"], False)

    def test_no_pyvenv_cfg_is_none(self):
        self.assertIsNone(python_owner.for_venv(self.root))



class TestThePlanAndTheProbeSayIt(FakeBrew):

    def _rows(self, base):
        import upgrade
        from unittest import mock
        plan = mock.Mock(venv_python="/v/bin/python", base_python=base,
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/g", platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.14.10\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, ready = upgrade.preflight(plan, [], running=[])
        return checks

    def test_the_base_python_row_names_its_owner(self):
        rows = self._rows(self.brew_python(True))
        base = [c for c in rows if c[1] == "base python"][0]
        self.assertIs(base[0], True)
        self.assertIn("python@3.14 3.14.10, installed on request", base[2])
        self.assertEqual([c for c in rows if c[1] == "python owner"], [])

    def test_a_dependency_only_python_gets_a_warning_row_not_a_fix(self):
        rows = self._rows(self.brew_python(False))
        warn = [c for c in rows if c[1] == "python owner"]
        self.assertEqual(len(warn), 1, rows)
        self.assertIsNone(warn[0][0])            # information: never blocks
        self.assertIn("WARNING", warn[0][2])
        self.assertIn("brew tab --installed-on-request python@3.14", warn[0][2])

    def test_the_probe_reports_the_venvs_base_python(self):
        import probe
        py = self.brew_python(False)
        venv = os.path.join(self.root, "venv")
        os.makedirs(os.path.join(venv, "bin"))
        with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
            f.write(f"home = {os.path.dirname(py)}\n")
        out = probe.probe_base_python(os.path.join(venv, "bin", "python"))
        self.assertEqual(out["formula"], "python@3.14")
        self.assertIs(out["installed_on_request"], False)
        self.assertIs(out["at_risk"], True)

    def test_the_probe_without_an_interpreter_says_so(self):
        import probe
        self.assertEqual(probe.probe_base_python(None),
                         {"home": None, "kind": None, "formula": None,
                          "version": None, "installed_on_request": None,
                          "at_risk": None})

    def test_collect_carries_the_base_python_section(self):
        import probe
        from unittest import mock
        with mock.patch.object(probe, "probe_base_python",
                               return_value={"marker": 1}) as m:
            out = probe.collect(check_imports=False)
        self.assertEqual(out["base_python"], {"marker": 1})
        m.assert_called_once()


if __name__ == "__main__":
    unittest.main()
