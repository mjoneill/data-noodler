"""#2132 item 4: an install records where it came from.

install.py writes <home>/install-record.json when it finishes: the package
version, the folder it was installed from, the git commit when that folder
is a clone, and the time. --plan and probe.py read the version from it.
Writing it can never fail an install that otherwise succeeded (Wren's
condition 1, decision on #2132)."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "installer"))

import install_record  # noqa: E402


def _fake_repo(version="1.2.3"):
    repo = tempfile.mkdtemp()
    d = os.path.join(repo, "data-noodler", "marketplace", "plugins",
                     "data-noodler", ".codex-plugin")
    os.makedirs(d)
    with open(os.path.join(d, "plugin.json"), "w") as f:
        json.dump({"version": version}, f)
    return repo


class TestBuild(unittest.TestCase):

    def setUp(self):
        self.repo = _fake_repo()
        self.addCleanup(shutil.rmtree, self.repo, True)

    def test_it_names_the_version_the_folder_and_the_time(self):
        rec = install_record.build(self.repo, now="2026-11-28T20:00:00Z")
        self.assertEqual(rec["version"], "1.2.3")
        self.assertEqual(rec["source"], self.repo)
        self.assertEqual(rec["recorded_at"], "2026-11-28T20:00:00Z")

    def test_a_relative_folder_is_recorded_whole(self):
        # Wren's survivor on PR #66.
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(os.path.dirname(self.repo))
        rec = install_record.build(os.path.basename(self.repo))
        self.assertTrue(os.path.isabs(rec["source"]))
        self.assertEqual(os.path.realpath(rec["source"]), os.path.realpath(self.repo))

    def test_a_folder_that_is_not_a_clone_has_no_commit(self):
        rec = install_record.build(self.repo, git=lambda repo: self.fail("asked git"))
        self.assertIsNone(rec["commit"])

    def test_a_clone_names_its_commit(self):
        os.makedirs(os.path.join(self.repo, ".git"))
        rec = install_record.build(self.repo, git=lambda repo: "a" * 40)
        self.assertEqual(rec["commit"], "a" * 40)

    def test_a_git_that_fails_is_no_commit_not_an_error(self):
        os.makedirs(os.path.join(self.repo, ".git"))
        rec = install_record.build(self.repo, git=lambda repo: None)
        self.assertIsNone(rec["commit"])

    def test_the_real_clone_names_its_head(self):
        if not os.path.exists(os.path.join(REPO, ".git")):
            self.skipTest("UNAVAILABLE: this package is not a git clone (a skip is not a pass)")
        head = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()
        self.assertEqual(install_record.build(REPO)["commit"], head)

    def test_the_time_defaults_to_now_in_utc(self):
        self.assertRegex(install_record.build(self.repo)["recorded_at"],
                         r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


class TestReadAndWrite(unittest.TestCase):

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)

    def test_what_is_written_is_read_back(self):
        rec = {"version": "1.2.3", "source": "/x", "commit": None, "recorded_at": "t"}
        install_record.write(self.home, rec)
        self.assertEqual(install_record.read(self.home), (rec, None))

    def test_no_record_is_none_without_an_error(self):
        self.assertEqual(install_record.read(self.home), (None, None))

    def test_an_unreadable_record_is_none_with_an_error(self):
        with open(os.path.join(self.home, install_record.NAME), "w") as f:
            f.write("{not json")
        rec, error = install_record.read(self.home)
        self.assertIsNone(rec)
        self.assertTrue(error)

    def test_a_record_that_is_not_an_object_is_an_error(self):
        with open(os.path.join(self.home, install_record.NAME), "w") as f:
            f.write("[1, 2]")
        rec, error = install_record.read(self.home)
        self.assertIsNone(rec)
        self.assertTrue(error)


class TestNeverFailsTheInstall(unittest.TestCase):

    def test_a_write_that_raises_warns_and_returns_false(self):
        repo = _fake_repo()
        self.addCleanup(shutil.rmtree, repo, True)
        said = []
        with mock.patch.object(install_record, "write", side_effect=OSError("disk full")):
            ok = install_record.record_install("/h", repo, log=said.append)
        self.assertFalse(ok)
        self.assertEqual(len(said), 1)
        self.assertIn("warning", said[0].lower())
        self.assertIn("disk full", said[0])

    def test_a_package_with_no_version_still_installs(self):
        repo = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, repo, True)
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        said = []
        self.assertTrue(install_record.record_install(home, repo, log=said.append))
        self.assertIsNone(install_record.read(home)[0]["version"])


class TestRemaining(unittest.TestCase):
    """#2132 item 6: what remained when the upgrade finished, with the time.
    A snapshot, never a checklist that ticks off (Wren's label)."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        self.rec = {"version": "0.9.15", "source": "/s", "commit": None, "recorded_at": "t"}
        install_record.write(self.home, self.rec)

    def test_it_is_added_beside_what_the_record_already_says(self):
        ok = install_record.add_remaining(self.home, ["a", "b"], now="2026-11-28T21:00:00Z")
        self.assertTrue(ok)
        rec, _ = install_record.read(self.home)
        self.assertEqual(rec["remaining"], {"as_of": "2026-11-28T21:00:00Z", "items": ["a", "b"]})
        for key, value in self.rec.items():
            self.assertEqual(rec[key], value)

    def test_a_second_upgrade_replaces_it_whole(self):
        install_record.add_remaining(self.home, ["a", "b"], now="1")
        install_record.add_remaining(self.home, ["c"], now="2")
        self.assertEqual(install_record.read(self.home)[0]["remaining"], {"as_of": "2", "items": ["c"]})

    def test_with_no_record_nothing_is_written(self):
        os.remove(install_record.path_in(self.home))
        said = []
        self.assertFalse(install_record.add_remaining(self.home, ["a"], log=said.append))
        self.assertFalse(os.path.exists(install_record.path_in(self.home)))
        self.assertEqual(said, [], "the install already warned that the record is missing")

    def test_a_write_that_fails_warns_and_never_raises(self):
        said = []
        with mock.patch.object(install_record, "write", side_effect=OSError("disk full")):
            self.assertFalse(install_record.add_remaining(self.home, ["a"], log=said.append))
        self.assertEqual(len(said), 1)
        self.assertIn("disk full", said[0])


class TestInstallWritesIt(unittest.TestCase):
    """install.py, run for real with --payload-only into a fake home."""

    def test_a_payload_install_leaves_a_record(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        ga_home = os.path.join(home, ".config", "data-noodler")
        env = dict(os.environ, HOME=home, USERPROFILE=home)
        env.pop("DATA_NOODLER_CONFIG", None)
        proc = subprocess.run(
            [sys.executable, os.path.join(ROOT, "installer", "install.py"),
             "--repo-root", REPO, "--home", ga_home, "--payload-only"],
            capture_output=True, text=True, env=env, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        rec, error = install_record.read(ga_home)
        self.assertIsNone(error)
        with open(os.path.join(ROOT, "marketplace", "plugins", "data-noodler",
                               ".codex-plugin", "plugin.json")) as f:
            self.assertEqual(rec["version"], json.load(f)["version"])
        self.assertEqual(os.path.normpath(rec["source"]), os.path.normpath(REPO))

    def test_a_dry_run_writes_no_record(self):
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        ga_home = os.path.join(home, ".config", "data-noodler")
        env = dict(os.environ, HOME=home, USERPROFILE=home)
        subprocess.run(
            [sys.executable, os.path.join(ROOT, "installer", "install.py"),
             "--repo-root", REPO, "--home", ga_home, "--dry-run", "--payload-only"],
            capture_output=True, text=True, env=env, timeout=120)
        self.assertFalse(os.path.exists(os.path.join(ga_home, install_record.NAME)))


if __name__ == "__main__":
    unittest.main()
