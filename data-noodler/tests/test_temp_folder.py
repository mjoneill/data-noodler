"""One temporary folder for the whole test run, removed when the run ends.

Most tests here make temporary folders and do not remove them, so a full run
used to leave hundreds behind, on every computer it ran on. This file gives
the run a single folder of its own. unittest imports every test file before it
runs the first test, so importing this one is enough: a new test cannot forget
it, and no other test file has to know about it. What a test makes with
tempfile lands inside, and so does what a program started by a test makes when
it is handed this process's environment.

A run that names other files and leaves this one out is not covered, and
neither is a program started without this process's environment.
"""
import atexit
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# Every name tempfile reads, on every platform.
NAMES = ("TMPDIR", "TEMP", "TMP")


def _is_link(path):
    """A symbolic link, or a Windows junction where Python can tell."""
    return os.path.islink(path) or getattr(os.path, "isjunction",
                                           lambda _: False)(path)


def _remove(folder, owner):
    """Remove the run's own folder, and only from the process that made it."""
    if os.getpid() != owner:
        return
    shutil.rmtree(folder, ignore_errors=True)
    if os.path.lexists(folder):
        # Windows will not remove a read-only file, and no system empties a
        # folder it may not write to. Links are left as they are, so nothing
        # outside the folder is changed.
        for here, folders, files in os.walk(folder):
            for path in (os.path.join(here, n) for n in folders + files):
                if not _is_link(path):
                    try:
                        os.chmod(path, stat.S_IRWXU)
                    except OSError:
                        pass
        shutil.rmtree(folder, ignore_errors=True)
    if os.path.lexists(folder):
        print("The tests' temporary folder could not be removed: " + folder,
              file=sys.stderr)


def use_one_folder():
    """Make the folder, point this process and its children at it, and remove
    it when this process ends. Returns its path."""
    folder = tempfile.mkdtemp(prefix="dn-")
    tempfile.tempdir = folder
    for name in NAMES:
        os.environ[name] = folder
    atexit.register(_remove, folder, os.getpid())
    return folder


RUN_FOLDER = use_one_folder()


def _inside(path, folder):
    return os.path.commonpath([os.path.realpath(path),
                               os.path.realpath(folder)]) == os.path.realpath(folder)


class TheRunHasOneTemporaryFolder(unittest.TestCase):
    def test_what_a_test_makes_is_inside_it(self):
        self.assertTrue(_inside(tempfile.mkdtemp(), RUN_FOLDER))
        fd, path = tempfile.mkstemp()
        os.close(fd)
        self.assertTrue(_inside(path, RUN_FOLDER))

    def test_what_a_program_started_by_a_test_makes_is_inside_it(self):
        made = subprocess.run(
            [sys.executable, "-c", "import tempfile; print(tempfile.mkdtemp())"],
            capture_output=True, text=True, check=True).stdout.strip()
        self.assertTrue(_inside(made, RUN_FOLDER), made)


class TheFolderIsRemovedWhenTheRunEnds(unittest.TestCase):
    def _run(self, body):
        """Import this file in a new process, run `body` there, and return the
        folder that process used."""
        code = ("import os, stat, sys, tempfile\n"
                "sys.path.insert(0, sys.argv[1])\n"
                "import test_temp_folder\n"
                "print(test_temp_folder.RUN_FOLDER)\n" + body)
        p = subprocess.run([sys.executable, "-c", code, HERE, self.outside],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.splitlines()[0]

    def setUp(self):
        self.outside = tempfile.mkdtemp()
        self.kept = os.path.join(self.outside, "kept.txt")
        with open(self.kept, "w") as f:
            f.write("not the run's")

    def test_folders_and_read_only_files_are_gone(self):
        folder = self._run(
            "d = tempfile.mkdtemp()\n"
            "p = os.path.join(d, 'read-only.txt')\n"
            "open(p, 'w').close()\n"
            "os.chmod(p, stat.S_IREAD)\n"
            "if os.name != 'nt': os.chmod(d, stat.S_IREAD | stat.S_IEXEC)\n")
        self.assertFalse(os.path.lexists(folder), folder)

    def test_a_link_goes_and_what_it_points_at_stays(self):
        # The link is in a folder that cannot be emptied as it is, so the
        # step that changes permissions meets it.
        os.chmod(self.outside, stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup(os.chmod, self.outside, stat.S_IRWXU)
        before = os.stat(self.outside).st_mode
        folder = self._run(
            "d = tempfile.mkdtemp()\n"
            "try:\n"
            "    os.symlink(sys.argv[2], os.path.join(d, 'link'),\n"
            "               target_is_directory=True)\n"
            "except (OSError, NotImplementedError):\n"
            "    print('no links here')\n"
            "if os.name != 'nt': os.chmod(d, stat.S_IREAD | stat.S_IEXEC)\n")
        self.assertFalse(os.path.lexists(folder), folder)
        self.assertTrue(os.path.exists(self.kept), "a link was followed")
        self.assertEqual(os.stat(self.outside).st_mode, before)


if __name__ == "__main__":
    unittest.main()
