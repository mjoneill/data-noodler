"""Checking whether exports are git-ignored runs nothing from the repository.

_git_warning asks git whether _outputs/ is ignored. git runs the program a
folder's core.fsmonitor setting names when it looks at the working tree. A
normal clone does not carry that setting, but a copied or unzipped folder can,
so the check could start a program the folder chose. It now passes
-c core.fsmonitor=false to every git call.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "server"))
sys.path.insert(0, os.path.join(ROOT, "installer"))

try:
    import data_noodler
    HAVE_SERVER = True
except ImportError:
    HAVE_SERVER = False


@unittest.skipUnless(HAVE_SERVER and shutil.which("git") and os.name != "nt", "needs the server's deps, git, POSIX")
class TheGitCheckRunsNoHook(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dn-git-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.project = os.path.join(self.dir, "project")
        os.makedirs(self.project)
        self.mark = os.path.join(self.dir, "hook-ran")
        hook = os.path.join(self.dir, "hook.sh")
        with open(hook, "w") as f:
            f.write(f"#!/bin/sh\necho ran >> '{self.mark}'\nexit 1\n")
        os.chmod(hook, 0o755)
        git = lambda *a: subprocess.run(["git", "-C", self.project, *a], check=True, capture_output=True)
        git("init", "-q")
        git("config", "core.fsmonitor", hook)

    def test_control_git_does_run_the_folders_hook(self):
        subprocess.run(["git", "-C", self.project, "status", "--porcelain"], capture_output=True)
        self.assertTrue(os.path.exists(self.mark), "the planted setting runs under plain git, so the row below can see it")

    def test_the_check_runs_no_hook_and_still_warns(self):
        warning = data_noodler._git_warning(os.path.join(self.project, "_outputs"))
        self.assertFalse(os.path.exists(self.mark), "the export check ran the folder's own program")
        self.assertIsNotNone(warning, "and it still says _outputs/ is not ignored")


if __name__ == "__main__":
    unittest.main()
