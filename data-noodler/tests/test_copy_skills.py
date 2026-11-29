"""Skills are refreshed only where this package put them.

A skill folder under ~/.claude/skills can be someone's own working copy; an
upgrade that overwrote it would silently replace their edits. A marker file inside each folder the package installs
is what permits a later refresh. Nothing is ever deleted.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "installer"))

import copy_skills  # noqa: E402

SHIPPED_SKILLS = (
    os.path.join(ROOT, "skills", "data-noodler"),
    os.path.join(ROOT, "skills", "data-noodler-setup"),
)


class TestInstallSkill(unittest.TestCase):

    def setUp(self):
        self.src = tempfile.mkdtemp()
        with open(os.path.join(self.src, "SKILL.md"), "w") as f:
            f.write("new version")
        self.skills = tempfile.mkdtemp()
        self.dest = os.path.join(self.skills, "data-noodler")

    def _install(self, **kw):
        return copy_skills.install_skill("data-noodler", self.src,
                                         self.skills, **kw)

    def _read(self):
        with open(os.path.join(self.dest, "SKILL.md")) as f:
            return f.read()

    def test_a_new_skill_is_installed_with_the_marker(self):
        status, _ = self._install()
        self.assertEqual(status, "installed")
        self.assertTrue(os.path.exists(os.path.join(self.dest,
                                                    copy_skills.MARKER)))

    def test_a_marked_copy_is_refreshed(self):
        self._install()
        with open(os.path.join(self.src, "SKILL.md"), "w") as f:
            f.write("newer version")
        status, _ = self._install()
        self.assertEqual(status, "refreshed")
        self.assertEqual(self._read(), "newer version")

    def test_an_unmarked_folder_is_never_overwritten(self):
        # The maintainer's master copy, or someone's own edits.
        os.makedirs(self.dest)
        with open(os.path.join(self.dest, "SKILL.md"), "w") as f:
            f.write("my unbuilt edits")
        status, detail = self._install()
        self.assertEqual(status, "not-ours-differs")
        self.assertEqual(self._read(), "my unbuilt edits")

    def test_replace_after_a_yes_refreshes_it(self):
        os.makedirs(self.dest)
        with open(os.path.join(self.dest, "SKILL.md"), "w") as f:
            f.write("old copy from an earlier install")
        status, _ = self._install(replace=True)
        self.assertEqual(status, "refreshed")
        self.assertEqual(self._read(), "new version")

    def test_files_no_longer_shipped_are_reported_not_deleted(self):
        self._install()
        stale = os.path.join(self.dest, "old-note.md")
        with open(stale, "w") as f:
            f.write("x")
        with open(os.path.join(self.src, "SKILL.md"), "w") as f:
            f.write("changed")
        status, detail = self._install()
        self.assertTrue(os.path.exists(stale))
        self.assertIn("old-note.md", detail)

    def _stale_after_refresh(self, retire_to, sub=""):
        self._install()
        folder = os.path.join(self.dest, sub)
        os.makedirs(folder, exist_ok=True)
        stale = os.path.join(folder, "old-note.md")
        with open(stale, "w") as f:
            f.write("old guidance")
        with open(os.path.join(self.src, "SKILL.md"), "w") as f:
            f.write("changed")
        return stale, self._install(retire_to=retire_to)

    def test_a_file_no_longer_shipped_leaves_a_marked_folder(self):
        # A file left in a live skill folder can still be loaded as guidance.
        retired = tempfile.mkdtemp()
        stale, (status, detail) = self._stale_after_refresh(retired)
        self.assertEqual(status, "refreshed")
        self.assertFalse(os.path.exists(stale))
        self.assertIn("old-note.md", detail)

    def test_the_file_is_moved_aside_with_its_bytes_never_deleted(self):
        retired = tempfile.mkdtemp()
        _stale, _ = self._stale_after_refresh(retired, sub="references")
        found = [os.path.join(r, f) for r, _d, fs in os.walk(retired)
                 for f in fs]
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].endswith(os.path.join("references",
                                                       "old-note.md")), found)
        with open(found[0]) as f:
            self.assertEqual(f.read(), "old guidance")

    def test_a_folder_left_empty_by_the_move_is_removed(self):
        retired = tempfile.mkdtemp()
        self._stale_after_refresh(retired, sub="references")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "references")))
        self.assertTrue(os.path.exists(os.path.join(self.dest, "SKILL.md")))

    def test_an_empty_folder_the_skill_still_ships_is_kept(self):
        os.makedirs(os.path.join(self.src, "shipped-empty"))
        retired = tempfile.mkdtemp()
        self._stale_after_refresh(retired, sub="references")
        self.assertTrue(os.path.isdir(os.path.join(self.dest, "shipped-empty")))

    def test_a_folder_replaced_on_a_yes_keeps_its_own_extra_files(self):
        # Without the marker the folder was the user's: --replace refreshes
        # what ships and only reports the rest.
        os.makedirs(self.dest)
        own = os.path.join(self.dest, "my-notes.md")
        with open(own, "w") as f:
            f.write("mine")
        status, detail = self._install(replace=True,
                                       retire_to=tempfile.mkdtemp())
        self.assertEqual(status, "refreshed")
        self.assertTrue(os.path.exists(own))
        self.assertIn("my-notes.md", detail)

    def test_the_command_moves_stale_files_into_the_homes_retired_folder(self):
        home = tempfile.mkdtemp()
        p = lambda: subprocess.run(
            [sys.executable, os.path.join(ROOT, "installer", "copy_skills.py"),
             "--ga-home", home, "--dist", ROOT, "--skills-dir", self.skills],
            capture_output=True, text=True)
        first = p()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        stale = os.path.join(self.skills, "data-noodler-setup", "references",
                             "setup.md")
        with open(stale, "w") as f:
            f.write("an old copy")
        again = p()
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertFalse(os.path.exists(stale))
        self.assertTrue(any("setup.md" in f for _r, _d, fs in
                            os.walk(os.path.join(home, "retired-skills"))
                            for f in fs))

    def test_the_command_exits_2_when_a_decision_is_needed(self):
        ga_home = ROOT  # holds marketplace/..., like an installed payload
        os.makedirs(os.path.join(self.skills, "data-noodler-setup"))
        with open(os.path.join(self.skills, "data-noodler-setup", "SKILL.md"),
                  "w") as f:
            f.write("someone's own")
        p = subprocess.run(
            [sys.executable, os.path.join(ROOT, "installer", "copy_skills.py"),
             "--ga-home", ga_home, "--dist", ROOT,
             "--skills-dir", self.skills],
            capture_output=True, text=True)
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("not-ours-differs", p.stdout)


class TestTheCompareReadsContentAndLinksAreNotFollowed(unittest.TestCase):
    """_same_tree once used filecmp's shallow compare, so a file with the
    same size and mtime read as unchanged whatever it held; and a symlinked
    skill folder was followed, so a refresh or an approved replace wrote
    into whatever it pointed at."""

    def setUp(self):
        self.src = tempfile.mkdtemp()
        self.skills = tempfile.mkdtemp()
        self.dest = os.path.join(self.skills, "data-noodler")

    def _write(self, folder, text):
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "SKILL.md")
        with open(path, "w") as f:
            f.write(text)
        os.utime(path, (1_700_000_000, 1_700_000_000))
        return path

    def test_same_size_and_mtime_with_different_content_is_refreshed(self):
        self._write(self.src, "version A")
        copy_skills.install_skill("data-noodler", self.src, self.skills)
        self._write(self.src, "version B")  # same length, same mtime
        status, _ = copy_skills.install_skill("data-noodler", self.src,
                                              self.skills)
        self.assertEqual(status, "refreshed")
        with open(os.path.join(self.dest, "SKILL.md")) as f:
            self.assertEqual(f.read(), "version B")

    def test_a_symlinked_skill_folder_is_left_untouched(self):
        self._write(self.src, "new version")
        elsewhere = tempfile.mkdtemp()
        self._write(elsewhere, "someone's own work")
        with open(os.path.join(elsewhere, copy_skills.MARKER), "w") as f:
            f.write(copy_skills.MARKER_TEXT)
        try:
            os.symlink(elsewhere, self.dest)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"cannot create symlinks here ({exc})")
        for replace in (False, True):
            status, detail = copy_skills.install_skill(
                "data-noodler", self.src, self.skills, replace=replace)
            self.assertEqual(status, "blocked", detail)
            self.assertIn("link", detail)
        with open(os.path.join(elsewhere, "SKILL.md")) as f:
            self.assertEqual(f.read(), "someone's own work")
        self.assertTrue(os.path.islink(self.dest))

    def _link_inside(self, kind):
        # Installed, then a subfolder or a file inside it replaced by a link
        # to someone's own copy.
        os.makedirs(os.path.join(self.src, "scripts"))
        self._write(self.src, "v1")
        with open(os.path.join(self.src, "scripts", "a.py"), "w") as f:
            f.write("v1")
        copy_skills.install_skill("data-noodler", self.src, self.skills)
        outside = tempfile.mkdtemp()
        with open(os.path.join(outside, "a.py"), "w") as f:
            f.write("precious")
        try:
            if kind == "folder":
                import shutil
                shutil.rmtree(os.path.join(self.dest, "scripts"))
                os.symlink(outside, os.path.join(self.dest, "scripts"))
            else:
                os.remove(os.path.join(self.dest, "scripts", "a.py"))
                os.symlink(os.path.join(outside, "a.py"),
                           os.path.join(self.dest, "scripts", "a.py"))
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"cannot create symlinks here ({exc})")
        with open(os.path.join(self.src, "scripts", "a.py"), "w") as f:
            f.write("v2-newer")
        return outside

    def _assert_blocked_and_outside_untouched(self, outside):
        for replace in (False, True):
            status, detail = copy_skills.install_skill(
                "data-noodler", self.src, self.skills, replace=replace)
            self.assertEqual(status, "blocked", detail)
            self.assertIn("link", detail)
        with open(os.path.join(outside, "a.py")) as f:
            self.assertEqual(f.read(), "precious")

    def test_a_linked_subfolder_inside_the_skill_is_never_written_through(self):
        self._assert_blocked_and_outside_untouched(self._link_inside("folder"))

    def test_a_linked_file_inside_the_skill_is_never_written_through(self):
        self._assert_blocked_and_outside_untouched(self._link_inside("file"))

class TestExitCodesNeverSayDoneWhenItIsNot(unittest.TestCase):
    """A skill that was not installed must not exit 0 ('done')."""

    def _run(self, skills, ga_home, dist=ROOT):
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, "installer", "copy_skills.py"),
             "--ga-home", ga_home, "--dist", dist, "--skills-dir", skills],
            capture_output=True, text=True)

    def test_a_file_in_the_way_is_a_failure(self):
        skills = tempfile.mkdtemp()
        open(os.path.join(skills, "data-noodler-setup"), "w").close()
        p = self._run(skills, tempfile.mkdtemp())
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("blocked", p.stdout)

    def test_a_missing_source_is_a_failure(self):
        # A package with no skills/ folder: the sources are absent (both
        # skills come from the package, and ga_home is never their source).
        p = self._run(tempfile.mkdtemp(), tempfile.mkdtemp(),
                      dist=tempfile.mkdtemp())
        self.assertEqual(p.returncode, 1, p.stdout)
        self.assertIn("missing-source", p.stdout)

    def test_an_identical_unmarked_folder_is_fine(self):
        skills = tempfile.mkdtemp()
        import shutil
        shutil.copytree(os.path.join(ROOT, "skills", "data-noodler-setup"),
                        os.path.join(skills, "data-noodler-setup"))
        status, _ = copy_skills.install_skill(
            "data-noodler-setup", os.path.join(ROOT, "skills", "data-noodler-setup"),
            skills)
        self.assertEqual(status, "not-ours-same")
        self.assertIn(status, copy_skills.DONE)


class TestTheShippedSkillsCarryNoMarker(unittest.TestCase):
    """The marker means "the installer put this folder here". A source folder
    that carried it would hand that claim to every copy made by hand, and a
    later install would refresh such a copy over the user's own edits."""

    def test_no_shipped_skill_folder_carries_the_marker(self):
        for path in SHIPPED_SKILLS:
            for name in (copy_skills.MARKER,) + copy_skills.LEGACY_MARKERS:
                self.assertFalse(os.path.lexists(os.path.join(path, name)),
                                 os.path.join(path, name))

    def test_a_hand_copy_of_a_shipped_skill_with_an_edit_is_left_alone(self):
        for src in SHIPPED_SKILLS:
            name = os.path.basename(src)
            skills = tempfile.mkdtemp()
            self.addCleanup(shutil.rmtree, skills, True)
            dest = os.path.join(skills, name)
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns(
                "__pycache__", "*.pyc"))
            with open(os.path.join(dest, "SKILL.md"), "a",
                      encoding="utf-8") as f:
                f.write("\nA line the user added.\n")
            status, _ = copy_skills.install_skill(name, src, skills)
            self.assertEqual(status, "not-ours-differs", name)
            self.assertIn(status, copy_skills.DECIDE)
            with open(os.path.join(dest, "SKILL.md"), encoding="utf-8") as f:
                self.assertIn("A line the user added.", f.read(), name)

    def test_an_installed_copy_is_still_refreshed(self):
        # The control for the test above: a folder the installer placed gets
        # the marker from the installer, so the same edit is refreshed away.
        src = SHIPPED_SKILLS[0]
        name = os.path.basename(src)
        skills = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, skills, True)
        status, _ = copy_skills.install_skill(name, src, skills)
        self.assertEqual(status, "installed")
        dest = os.path.join(skills, name)
        self.assertTrue(os.path.exists(os.path.join(dest, copy_skills.MARKER)))
        with open(os.path.join(dest, "SKILL.md"), "a", encoding="utf-8") as f:
            f.write("\nA line the user added.\n")
        status, _ = copy_skills.install_skill(name, src, skills)
        self.assertEqual(status, "refreshed")
        with open(os.path.join(dest, "SKILL.md"), encoding="utf-8") as f:
            self.assertNotIn("A line the user added.", f.read())

    def test_the_install_places_the_skill_inside_the_plugin(self):
        # The repo holds one copy, skills/data-noodler/. Codex needs it
        # inside the plugin, so the install puts it there. Nothing refreshes
        # that copy in place, so it needs no marker.
        import install
        mkt = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, mkt, True)
        install.place_plugin_skill(ROOT, mkt)
        placed = os.path.join(mkt, *install.SKILL_IN_PLUGIN)
        self.assertTrue(os.path.exists(os.path.join(placed, "SKILL.md")))
        self.assertFalse(os.path.exists(os.path.join(placed, copy_skills.MARKER)))

    def test_the_repo_has_no_second_copy_of_the_analytics_skill(self):
        self.assertFalse(os.path.exists(os.path.join(
            ROOT, "marketplace", "plugins", "data-noodler", "skills")))

if __name__ == "__main__":
    unittest.main()
