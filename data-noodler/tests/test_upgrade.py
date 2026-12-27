"""The one-visit upgrade: finish verified, or leave the machine as it was.

A fake home holds a previous install: config.json, an old venv, a previous
payload, and a Claude Code config. upgrade.py runs for real -- real
install.py, real verify.py handshakes against the servers -- with only the
network-bound commands (venv creation, pip installs) replaced: the "new venv"
is a thin wrapper around this test's own interpreter, which has the pinned
packages.
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "installer"))

import upgrade  # noqa: E402

try:
    import mcp.server.mcpserver  # noqa: F401
    import analytics_mcp  # noqa: F401
    RUNNABLE = True
except ImportError:
    RUNNABLE = False

POSIX = not sys.platform.startswith("win")


def setUpModule():
    # --plan also finds the ChatGPT Mac app's copy of Codex.
    # The machine running these tests may have that app, so its path is
    # pointed at nothing here; TestCodexRow covers it on purpose.
    patcher = mock.patch.object(upgrade.codex_cli, "CHATGPT_APP_CODEX",
                                os.path.join(tempfile.gettempdir(), "no-such-app", "codex"))
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


def _write_wrapper(path, body):
    with open(path, "w") as f:
        f.write("#!/bin/sh\n" + body + "\n")
    os.chmod(path, 0o755)


def _make_venv(venv_dir, marker):
    """A venv this test can run: python and analytics-mcp wrap sys.executable."""
    os.makedirs(os.path.join(venv_dir, "bin"))
    with open(os.path.join(venv_dir, "pyvenv.cfg"), "w") as f:
        f.write(f"home = {os.path.dirname(sys.executable)}\n")
    _write_wrapper(os.path.join(venv_dir, "bin", "python"),
                   f'exec "{sys.executable}" "$@"')
    _write_wrapper(os.path.join(venv_dir, "bin", "analytics-mcp"),
                   f'exec "{sys.executable}" -m analytics_mcp.server "$@"')
    with open(os.path.join(venv_dir, "MARKER"), "w") as f:
        f.write(marker)


@unittest.skipUnless(RUNNABLE and POSIX, "needs mcp 2.x, analytics_mcp, POSIX")
class TestUpgrade(unittest.TestCase):

    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.ga_home = os.path.join(self.home, ".config", "data-noodler")
        self.venv = os.path.join(self.ga_home, "venv")
        _make_venv(self.venv, "old")
        adc = os.path.join(self.home, ".config", "gcloud", "adc.json")
        os.makedirs(os.path.dirname(adc))
        with open(adc, "w") as f:
            f.write("{}")
        self.config = os.path.join(self.ga_home, "config.json")
        with open(self.config, "w") as f:
            json.dump({
                "oauth_client_file": os.path.join(self.home, "client.json"),
                "adc_file": adc,
                "venv_python": os.path.join(self.venv, "bin", "python"),
                "analytics_mcp_bin": os.path.join(self.venv, "bin",
                                                  "analytics-mcp"),
                "properties_csv": os.path.join(self.ga_home, "p.csv"),
                "sessions_root": os.path.join(self.home, "sessions"),
            }, f)
        os.makedirs(os.path.join(self.home, "sessions"))
        os.makedirs(os.path.join(self.home, ".claude"))
        self.claude_json = os.path.join(self.home, ".claude.json")
        with open(self.claude_json, "w") as f:
            json.dump({"mcpServers": {"someone-else": {"command": "x"}}}, f)
        os.chmod(self.claude_json, 0o600)
        self.env = dict(os.environ, HOME=self.home)
        self.env.pop("DATA_NOODLER_HOME", None)
        self.env.pop("DATA_NOODLER_CONFIG", None)
        self.log = []
        self.fail_on = None

    # The fake runner: real subprocesses, except venv creation and pip.
    def _run(self, cmd, env=None):
        joined = " ".join(cmd)
        if self.fail_on and self.fail_on in joined:
            return 1, f"simulated failure at {self.fail_on}"
        # Python is started with -I (isolated mode, so the folder it runs in is off the import path); the fake
        # reads what follows it.
        args = cmd[2:] if cmd[1:2] == ["-I"] else cmd[1:]
        if args[:2] == ["-m", "venv"]:
            _make_venv(args[2], "new")
            return 0, ""
        if args[:3] == ["-m", "pip", "install"]:
            return 0, ""
        p = subprocess.run(cmd, capture_output=True, text=True, env=self.env,
                           timeout=180)
        return p.returncode, p.stdout + p.stderr

    def _upgrade(self, configs=None, running=()):
        plan = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                 config_path=self.config,
                                 targets="claude_code")
        configs = [self.claude_json] if configs is None else configs
        with mock.patch.object(upgrade, "run", self._run):
            ok = upgrade.upgrade(plan, configs, log=self.log.append,
                                 running=list(running))
        return plan, ok

    def _marker(self, venv):
        with open(os.path.join(venv, "MARKER")) as f:
            return f.read()

    def test_a_good_upgrade_finishes_verified(self):
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertEqual(self._marker(self.venv), "new")
        with open(self.claude_json) as f:
            servers = json.load(f)["mcpServers"]
        self.assertIn("data-noodler", servers)
        self.assertIn("someone-else", servers, "an unrelated server was lost")
        self.assertTrue(os.path.isdir(os.path.join(self.ga_home, "server")))
        self.assertEqual(os.stat(self.claude_json).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(self.config).st_mode & 0o777, 0o600)

    def test_it_never_deletes_the_old_venv(self):
        # Removing anything that existed before the run is the user's call,
        # offered by the agent in Step 9 -- never the script's.
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertTrue(os.path.isdir(plan.old_venv))
        self.assertTrue(any(plan.old_venv in line for line in self.log))

    def test_it_leaves_the_claude_code_skills_alone(self):
        # Skills are the agent's step (copy_skills.py), which protects a
        # master copy; the script must not overwrite them.
        skills = os.path.join(self.home, ".claude", "skills")
        mine = os.path.join(skills, "data-noodler")
        os.makedirs(mine)
        with open(os.path.join(mine, "SKILL.md"), "w") as f:
            f.write("my unbuilt edits")
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        with open(os.path.join(mine, "SKILL.md")) as f:
            self.assertEqual(f.read(), "my unbuilt edits")

    def test_a_machine_with_no_claude_config_is_still_verified(self):
        # ChatGPT/Codex-only: nothing Claude to verify, but the shared
        # servers -- what Codex runs -- must still be proven.
        os.remove(self.claude_json)
        plan, ok = self._upgrade(configs=[])
        self.assertTrue(ok, "\n".join(self.log))
        self.assertTrue(any("as the apps start them" in line
                            for line in self.log))

    def test_a_running_app_stops_it_before_anything_changes(self):
        plan, ok = self._upgrade(running=["python .../data-noodler/server/x"])
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertFalse(os.path.exists(plan.old_venv))
        self.assertTrue(any("NOT READY" in line for line in self.log))

    def test_a_failed_shared_verify_restores_everything(self):
        self.fail_on = "entries.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertFalse(os.path.exists(plan.old_venv))

    def test_a_failed_package_install_puts_the_old_venv_back(self):
        self.fail_on = "google-auth-oauthlib"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertFalse(os.path.exists(plan.old_venv))
        self.assertFalse(os.path.exists(os.path.join(self.ga_home,
                                                     "server")))

    def test_a_failed_verify_restores_venv_and_previous_payload(self):
        # A previous payload, made by a real install, with a sentinel in it.
        p = subprocess.run([sys.executable,
                            os.path.join(ROOT, "installer", "install.py"),
                            "--repo-root", REPO, "--ga-home", self.ga_home,
                            "--payload-only"], env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        sentinel = os.path.join(self.ga_home, "server", "PREVIOUS")
        with open(sentinel, "w") as f:
            f.write("previous payload")
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(os.path.exists(sentinel), "previous payload not back")

    def test_a_venv_still_in_use_changes_nothing(self):
        def busy(src, dst):
            raise PermissionError("[WinError 32] in use")
        with mock.patch.object(upgrade.os, "rename", busy):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(any("quit" in line for line in self.log))
        self.assertFalse(any("Putting everything back" in line
                             for line in self.log))

    # -- every failure after the move must undo ---------------------------

    def _raise_on(self, needle, exc):
        real = self._run

        def run(cmd, env=None):
            if needle in " ".join(cmd):
                raise exc
            return real(cmd, env)
        return run

    def _upgrade_with(self, runner):
        plan = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                 config_path=self.config,
                                 targets="claude_code")
        with mock.patch.object(upgrade, "run", runner):
            ok = upgrade.upgrade(plan, [self.claude_json],
                                 log=self.log.append, running=[])
        return plan, ok

    def test_ctrl_c_during_the_install_puts_everything_back(self):
        plan, ok = self._upgrade_with(self._raise_on(
            "google-auth-oauthlib", KeyboardInterrupt()))
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertFalse(os.path.exists(plan.old_venv))
        self.assertTrue(any("INTERRUPTED" in line for line in self.log))

    def test_a_missing_interpreter_puts_everything_back(self):
        # run() raises FileNotFoundError, not UpgradeError.
        plan, ok = self._upgrade_with(self._raise_on(
            "sha256", FileNotFoundError(2, "x")))
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(any("FileNotFoundError" in line for line in self.log))

    def test_a_locked_file_does_not_break_the_rollback(self):
        # On Windows rmtree can silently leave a locked file behind; the
        # rename back used to crash inside the error handler.
        self.fail_on = "google-auth-oauthlib"
        with mock.patch.object(upgrade.shutil, "rmtree",
                               lambda *a, **k: None):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(any(".failed-" in line for line in self.log))
        self.assertFalse(any("MOST of it" in line for line in self.log))

    def test_the_claude_configs_are_put_back_too(self):
        with open(self.claude_json) as f:
            before = json.load(f)
        self.fail_on = "claude.json"  # fails at verify, after registration
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        # Same content; only our entries were touched, so formatting may
        # differ from the original bytes.
        with open(self.claude_json) as f:
            self.assertEqual(json.load(f), before)
        self.assertEqual(os.stat(self.claude_json).st_mode & 0o777, 0o600)

    def test_only_this_runs_payload_backup_is_restored(self):
        p = subprocess.run([sys.executable,
                            os.path.join(ROOT, "installer", "install.py"),
                            "--repo-root", REPO, "--ga-home", self.ga_home,
                            "--payload-only"], env=self.env,
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        ancient = os.path.join(self.ga_home, "companion.ga-old-20200101-000000")
        os.makedirs(ancient)
        open(os.path.join(ancient, "ANCIENT"), "w").close()
        open(os.path.join(self.ga_home, "server", "PREVIOUS"), "w").close()
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertTrue(os.path.exists(os.path.join(self.ga_home, "server",
                                                    "PREVIOUS")))
        self.assertTrue(os.path.exists(os.path.join(ancient, "ANCIENT")),
                        "an older backup was used or touched")

    def test_the_kept_venv_lives_under_ga_home_not_the_tool_manager(self):
        # A pipx-style venv outside ga_home.
        venvs = os.path.join(self.home, "pipx", "venvs")
        os.makedirs(venvs)
        shutil.move(self.venv, os.path.join(venvs, "analytics-mcp"))
        self.venv = os.path.join(venvs, "analytics-mcp")
        with open(self.config) as f:
            cfg = json.load(f)
        cfg["venv_python"] = os.path.join(self.venv, "bin", "python")
        cfg["analytics_mcp_bin"] = os.path.join(self.venv, "bin",
                                                "analytics-mcp")
        with open(self.config, "w") as f:
            json.dump(cfg, f)
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertEqual(os.path.dirname(plan.old_venv), self.ga_home)
        self.assertEqual(os.listdir(venvs), ["analytics-mcp"])

    # -- the undo keeps what others wrote, and survives signals ------------

    def test_only_our_entries_are_put_back_not_the_whole_file(self):
        # Something (a Claude Code window left open) writes to the config
        # during the run; the undo must not throw that away.
        real = self._run

        def run(cmd, env=None):
            if "verify.py" in " ".join(cmd) and "claude.json" in " ".join(cmd):
                with open(self.claude_json) as f:
                    data = json.load(f)
                data["projects"] = {"/x": {"saved": "by the app"}}
                with open(self.claude_json, "w") as f:
                    json.dump(data, f)
                return 1, "simulated verify failure"
            return real(cmd, env)
        plan, ok = self._upgrade_with(run)
        self.assertFalse(ok)
        with open(self.claude_json) as f:
            data = json.load(f)
        self.assertEqual(data["projects"], {"/x": {"saved": "by the app"}})
        self.assertNotIn("data-noodler", data["mcpServers"])
        self.assertIn("someone-else", data["mcpServers"])

    def test_the_undo_never_loosens_a_config_back_to_0644(self):
        os.chmod(self.claude_json, 0o644)
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(os.stat(self.claude_json).st_mode & 0o777, 0o600)

    def test_sigterm_is_undone_like_ctrl_c(self):
        plan, ok = self._upgrade_with(self._raise_on(
            "google-auth-oauthlib", upgrade.UpgradeTerminated(15)))
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(any("INTERRUPTED" in line for line in self.log))

    def test_the_undo_ignores_a_second_ctrl_c(self):
        seen = []
        real_signal = upgrade.signal.signal

        def record(sig, handler):
            seen.append((sig, handler))
            return real_signal(sig, handler)
        self.fail_on = "google-auth-oauthlib"
        with mock.patch.object(upgrade.signal, "signal", record):
            self._upgrade()
        self.assertIn((upgrade.signal.SIGINT, upgrade.signal.SIG_IGN), seen)

    def test_payload_folders_the_run_created_are_removed(self):
        self.fail_on = "claude.json"   # after install.py made the payload
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        for name in upgrade.PAYLOAD:
            self.assertFalse(os.path.exists(os.path.join(self.ga_home, name)),
                             name)

    def test_a_config_the_run_created_is_removed(self):
        os.remove(self.claude_json)
        self.fail_on = "entries.json"   # shared verify, after registration
        plan = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                 config_path=self.config,
                                 targets="claude_code")
        with mock.patch.object(upgrade, "run", self._run):
            ok = upgrade.upgrade(plan, [], log=self.log.append, running=[],
                                 candidate_configs=[self.claude_json])
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(self.claude_json))

    def test_a_killed_run_is_finished_by_recover(self):
        # Simulate dying before the in-process undo could run.
        self.fail_on = "google-auth-oauthlib"
        with mock.patch.object(upgrade, "restore",
                               lambda state, log: ([], [])), \
                mock.patch.object(upgrade, "_report_restore",
                                  lambda *a: None):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "new")  # left broken
        # A new upgrade refuses until it is recovered.
        plan2, ok2 = self._upgrade()
        self.assertFalse(ok2)
        self.assertTrue(any("--recover" in line for line in self.log))
        self.assertTrue(upgrade.recover(self.ga_home, log=self.log.append,
                                        running=[]))
        self.assertEqual(self._marker(self.venv), "old")
        self.assertIsNone(upgrade.load_state(self.ga_home))

    def test_recover_after_a_killed_run_and_a_later_install_puts_back_the_original_payload(self):
        # Killed after install.py replaced the payload, then someone runs
        # install.py again before --recover. That second run keeps what it
        # replaced (the killed upgrade's copy) as a newer .ga-old-<stamp>
        # beside the upgrade's own one. --recover used to restore the newest
        # backup made since the upgrade began -- the killed run's files --
        # where the original is the OLDEST of them.
        # A previous install, with one file in each folder marked so the
        # copy from before the upgrade can be told from the upgrade's own.
        first = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                  config_path=self.config, targets="claude_code")
        with mock.patch.object(upgrade, "run", self._run):
            upgrade.install_and_register(first, self.log.append)
        marked = {}
        for name in upgrade.PAYLOAD:
            folder = os.path.join(self.ga_home, name)
            rel = sorted(os.path.relpath(os.path.join(d, f), folder)
                         for d, _, fs in os.walk(folder) for f in fs)[0]
            with open(os.path.join(folder, rel), "ab") as f:
                f.write(b"\n")
            with open(os.path.join(folder, rel), "rb") as f:
                marked[name] = (rel, f.read())
        self.fail_on = "claude.json"   # after install.py made the payload
        with mock.patch.object(upgrade, "restore",
                               lambda state, log: ([], [])), \
                mock.patch.object(upgrade, "_report_restore",
                                  lambda *a: None):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.fail_on = None
        time.sleep(1.1)                # install.py stamps its backups to the second
        with mock.patch.object(upgrade, "run", self._run):
            upgrade.install_and_register(plan, self.log.append)
        backups = sorted(glob.glob(os.path.join(self.ga_home, "server.ga-old-*")))
        self.assertEqual(len(backups), 2, backups)   # the case this row is about
        self.assertTrue(upgrade.recover(self.ga_home, log=self.log.append,
                                        running=[]))
        for name, (rel, text) in marked.items():
            with self.subTest(name=name):
                with open(os.path.join(self.ga_home, name, rel), "rb") as f:
                    self.assertEqual(f.read(), text,
                                     f"{name} was restored from the wrong backup")

    # -- the install record stays true -------------------------------------

    def _record_path(self):
        return os.path.join(self.ga_home, "install-record.json")

    def _previous_record(self):
        text = '{"version": "0.0.1", "source": "/old", "commit": null, "recorded_at": "then"}\n'
        with open(self._record_path(), "w") as f:
            f.write(text)
        return text

    def test_a_good_upgrade_records_this_package(self):
        self._previous_record()
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        with open(self._record_path()) as f:
            rec = json.load(f)
        self.assertEqual(rec["version"], upgrade._plugin_version(plan.dist))
        self.assertEqual(os.path.normpath(rec["source"]), os.path.normpath(REPO))

    def test_a_failed_upgrade_puts_the_previous_record_back(self):
        before = self._previous_record()
        self.fail_on = "claude.json"           # after install.py has run
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        with open(self._record_path()) as f:
            self.assertEqual(f.read(), before)

    def test_a_failed_upgrade_with_no_record_before_leaves_none(self):
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(self._record_path()))

    def test_recover_puts_the_previous_record_back(self):
        before = self._previous_record()
        self.fail_on = "claude.json"
        with mock.patch.object(upgrade, "restore",
                               lambda state, log: ([], [])), \
                mock.patch.object(upgrade, "_report_restore",
                                  lambda *a: None):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        with open(self._record_path()) as f:
            self.assertNotEqual(f.read(), before, "the run never wrote a record")
        self.assertTrue(upgrade.recover(self.ga_home, log=self.log.append,
                                        running=[]))
        with open(self._record_path()) as f:
            self.assertEqual(f.read(), before)

    def test_a_record_that_cannot_be_put_back_is_a_warning_not_a_problem(self):
        # A JSON file is no reason to keep the undo open: the record is
        # removed so the plugin's version speaks, and the restore is complete.
        self._previous_record()
        self.fail_on = "claude.json"
        real = upgrade.safe_write.write_atomically

        def refuse_record(path, *a, **kw):
            if path.endswith("install-record.json"):
                raise OSError("simulated: cannot write the record")
            return real(path, *a, **kw)
        with mock.patch.object(upgrade.safe_write, "write_atomically", refuse_record):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(self._record_path()), "a wrong record was left")
        self.assertIsNone(upgrade.load_state(self.ga_home), "the undo was kept open over the record")
        self.assertEqual(self._marker(self.venv), "old")
        self.assertTrue(any("could not be put back" in line for line in self.log), "\n".join(self.log))

    def test_a_normal_upgrade_says_nothing_about_the_record(self):
        # The warning must not print on every run.
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertFalse([l for l in self.log if "install record" in l], "\n".join(self.log))
        with open(self._record_path()) as f:
            self.assertEqual(json.load(f)["version"], upgrade._plugin_version(plan.dist))

    def test_a_record_this_run_never_touched_is_left_alone(self):
        # Failed before install.py ran: the record is what it was, so the
        # undo has nothing to write, and nothing to remove if a write fails.
        before = self._previous_record()
        self.fail_on = "google-auth-oauthlib"
        real = upgrade.safe_write.write_atomically

        def refuse_record(path, *a, **kw):
            if path.endswith("install-record.json"):
                raise OSError("simulated: cannot write the record")
            return real(path, *a, **kw)
        with mock.patch.object(upgrade.safe_write, "write_atomically", refuse_record):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        with open(self._record_path()) as f:
            self.assertEqual(f.read(), before)

    def test_an_unreadable_record_is_removed_by_the_undo(self):
        # The one thing the undo deletes that existed before the run: install.py
        # has overwritten it, and the old bytes could not be kept, so removing
        # it lets the plugin's version speak rather than a wrong one.
        with open(self._record_path(), "wb") as f:
            f.write(b"\xff\xfe not text")
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(self._record_path()))

    def test_a_record_that_cannot_be_written_never_fails_the_upgrade(self):
        os.makedirs(self._record_path())       # a folder where the file goes
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertEqual(self._marker(self.venv), "new")
        self.assertTrue(any("could not be written" in line for line in self.log),
                        "\n".join(self.log))

    def test_a_good_upgrade_records_what_remains(self):
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        with open(self._record_path()) as f:
            remaining = json.load(f)["remaining"]
        self.assertRegex(remaining["as_of"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        joined = "\n".join(remaining["items"])
        self.assertIn(plan.old_venv, joined)
        self.assertIn("Step 10", joined)
        self.assertIn("copy_skills.py", joined, "targets were claude_code")

    def test_a_list_that_cannot_be_built_never_spoils_a_finished_upgrade(self):
        # The list is built after the undo is gone.
        with mock.patch.object(upgrade, "remaining_after_upgrade",
                               side_effect=RuntimeError("simulated")):
            plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertTrue(any("Upgrade complete" in l for l in self.log))
        self.assertTrue(any("simulated" in l and "Warning" in l for l in self.log), "\n".join(self.log))

    def test_the_closing_message_tells_the_next_agent_where_the_package_is(self):
        # The reopened session has the old skill until copy_skills.py runs,
        # and the user pastes this output into it.
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        tail = "\n".join(self.log[[i for i, l in enumerate(self.log) if "Upgrade complete" in l][0]:])
        self.assertIn(f"the package is at {plan.repo_root}", tail)
        self.assertIn(os.path.join(plan.repo_root, "data-noodler", "skills",
                                   "data-noodler-setup", "SKILL.md"), tail)
        self.assertIn("install_record.remaining", tail)

    def test_the_closing_message_counts_the_earlier_copies_kept(self):
        # The copies pile up because removing them is an offer that is easy
        # to put off; the count and size make the offer concrete.
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        tail = "\n".join(self.log[[i for i, l in enumerate(self.log)
                                   if "Upgrade complete" in l][0]:])
        n = len(upgrade.old_copies(plan.ga_home, plan.venv_dir))
        self.assertGreaterEqual(n, 1)
        self.assertIn(f"{n} earlier cop", tail)
        self.assertIn(plan.ga_home, tail)

    def test_copies_that_cannot_be_counted_never_spoil_a_finished_upgrade(self):
        with mock.patch.object(upgrade, "old_copies",
                               side_effect=OSError("simulated")):
            plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertTrue(any("Upgrade complete" in l for l in self.log))

    def test_a_failed_upgrade_records_nothing_remaining(self):
        before = self._previous_record()
        self.fail_on = "claude.json"
        plan, ok = self._upgrade()
        self.assertFalse(ok)
        with open(self._record_path()) as f:
            self.assertEqual(f.read(), before)

    def test_a_clean_run_leaves_no_state_file(self):
        plan, ok = self._upgrade()
        self.assertTrue(ok, "\n".join(self.log))
        self.assertIsNone(upgrade.load_state(self.ga_home))

    # -- the undo under a dying terminal, a moved venv, and --recover ------

    def _pipx_style_venv(self):
        venvs = os.path.join(self.home, "pipx", "venvs")
        os.makedirs(venvs)
        shutil.move(self.venv, os.path.join(venvs, "analytics-mcp"))
        self.venv = os.path.join(venvs, "analytics-mcp")
        with open(self.config) as f:
            cfg = json.load(f)
        cfg["venv_python"] = os.path.join(self.venv, "bin", "python")
        with open(self.config, "w") as f:
            json.dump(cfg, f)

    def test_a_cross_device_fallback_is_found_by_the_undo(self):
        self._pipx_style_venv()
        real_rename = os.rename

        def rename(src, dst):
            if dst.startswith(self.ga_home + os.sep) and ".old-" in dst:
                raise OSError(upgrade.errno.EXDEV, "cross-device")
            return real_rename(src, dst)
        self.fail_on = "google-auth-oauthlib"   # fails inside the rebuild
        with mock.patch.object(upgrade.os, "rename", rename):
            plan, ok = self._upgrade()
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        self.assertFalse(any("MOST of it" in line for line in self.log))

    def test_a_dead_terminal_does_not_stop_the_undo(self):
        # SIGHUP: every write to the closed terminal raises.
        def dead(message):
            raise OSError(5, "Input/output error")
        plan = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                 config_path=self.config,
                                 targets="claude_code")
        self.fail_on = "claude.json"   # after registration
        with mock.patch.object(upgrade, "run", self._run):
            ok = upgrade.upgrade(plan, [self.claude_json], log=dead,
                                 running=[])
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")
        with open(self.claude_json) as f:
            self.assertNotIn("data-noodler", json.load(f)["mcpServers"])
        self.assertIsNone(upgrade.load_state(self.ga_home))

    def test_a_second_ctrl_c_while_reporting_does_not_stop_the_undo(self):
        def log(message):
            if "INTERRUPTED" in message:
                raise KeyboardInterrupt
            self.log.append(message)
        plan = upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                                 config_path=self.config,
                                 targets="claude_code")
        with mock.patch.object(upgrade, "run", self._raise_on(
                "google-auth-oauthlib", KeyboardInterrupt())):
            ok = upgrade.upgrade(plan, [self.claude_json], log=log,
                                 running=[])
        self.assertFalse(ok)
        self.assertEqual(self._marker(self.venv), "old")

    def test_recover_refuses_while_servers_run(self):
        upgrade.save_state(upgrade.new_state(
            upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                              config_path=self.config), []))
        ok = upgrade.recover(self.ga_home, log=self.log.append,
                             running=["python /x/data-noodler/server/y"])
        self.assertFalse(ok)
        self.assertIsNotNone(upgrade.load_state(self.ga_home))

    def _record(self, pid):
        state = upgrade.new_state(
            upgrade.make_plan(repo_root=REPO, ga_home=self.ga_home,
                              config_path=self.config), [])
        state["pid"] = pid
        upgrade.save_state(state)

    def test_recover_refuses_while_the_upgrade_itself_is_alive(self):
        self._record(4312)
        ok = upgrade.recover(self.ga_home, log=self.log.append, running=[],
                             run_query=lambda pid: "python3 upgrade.py")
        self.assertFalse(ok)
        self.assertTrue(any("still running" in line for line in self.log))

    def test_a_reused_pid_does_not_block_recover(self):
        # After a reboot the recorded pid belongs to something unrelated.
        self._record(4312)
        ok = upgrade.recover(self.ga_home, log=self.log.append, running=[],
                             run_query=lambda pid: "/usr/libexec/something")
        self.assertTrue(ok, "\n".join(self.log))
        self.assertIsNone(upgrade.load_state(self.ga_home))

    def test_forget_drops_only_the_record(self):
        self._record(4312)
        before = sorted(os.listdir(self.ga_home))
        self.assertTrue(upgrade.forget(self.ga_home, log=self.log.append))
        self.assertIsNone(upgrade.load_state(self.ga_home))
        after = sorted(os.listdir(self.ga_home))
        self.assertEqual(set(before) - set(after), {upgrade.STATE_FILE})

    def test_an_unreadable_config_is_retryable_not_a_false_restore(self):
        real = self._run

        def run(cmd, env=None):
            if "verify.py" in " ".join(cmd) and "claude.json" in " ".join(cmd):
                with open(self.claude_json, "w") as f:
                    f.write("{half-writ")   # a transient bad read
                return 1, "simulated"
            return real(cmd, env)
        plan, ok = self._upgrade_with(run)
        self.assertFalse(ok)
        self.assertTrue(any("MOST of it" in line for line in self.log))
        self.assertIsNotNone(upgrade.load_state(self.ga_home),
                             "the record must stay for --recover")

    def test_an_unfixable_config_is_a_warning_not_a_stuck_record(self):
        real = self._run

        def run(cmd, env=None):
            if "verify.py" in " ".join(cmd) and "claude.json" in " ".join(cmd):
                with open(self.claude_json, "w") as f:
                    f.write("[1, 2, 3]")   # no longer a JSON object
                return 1, "simulated"
            return real(cmd, env)
        plan, ok = self._upgrade_with(run)
        self.assertFalse(ok)
        self.assertTrue(any("not a JSON object" in line for line in self.log))
        self.assertIsNone(upgrade.load_state(self.ga_home),
                          "the record would block every later upgrade")

    def test_install_staging_and_a_new_empty_sessions_folder_are_removed(self):
        shutil.rmtree(os.path.join(self.home, "sessions"))
        real = self._run

        def run(cmd, env=None):
            if "verify.py" in " ".join(cmd) and "claude.json" in " ".join(cmd):
                os.makedirs(os.path.join(self.ga_home, "bin.ga-new"))
                return 1, "simulated"
            return real(cmd, env)
        plan, ok = self._upgrade_with(run)
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(os.path.join(self.ga_home,
                                                     "bin.ga-new")))
        self.assertFalse(os.path.exists(os.path.join(self.home, "sessions")))

    def test_the_recover_hint_carries_a_custom_ga_home(self):
        self.assertIn("--home", upgrade._recover_command("/opt/ga"))
        self.assertNotIn("--ga-home", upgrade._recover_command(
            os.path.expanduser("~/.config/data-noodler")))


class TestPlan(unittest.TestCase):

    def test_the_base_python_comes_from_pyvenv_cfg(self):
        venv = tempfile.mkdtemp()
        home = tempfile.mkdtemp()
        open(os.path.join(home, "python.exe"), "w").close()
        with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
            f.write(f"home = {home}\nversion = 3.12.10\n")
        self.assertEqual(upgrade.base_python_for(venv, platform="win32"),
                         os.path.join(home, "python.exe"))

    def test_a_homebrew_base_is_found_by_its_versioned_name(self):
        # Homebrew's bin has python3.14 and no python3.
        venv = tempfile.mkdtemp()
        home = tempfile.mkdtemp()
        open(os.path.join(home, "python3.14"), "w").close()
        with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
            f.write(f"home = {home}\nversion_info = 3.14.9\n")
        self.assertEqual(upgrade.base_python_for(venv, platform="darwin"),
                         os.path.join(home, "python3.14"))

    def test_something_that_is_not_a_venv_is_refused(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "bin"))
        py = os.path.join(d, "bin", "python")
        open(py, "w").close()
        cfg = os.path.join(d, "config.json")
        with open(cfg, "w") as f:
            json.dump({"venv_python": py}, f)
        with self.assertRaises(upgrade.UpgradeError) as ctx:
            upgrade.make_plan(repo_root=REPO, ga_home=d, config_path=cfg)
        self.assertIn("pyvenv.cfg", str(ctx.exception))

    def test_pip_is_installed_by_hash_before_anything_else(self):
        calls = []
        plan = mock.Mock(venv_dir="/v", old_venv="/v.old", venv_python="/v/py",
                         base_python="/base", constraints="/c.txt")
        with mock.patch.object(upgrade.os, "rename"), \
                mock.patch.object(upgrade.os.path, "exists",
                                  lambda p: p == "/v/py"), \
                mock.patch.object(upgrade, "run",
                                  lambda cmd, env=None: calls.append(cmd) or (0, "")):
            upgrade.rebuild_venv(plan, lambda _: None)
        pip_calls = [c for c in calls if c[1:5] == ["-I", "-m", "pip", "install"]]
        self.assertIn("#sha256=", pip_calls[0][-1])
        self.assertIn("-c", pip_calls[1])



class TestRunningServers(unittest.TestCase):
    """Matching on exact venv paths, and a process list that cannot be read."""

    def _hits(self, text, venv="/h/pipx/venvs/analytics-mcp",
              ga_home="/h/.config/data-noodler", platform="darwin"):
        return upgrade.running_servers(venv, ga_home, platform,
                                       run_ps=lambda: text)

    def test_a_server_from_the_venv_is_found(self):
        hits = self._hits(
            "/h/pipx/venvs/analytics-mcp/bin/python -m analytics_mcp.server")
        self.assertEqual(len(hits), 1)

    def test_venv_creation_naming_the_bare_path_is_found(self):
        # `python -m venv <venv_dir>` has no separator after the path.
        self.assertEqual(len(self._hits(
            "/usr/bin/python3 -m venv /h/pipx/venvs/analytics-mcp")), 1)

    def test_a_similarly_named_venv_is_not(self):
        hits = self._hits(
            "/h/pipx/venvs/analytics-mcp-dev/bin/python x\n"
            "/h/.config/data-noodler/analytics-mcp.old-20261025-1/bin/python y")
        self.assertEqual(hits, [])

    def test_windows_paths_match_either_separator_and_case(self):
        hits = self._hits(
            r'"c:\users\a\.config\data-noodler\VENV\Scripts\python.exe" -m x',
            venv=r"C:\Users\a\.config\data-noodler\venv",
            ga_home=r"C:\Users\a\.config\data-noodler", platform="win32")
        self.assertEqual(len(hits), 1)

    def test_a_failed_process_listing_is_unknown_not_empty(self):
        failed = mock.Mock(returncode=1, stdout="")
        with mock.patch.object(upgrade.subprocess, "run",
                               return_value=failed):
            self.assertIsNone(upgrade.running_servers(
                "/h/pipx/venvs/analytics-mcp", "/h/.config/data-noodler", "darwin"))


class TestAnalyticsMcpLauncher(unittest.TestCase):
    """analytics-mcp is started through a launcher outside the venv
    (a symlink in ~/.local/bin), and the interpreter shows as the base
    Python, so its command line names neither the venv nor the payload.
    The shape below is the one `ps -axww -o command=` printed on a Mac
    (paths shortened to placeholders)."""

    BASE = ("/opt/homebrew/Cellar/python@3.12/3.12.7/Frameworks/"
            "Python.framework/Versions/3.12/Resources/Python.app/Contents/"
            "MacOS/Python")
    LAUNCHER = "/h/.local/bin/analytics-mcp"

    def _hits(self, text, launchers=()):
        return upgrade.running_servers(
            "/h/.local/share/uv/tools/analytics-mcp", "/h/.config/data-noodler",
            "darwin", run_ps=lambda: text, launchers=launchers)

    def test_a_server_started_through_the_launcher_is_found(self):
        hits = self._hits(f"{self.BASE} {self.LAUNCHER}",
                          launchers=[self.LAUNCHER])
        self.assertEqual(len(hits), 1)

    def test_with_arguments_after_the_launcher_it_is_found(self):
        self.assertEqual(len(self._hits(f"{self.BASE} {self.LAUNCHER} --stdio",
                                        launchers=[self.LAUNCHER])), 1)

    def test_a_similarly_named_launcher_is_not(self):
        text = (f"{self.BASE} /h/.local/bin/analytics-mcp-dev\n"
                f"{self.BASE} /h/.local/bin/analytics-mcp.old")
        self.assertEqual(self._hits(text, launchers=[self.LAUNCHER]), [])

    def test_the_launcher_is_matched_by_case_on_windows(self):
        hits = upgrade.running_servers(
            r"C:\Users\a\venv", r"C:\Users\a\.config\data-noodler", "win32",
            run_ps=lambda: r'"C:\Python312\python.exe" c:\users\a\BIN\analytics-mcp.exe',
            launchers=[r"C:\Users\a\bin\analytics-mcp.exe"])
        self.assertEqual(len(hits), 1)

    def _install(self, link=True):
        """A config whose analytics_mcp_bin is a link into the venv."""
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        venv = os.path.join(d, "venv")
        os.makedirs(os.path.join(venv, "bin"))
        with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
            f.write("home = /usr/bin\nversion = 3.12.7\n")
        py = os.path.join(venv, "bin", "python")
        target = os.path.join(venv, "bin", "analytics-mcp")
        for p in (py, target):
            open(p, "w").close()
        launcher = target
        if link:
            os.makedirs(os.path.join(d, "localbin"))
            launcher = os.path.join(d, "localbin", "analytics-mcp")
            try:
                os.symlink(target, launcher)
            except (OSError, NotImplementedError) as exc:
                self.skipTest(f"cannot make a symlink here ({exc})")
        cfg = os.path.join(d, "config.json")
        with open(cfg, "w") as f:
            json.dump({"venv_python": py, "analytics_mcp_bin": launcher}, f)
        plan = upgrade.make_plan(repo_root=REPO, ga_home=d, config_path=cfg,
                                 base_python=sys.executable)
        return plan, launcher, target

    def test_the_plan_carries_the_launcher_as_written_and_resolved(self):
        plan, launcher, target = self._install()
        self.assertIn(launcher, plan.launchers)
        self.assertIn(os.path.realpath(target), plan.launchers)

    def test_a_config_without_a_launcher_gives_none(self):
        plan, _, _ = self._install(link=False)
        with open(plan.config_path, encoding="utf-8") as f:
            cfg = json.load(f)
        del cfg["analytics_mcp_bin"]
        with open(plan.config_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        again = upgrade.make_plan(repo_root=REPO, ga_home=plan.ga_home,
                                  config_path=plan.config_path,
                                  base_python=sys.executable)
        self.assertEqual(again.launchers, [])

    def test_a_blank_launcher_in_the_config_gives_none(self):
        # A blank analytics_mcp_bin must not become
        # a launcher of "", whose needles (a space, a quote) match nearly
        # every process.
        for raw in ("", "   ", None, 7):
            with self.subTest(raw=raw):
                self.assertEqual(upgrade.launchers_from({"analytics_mcp_bin": raw}), [])

    def test_a_blank_launcher_never_matches_an_unrelated_process(self):
        # The same guard where the match is made, for a record or a caller
        # that hands one in.
        text = "/usr/bin/some tool --flag\n/Applications/Other.app/x 'quoted'"
        for blank in ("", "  "):
            with self.subTest(blank=blank):
                self.assertEqual(self._hits(text, launchers=[blank]), [])

    def test_the_preflight_looks_for_the_launcher(self):
        plan, launcher, _ = self._install()
        seen = {}

        def fake(venv_dir, ga_home, platform, run_ps=None, launchers=()):
            seen["launchers"] = list(launchers)
            return [f"{self.BASE} {launcher}"]
        with mock.patch.object(upgrade, "running_servers", fake), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, ready = upgrade.preflight(plan, [])
        self.assertIn(launcher, seen["launchers"])
        quit_row = [c for c in checks if c[1] == "apps quit"][0]
        self.assertIs(quit_row[0], False)
        self.assertFalse(ready)

    def test_recover_looks_for_the_launcher_the_upgrade_recorded(self):
        # --recover puts the old venv back, which is the same swap under a
        # running server, so it must look for the same processes.
        plan, launcher, _ = self._install()
        with mock.patch("install.resolve_sessions_root",
                        return_value=os.path.join(plan.ga_home, "s")):
            state = upgrade.new_state(plan, [])
        self.assertIn(launcher, state["launchers"])
        state["pid"] = os.getpid()
        seen = {}

        def fake(venv_dir, ga_home, platform, run_ps=None, launchers=()):
            seen["launchers"] = list(launchers)
            return [f"{self.BASE} {launcher}"]
        with mock.patch.object(upgrade, "load_state", return_value=state), \
                mock.patch.object(upgrade, "running_servers", fake):
            self.assertFalse(upgrade.recover(plan.ga_home, log=lambda _: None))
        self.assertIn(launcher, seen["launchers"])


class TestVersionLine(unittest.TestCase):
    """--plan says which version is installed and which this package
    is, so an agent holding an old package can see it. It never guesses."""

    def _plugin(self, root, version=None, raw=None):
        p = os.path.join(root, "marketplace", "plugins", "data-noodler",
                         ".codex-plugin")
        os.makedirs(p)
        with open(os.path.join(p, "plugin.json"), "w", encoding="utf-8") as f:
            f.write(raw if raw is not None else json.dumps({"name": "data-noodler", "version": version}))

    def _plan(self, installed=None, package=None, installed_raw=None):
        ga_home, dist = tempfile.mkdtemp(), tempfile.mkdtemp()
        for d in (ga_home, dist):
            self.addCleanup(shutil.rmtree, d, True)
        if installed is not None or installed_raw is not None:
            self._plugin(ga_home, installed, installed_raw)
        if package is not None:
            self._plugin(dist, package)
        return mock.Mock(ga_home=ga_home, dist=dist)

    def _record(self, plan, version):
        with open(os.path.join(plan.ga_home, "install-record.json"), "w") as f:
            json.dump({"version": version, "source": "/s", "commit": None,
                       "recorded_at": "t"}, f)

    def test_the_record_wins_over_the_plugin(self):
        # One number for the package, recorded at install.
        plan = self._plan("0.9.13", "0.9.15")
        self._record(plan, "0.9.14")
        line = upgrade.version_line(plan)
        self.assertIn("installed 0.9.14", line)
        self.assertNotIn("from its plugin", line)

    def test_with_no_record_the_plugin_is_used_and_says_so(self):
        line = upgrade.version_line(self._plan("0.9.1", "0.9.12"))
        self.assertIn("installed 0.9.1 (from its plugin; this install has no record)", line)

    def test_an_unreadable_record_falls_back_to_the_plugin(self):
        plan = self._plan("0.9.1", "0.9.12")
        with open(os.path.join(plan.ga_home, "install-record.json"), "w") as f:
            f.write("{not json")
        self.assertIn("installed 0.9.1 (from its plugin", upgrade.version_line(plan))

    def test_a_record_with_no_version_falls_back_to_the_plugin(self):
        plan = self._plan("0.9.1", "0.9.12")
        self._record(plan, None)
        self.assertIn("installed 0.9.1 (from its plugin", upgrade.version_line(plan))

    def test_the_same_version_from_the_record(self):
        plan = self._plan("0.9.1", "0.9.14")
        self._record(plan, "0.9.14")
        self.assertIn("(the same version)", upgrade.version_line(plan))

    def test_both_versions_are_named(self):
        line = upgrade.version_line(self._plan("0.9.1", "0.9.12"))
        self.assertIn("installed 0.9.1", line)
        self.assertIn("this package 0.9.12", line)
        self.assertNotIn("same", line)

    def test_equal_versions_are_said_to_be_the_same(self):
        line = upgrade.version_line(self._plan("0.9.12", "0.9.12"))
        self.assertIn("the same version", line)

    def test_an_unreadable_installed_version_is_unknown(self):
        for plan in (self._plan(None, "0.9.12"),
                     self._plan(installed_raw="{not json", package="0.9.12"),
                     self._plan(installed_raw='{"version": 9}', package="0.9.12")):
            with self.subTest():
                line = upgrade.version_line(plan)
                self.assertIn("installed unknown", line)
                self.assertIn("this package 0.9.12", line)

    def test_an_install_from_before_the_rename_is_read_from_its_old_plugin(self):
        # Before the rename the plugin folder was plugins/ga-analytics/.
        ga_home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ga_home, True)
        p = os.path.join(ga_home, "marketplace", "plugins", "ga-analytics",
                         ".codex-plugin")
        os.makedirs(p)
        with open(os.path.join(p, "plugin.json"), "w", encoding="utf-8") as f:
            json.dump({"name": "ga-analytics", "version": "0.7.3"}, f)
        plan = self._plan(package="0.9.12")
        plan.ga_home = ga_home
        self.assertIn("installed 0.7.3", upgrade.version_line(plan))

    def test_two_unknowns_are_never_the_same_version(self):
        # `installed == package` alone would call
        # two unreadable versions "the same".
        line = upgrade.version_line(self._plan(None, None))
        self.assertIn("installed unknown, this package unknown", line)
        self.assertNotIn("same", line)

    def test_the_new_plugin_folder_wins_when_both_exist(self):
        # An install that has both folders (a
        # left-over old one) reports the version it runs, the new one's.
        plan = self._plan("0.9.1", "0.9.12")
        p = os.path.join(plan.ga_home, "marketplace", "plugins", "ga-analytics",
                         ".codex-plugin")
        os.makedirs(p)
        with open(os.path.join(p, "plugin.json"), "w", encoding="utf-8") as f:
            json.dump({"version": "0.7.3"}, f)
        line = upgrade.version_line(plan)
        self.assertIn("installed 0.9.1", line)
        self.assertNotIn("0.7.3", line)

    def test_the_old_plugin_never_stands_in_for_the_package(self):
        dist = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, dist, True)
        p = os.path.join(dist, "marketplace", "plugins", "ga-analytics",
                         ".codex-plugin")
        os.makedirs(p)
        with open(os.path.join(p, "plugin.json"), "w", encoding="utf-8") as f:
            json.dump({"version": "0.7.3"}, f)
        plan = self._plan(installed="0.9.1")
        plan.dist = dist
        self.assertIn("this package unknown", upgrade.version_line(plan))

    def test_an_unreadable_package_version_is_unknown(self):
        line = upgrade.version_line(self._plan("0.9.1", None))
        self.assertIn("this package unknown", line)
        self.assertNotIn("same", line)

    def test_the_preflight_reports_it_as_information(self):
        plan = self._plan("0.9.1", "0.9.12")
        plan.configure_mock(venv_dir="/v", venv_python="/v/bin/python",
                            base_python="/b/py", constraints=__file__,
                            platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, _ = upgrade.preflight(plan, [], running=[])
        rows = [c for c in checks if c[1] == "version"]
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0][0], "the version row is information, never a FIX")
        self.assertIn("0.9.1", rows[0][2])

    def test_this_repository_has_a_package_version(self):
        plan = mock.Mock(ga_home=tempfile.gettempdir(), dist=ROOT)
        self.assertRegex(upgrade.version_line(plan), r"this package \d+\.\d+")


LISTING_NEW_ONLY = (
    "MARKETPLACE             ROOT\n"
    "openai-bundled          /h/.codex/.tmp/bundled-marketplaces/openai-bundled\n"
    "data-noodler            /h/.config/data-noodler/marketplace\n")
LISTING_WITH_OLD = LISTING_NEW_ONLY + "ga-tools                /h/.config/ga-mcp/marketplace\n"


class TestCodexRow(unittest.TestCase):
    """--plan says "retire the old-named one" only when Codex
    still lists the old ga-tools marketplace, which is what the setup skill's
    Step 2 "After" item 2 tells the agent to look for."""

    def test_an_old_marketplace_listed_is_named_for_retiring(self):
        self.assertTrue(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: (0, LISTING_WITH_OLD)))

    def test_only_the_new_marketplace_means_nothing_to_retire(self):
        self.assertFalse(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: (0, LISTING_NEW_ONLY)))

    def test_the_old_name_inside_a_path_is_not_a_marketplace(self):
        listing = LISTING_NEW_ONLY.replace(
            "/h/.config/data-noodler/marketplace", "/h/ga-tools-backup/marketplace")
        self.assertFalse(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: (0, listing)))

    def test_the_old_name_as_a_later_word_is_not_a_marketplace(self):
        listing = LISTING_NEW_ONLY.replace(
            "/h/.config/data-noodler/marketplace", "ga-tools")
        self.assertFalse(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: (0, listing)))

    def test_a_listing_that_fails_is_unknown_not_nothing(self):
        self.assertIsNone(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: (1, "error: no such command")))
        self.assertIsNone(upgrade.codex_has_old_marketplace(
            "/bin/codex", lister=lambda codex: None))

    def test_the_lister_is_asked_about_the_codex_found(self):
        seen = []
        upgrade.codex_has_old_marketplace(
            "/opt/x/codex", lister=lambda codex: seen.append(codex) or (0, ""))
        self.assertEqual(seen, ["/opt/x/codex"])

    def _row(self, which, listing):
        plan = mock.Mock(venv_python="/v/bin/python", base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/g", platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=which), \
                mock.patch.object(upgrade, "list_codex_marketplaces",
                                  side_effect=lambda codex: listing) as lister:
            checks, _ = upgrade.preflight(plan, [], running=[])
        rows = [c for c in checks if c[1] == "Codex"]
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0][0], "the Codex row is information, never a FIX")
        return rows[0][2], lister

    def test_preflight_names_retiring_only_with_an_old_marketplace(self):
        detail, _ = self._row("/bin/codex", (0, LISTING_WITH_OLD))
        self.assertIn("ga-tools", detail)
        self.assertIn("retire", detail)

    def test_preflight_says_nothing_of_retiring_with_none_to_retire(self):
        detail, _ = self._row("/bin/codex", (0, LISTING_NEW_ONLY))
        self.assertIn("refresh its plugin", detail)
        self.assertNotIn("retire", detail)
        self.assertNotIn("old-named", detail)

    def test_preflight_says_it_could_not_check_when_the_listing_fails(self):
        detail, _ = self._row("/bin/codex", (1, "boom"))
        self.assertIn("codex plugin marketplace list", detail)
        self.assertIn("ga-tools", detail)
        self.assertNotIn("nothing to retire", detail)

    def test_the_chatgpt_apps_copy_counts_as_codex(self):
        app = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, app, True)
        copy = os.path.join(app, "codex")
        open(copy, "w").close()
        with mock.patch.object(upgrade.codex_cli, "CHATGPT_APP_CODEX", copy):
            detail, lister = self._row(None, (0, LISTING_NEW_ONLY))
        self.assertIn(copy, detail)
        self.assertIn("the ChatGPT app's copy", detail)
        lister.assert_called_once_with(copy)

    def test_no_codex_lists_nothing(self):
        detail, lister = self._row(None, (0, LISTING_WITH_OLD))
        self.assertEqual(detail, "not installed")
        lister.assert_not_called()


class TestBasePythonPatch(unittest.TestCase):
    """The base-python row shows the patch version, and the
    one the venv being replaced was built from. Comparisons stay at
    major.minor: a venv runs on any patch of its minor."""

    def _row(self, venv_cfg=None, out=None, base="/b/py", venv_python="/v/bin/python"):
        venv = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, venv, True)
        if venv_cfg is not None:
            with open(os.path.join(venv, "pyvenv.cfg"), "w") as f:
                f.write(venv_cfg)
        plan = mock.Mock(venv_python=venv_python, base_python=base,
                         constraints=__file__, dist=ROOT, venv_dir=venv,
                         ga_home="/g", platform="darwin")
        patches = [mock.patch.object(upgrade.shutil, "which", return_value=None)]
        if out is not None:
            patches.append(mock.patch.object(upgrade, "run", return_value=(0, out)))
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        checks, ready = upgrade.preflight(plan, [], running=[])
        rows = {label: (ok, detail) for ok, label, detail in checks}
        return rows, ready

    def test_both_patch_versions_are_shown_when_they_differ(self):
        rows, _ = self._row("home = /x\nversion = 3.14.9\n", "3.14.10\n")
        ok, detail = rows["base python"]
        self.assertTrue(ok)
        self.assertIn("Python 3.14.10", detail)
        self.assertIn("3.14.9", detail)

    def test_uv_writes_version_info_and_it_is_read_too(self):
        rows, _ = self._row("home = /x\nversion_info = 3.14.9\n", "3.14.10\n")
        self.assertIn("3.14.9", rows["base python"][1])

    def test_the_same_patch_is_said_to_be_the_same(self):
        rows, _ = self._row("home = /x\nversion = 3.14.10\n", "3.14.10\n")
        self.assertIn("the same", rows["base python"][1])

    def test_an_unreadable_venv_version_is_not_guessed(self):
        rows, _ = self._row(None, "3.14.10\n")
        detail = rows["base python"][1]
        self.assertIn("Python 3.14.10", detail)
        self.assertNotIn("built from", detail)
        self.assertNotIn("the same", detail)

    def test_a_patch_change_is_never_a_fix(self):
        rows, ready = self._row("home = /x\nversion = 3.14.9\n", "3.14.10\n")
        self.assertTrue(ready)
        self.assertNotIn("interpreter", rows)

    def test_the_interpreter_name_still_compares_major_minor(self):
        rows, _ = self._row("home = /x\nversion = 3.14.9\n", "3.14.10\n",
                            venv_python="/v/bin/python3.14")
        self.assertNotIn("interpreter", rows)
        rows, _ = self._row("home = /x\nversion = 3.13.2\n", "3.14.10\n",
                            venv_python="/v/bin/python3.13")
        self.assertIs(rows["interpreter"][0], False)

    def test_a_real_interpreter_reports_its_patch(self):
        import platform
        rows, _ = self._row(None, None, base=sys.executable)
        self.assertIn(f"Python {platform.python_version()}", rows["base python"][1])


class TestPlanSaysWhichDesktopFolder(unittest.TestCase):
    """Through --plan: the Claude config row carries the
    reason when Claude Desktop has two data folders."""

    def test_the_desktop_row_says_why(self):
        import time
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        sup = os.path.join(home, "Library", "Application Support")
        for name, age in (("Claude", 0), ("Claude-3p", 200 * 86400)):
            os.makedirs(os.path.join(sup, name))
            cfg = os.path.join(sup, name, "claude_desktop_config.json")
            with open(cfg, "w") as f:
                f.write("{}")
            t = time.time() - age
            os.utime(cfg, (t, t))
        chosen = os.path.join(sup, "Claude", "claude_desktop_config.json")
        other = os.path.join(home, ".claude.json")
        plan = mock.Mock(venv_python="/v/bin/python", base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/g", platform="darwin")
        # Windows reads USERPROFILE for "~", not HOME.
        with mock.patch.dict(os.environ, {"HOME": home, "USERPROFILE": home}) as env, \
                mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            env.pop("CLAUDE_USER_DATA_DIR", None)
            checks, _ = upgrade.preflight(plan, [chosen, other], running=[])
        rows = [d for ok, label, d in checks if label == "Claude config"]
        desktop = [d for d in rows if d.startswith(chosen)]
        code = [d for d in rows if d.startswith(other)]
        self.assertEqual((len(desktop), len(code)), (1, 1))
        self.assertIn("Claude-3p", desktop[0])
        self.assertNotIn("Claude-3p", code[0], "only the Desktop row explains")


SERVER = ("/opt/homebrew/Cellar/python@3.14/3.14.9/Frameworks/Python.framework/"
          "Versions/3.14/Resources/Python.app/Contents/MacOS/Python "
          "/h/.config/data-noodler/server/data_noodler.py")
# The shape macOS `ps` prints for two servers under a Claude Code session
# in Terminal.
MAC_TABLE = {
    22851: (80553, SERVER),
    80606: (80553, SERVER.replace("/h/.config/data-noodler/server/data_noodler.py",
                                  "/h/.local/bin/analytics-mcp")),
    80553: (1523, "claude"),
    1523: (1517, "-zsh"),
    1517: (1299, "login -pf someone"),
    1299: (1, "/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal"),
}


class TestWhoHoldsEachServer(unittest.TestCase):
    """The apps-quit FIX names the app that holds each server,
    found by walking parent processes, so nobody has to do that by hand."""

    def owner(self, table, pid, platform="darwin"):
        return upgrade.owner_of(pid, table, platform)

    def test_the_macos_terminal_shape_is_claude_code_in_terminal(self):
        self.assertEqual(self.owner(MAC_TABLE, 22851),
                         "Claude Code (pid 80553, in Terminal)")

    def test_claude_desktop_and_its_helpers(self):
        t = {10: (5, SERVER), 5: (1, "/Applications/Claude.app/Contents/MacOS/Claude")}
        self.assertEqual(self.owner(t, 10), "Claude Desktop (pid 5)")
        t = {10: (6, SERVER),
             6: (5, "/Applications/Claude.app/Contents/Frameworks/Claude Helper.app/"
                    "Contents/MacOS/Claude Helper --type=utility"),
             5: (1, "/Applications/Claude.app/Contents/MacOS/Claude")}
        self.assertEqual(self.owner(t, 10), "Claude Desktop (pid 6)")

    def test_claude_code_installed_through_npm_runs_under_node(self):
        t = {10: (7, SERVER), 7: (1, "node /usr/local/lib/node_modules/@anthropic-ai/claude-code/cli.js")}
        self.assertEqual(self.owner(t, 10), "Claude Code (pid 7)")
        t = {10: (7, SERVER), 7: (1, "node /usr/local/bin/claude")}
        self.assertEqual(self.owner(t, 10), "Claude Code (pid 7)")

    def test_codex_and_the_chatgpt_app(self):
        t = {10: (8, SERVER), 8: (3, "/opt/homebrew/bin/codex"),
             3: (1, "/Applications/iTerm.app/Contents/MacOS/iTerm2")}
        self.assertEqual(self.owner(t, 10), "Codex (pid 8, in iTerm)")
        t = {10: (8, SERVER), 8: (1, "/Applications/ChatGPT.app/Contents/MacOS/ChatGPT")}
        self.assertEqual(self.owner(t, 10), "the ChatGPT app (pid 8)")
        t = {10: (8, SERVER),
             8: (2, "/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex app-server"),
             2: (1, "/Applications/ChatGPT.app/Contents/MacOS/ChatGPT")}
        self.assertEqual(self.owner(t, 10), "Codex (pid 8, in the ChatGPT app)")

    def test_an_app_whose_name_has_spaces(self):
        t = {10: (9, SERVER), 9: (4, "claude"),
             4: (1, "/Applications/Visual Studio Code.app/Contents/MacOS/Electron")}
        self.assertEqual(self.owner(t, 10), "Claude Code (pid 9, in Visual Studio Code)")

    def test_python_app_is_never_the_owner_or_the_host(self):
        t = {10: (11, SERVER), 11: (1, SERVER)}
        self.assertNotIn("Python", self.owner(t, 10))

    def test_python_between_the_holder_and_the_terminal_is_skipped(self):
        t = {10: (9, SERVER), 9: (8, "claude"), 8: (4, SERVER),
             4: (1, "/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal")}
        self.assertEqual(self.owner(t, 10), "Claude Code (pid 9, in Terminal)")

    def test_an_unknown_parent_is_named_as_itself(self):
        t = {10: (12, SERVER), 12: (1, "/usr/local/bin/some-tool --serve")}
        self.assertEqual(self.owner(t, 10), "some-tool (pid 12)")

    def test_a_parent_that_has_exited_is_said_plainly(self):
        self.assertEqual(self.owner({10: (999, SERVER)}, 10),
                         "pid 10, whose parent has exited")

    def test_a_cycle_in_the_table_ends(self):
        t = {10: (20, SERVER), 20: (21, "-zsh"), 21: (20, "-zsh")}
        self.assertIn("pid 10", self.owner(t, 10))

    def test_windows_desktop_and_claude_code_are_told_apart(self):
        t = {10: (30, r'"C:\Py\python.exe" C:\Users\you\.config\data-noodler\server\data_noodler.py'),
             30: (1, r'"C:\Users\you\AppData\Local\AnthropicClaude\app-1.2.3\claude.exe" --type=renderer')}
        self.assertEqual(self.owner(t, 10, "win32"), "Claude Desktop (pid 30)")
        t[30] = (1, r'C:\Users\you\.local\bin\claude.exe')
        self.assertEqual(self.owner(t, 10, "win32"), "Claude Code (pid 30)")
        t[30] = (1, r'"C:\Program Files\WindowsApps\Claude_1.2.3.0_x64__abc\app\Claude.exe"')
        self.assertEqual(self.owner(t, 10, "win32"), "Claude Desktop (pid 30)")

    def test_the_ps_table_parses(self):
        text = "  80553  1523 claude\n 1299     1 /System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal\n\nbad line\n"
        self.assertEqual(upgrade.parse_process_table(text),
                         {80553: (1523, "claude"),
                          1299: (1, "/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal")})

    def _plan(self):
        return mock.Mock(venv_python="/v/bin/python", base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/h/.config/data-noodler", platform="darwin",
                         launchers=["/h/.local/bin/analytics-mcp"])

    @staticmethod
    def _host_paths(table):
        # The matcher joins ga_home with the HOST's separator, so a darwin
        # scenario run on Windows needs the server path built the same way.
        server = os.path.join("/h/.config/data-noodler", "server", "data_noodler.py")
        return {pid: (pp, cmd.replace("/h/.config/data-noodler/server/data_noodler.py", server))
                for pid, (pp, cmd) in table.items()}

    def _fix(self, table, **kw):
        with mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, ready = upgrade.preflight(self._plan(), [], **(kw or {"table": self._host_paths(table)}))
        rows = [(ok, d) for ok, label, d in checks if label == "apps quit"]
        self.assertEqual(len(rows), 1)
        return rows[0], ready

    def test_preflight_names_the_holder_once_with_its_count(self):
        (ok, detail), ready = self._fix(MAC_TABLE)
        self.assertIs(ok, False)
        self.assertFalse(ready)
        self.assertIn("2 process(es)", detail)
        self.assertEqual(detail.count("Claude Code (pid 80553, in Terminal)"), 1)
        self.assertIn("2 processes", detail)
        self.assertNotIn("Python.app", detail, "the cut-off command line is gone")

    def test_a_real_run_with_hits_reads_the_process_table(self):
        hits = ["/h/.local/bin/analytics-mcp", "data_noodler.py"]
        with mock.patch.object(upgrade, "running_servers", return_value=hits), \
                mock.patch.object(upgrade, "process_table",
                                  return_value=self._host_paths(MAC_TABLE)) as table:
            (ok, detail), _ = self._fix(None, running=None)
        table.assert_called_once_with("darwin")
        self.assertIs(ok, False)
        self.assertIn("2 process(es)", detail, "the count is running_servers', not the table's")
        self.assertIn("Claude Code (pid 80553, in Terminal)", detail)

    def test_with_no_table_the_command_lines_are_shown(self):
        hits = ["python /h/.config/data-noodler/server/data_noodler.py"]
        with mock.patch.object(upgrade, "running_servers", return_value=hits), \
                mock.patch.object(upgrade, "process_table", return_value=None):
            (ok, detail), _ = self._fix(None, running=None)
        self.assertIs(ok, False)
        self.assertIn(hits[0], detail)
        self.assertNotIn("held by", detail)

    def test_preflight_with_nothing_running_is_ok(self):
        (ok, _), _ = self._fix({1299: (1, "/System/Applications/Utilities/Terminal.app/Contents/MacOS/Terminal")})
        self.assertIs(ok, True)


RECEIPT = """[tool]
requirements = [
    { name = "analytics-mcp", specifier = "==0.7.0" },
    { name = "google-auth-oauthlib" },
]
entrypoints = [
    { name = "analytics-mcp", install-path = "/h/.local/bin/analytics-mcp", from = "analytics-mcp" },
]
"""


class TestToolReceiptMatchesTheInstall(unittest.TestCase):
    """A uv receipt copied unchanged from the old venv names the version the
    venv was first made with (for example ==0.7.0, with 1.1.0 installed), so
    `uv tool list` would report the wrong one, and a `uv tool upgrade` may
    follow that pin. The kept receipt names the version the upgrade
    installed."""

    def test_the_pin_is_rewritten_to_what_was_installed(self):
        out = upgrade.refresh_uv_receipt(RECEIPT, "analytics-mcp==1.1.0")
        self.assertIn('{ name = "analytics-mcp", specifier = "==1.1.0" }', out)
        self.assertNotIn("0.7.0", out)

    def test_everything_else_is_left_byte_for_byte(self):
        out = upgrade.refresh_uv_receipt(RECEIPT, "analytics-mcp==1.1.0")
        self.assertEqual(out.replace("==1.1.0", "==0.7.0"), RECEIPT)

    def test_an_unpinned_requirement_stays_unpinned(self):
        text = RECEIPT.replace(', specifier = "==0.7.0"', "")
        self.assertEqual(upgrade.refresh_uv_receipt(text, "analytics-mcp==1.1.0"), text)

    def test_a_requirement_with_no_pin_changes_nothing(self):
        self.assertEqual(upgrade.refresh_uv_receipt(RECEIPT, "analytics-mcp"), RECEIPT)

    def test_a_similar_name_is_not_touched(self):
        text = RECEIPT.replace('name = "analytics-mcp", specifier', 'name = "analytics-mcp-dev", specifier')
        self.assertEqual(upgrade.refresh_uv_receipt(text, "analytics-mcp==1.1.0"), text)

    def test_the_kept_receipt_in_the_new_venv_names_the_new_pin(self):
        old, new = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, old, True)
        self.addCleanup(shutil.rmtree, new, True)
        with open(os.path.join(old, "uv-receipt.toml"), "w") as f:
            f.write(RECEIPT)
        upgrade.keep_tool_receipts(old, new)
        with open(os.path.join(new, "uv-receipt.toml")) as f:
            self.assertIn('specifier = "' + upgrade.ANALYTICS_MCP.split("analytics-mcp", 1)[1] + '"', f.read())

    def test_line_endings_are_kept_byte_for_byte(self):
        # Text mode turns \r\n into \n on read,
        # and \n into \r\n on write on Windows.
        old, new = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, old, True)
        self.addCleanup(shutil.rmtree, new, True)
        for ending in ("\r\n", "\n"):
            with self.subTest(ending=repr(ending)):
                raw = RECEIPT.replace("\n", ending).encode()
                with open(os.path.join(old, "uv-receipt.toml"), "wb") as f:
                    f.write(raw)
                upgrade.keep_tool_receipts(old, new)
                with open(os.path.join(new, "uv-receipt.toml"), "rb") as f:
                    got = f.read()
                self.assertEqual(got.replace(b"==1.1.0", b"==0.7.0"), raw)

    def test_a_receipt_that_cannot_be_rewritten_is_still_kept(self):
        old, new = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, old, True)
        self.addCleanup(shutil.rmtree, new, True)
        with open(os.path.join(old, "uv-receipt.toml"), "wb") as f:
            f.write(b"\xff\xfe not utf-8")
        upgrade.keep_tool_receipts(old, new)
        with open(os.path.join(new, "uv-receipt.toml"), "rb") as f:
            self.assertEqual(f.read(), b"\xff\xfe not utf-8")

    def test_pipx_metadata_is_still_copied_as_it_was(self):
        old, new = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, old, True)
        self.addCleanup(shutil.rmtree, new, True)
        with open(os.path.join(old, "pipx_metadata.json"), "w") as f:
            f.write(RECEIPT)       # even text the uv rewrite would change
        upgrade.keep_tool_receipts(old, new)
        with open(os.path.join(new, "pipx_metadata.json")) as f:
            self.assertEqual(f.read(), RECEIPT)


class TestWhatRemains(unittest.TestCase):
    """The list follows the setup skill's "After" items, and
    names only what applies to this machine."""

    def _items(self, codex=None, targets=("claude_code",), ga_home="/h/.config/data-noodler"):
        plan = mock.Mock(platform="darwin", targets=list(targets), ga_home=ga_home,
                         old_venv="/h/.config/data-noodler/venv.old-20261128-210000")
        with mock.patch.object(upgrade.codex_cli, "find_codex",
                               return_value=(codex, "path" if codex else None)):
            return "\n".join(upgrade.remaining_after_upgrade(plan))

    def test_every_machine_gets_probe_cleanup_and_the_report(self):
        items = self._items(targets=("claude_desktop",))
        self.assertIn("probe.py", items)
        self.assertIn("venv.old-20261128-210000", items)
        self.assertIn("Step 10", items)

    def test_codex_only_when_it_is_here(self):
        self.assertIn("Codex", self._items(codex="/bin/codex"))
        self.assertNotIn("Codex", self._items(codex=None))

    def test_the_claude_code_skills_only_when_it_is_a_target(self):
        self.assertIn("copy_skills.py", self._items(targets=("claude_code",)))
        self.assertNotIn("copy_skills.py", self._items(targets=("claude_desktop",)))

    def test_the_home_move_only_on_an_old_home(self):
        self.assertIn("migrate_home.py", self._items(ga_home="/h/.config/ga-mcp"))
        self.assertNotIn("migrate_home.py", self._items())


class TestVersionNamedInterpreter(unittest.TestCase):
    """config.json's venv_python must exist in the rebuilt venv, Windows names included."""

    def _checks(self, venv_python, platform, version="3.12"):
        plan = mock.Mock(venv_python=venv_python, base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/g", platform=platform)
        with mock.patch.object(upgrade, "run",
                               return_value=(0, version + "\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, _ = upgrade.preflight(plan, [], running=[])
        return [c for c in checks if c[1] == "interpreter"]

    def test_windows_pythonw_is_fine_and_python3_exe_is_not(self):
        self.assertEqual(self._checks(r"C:\v\Scripts\pythonw.exe", "win32"), [])
        self.assertTrue(self._checks(r"C:\v\Scripts\python3.exe", "win32"))

    def test_posix_matching_version_name_is_fine(self):
        self.assertEqual(self._checks("/v/bin/python3.12", "darwin"), [])

    def test_a_version_named_interpreter_must_match_the_base(self):
        plan = mock.Mock(venv_python="/v/bin/python3.12", base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir="/v",
                         ga_home="/g", platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.13\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, ready = upgrade.preflight(plan, [], running=[])
        self.assertFalse(ready)
        self.assertTrue(any(label == "interpreter" and ok is False
                            for ok, label, _ in checks))


if __name__ == "__main__":
    unittest.main()


class TestOldCopies(unittest.TestCase):
    """--plan and the closing message count what Step 9 offers to remove."""

    def setUp(self):
        self.home = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.home, True)
        self.venv = os.path.join(self.home, "analytics-mcp")

    def _dir(self, name, size=0):
        d = os.path.join(self.home, name)
        os.makedirs(d)
        with open(os.path.join(d, "f"), "wb") as f:
            f.write(b"x" * size)
        return d

    def test_every_kind_of_earlier_copy_is_found(self):
        want = {self._dir(n) for n in (
            "bin.ga-old-20261101-000000", "server.ga-old-20261101-000000",
            "marketplace.ga-old-20261101-000000",
            "companion.ga-old-20261001-000000",
            "analytics-mcp.old-20261119-195852",
            "server.failed-20261101-000000")}
        self.assertEqual(set(upgrade.old_copies(self.home, self.venv)), want)

    def test_live_folders_backups_and_retired_skills_are_not_counted(self):
        for n in ("bin", "server", "marketplace", "retired-skills",
                  "install-reports", "server.ga-backup-20261101-000000"):
            self._dir(n)
        for n in ("config.json.ga-backup-20261101-000000", "config.json"):
            open(os.path.join(self.home, n), "w").close()
        self.assertEqual(upgrade.old_copies(self.home, self.venv), [])

    def test_a_venv_copy_kept_beside_the_venv_is_found(self):
        side = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, side, True)
        venv = os.path.join(side, "analytics-mcp")
        os.makedirs(venv + ".old-20261101-000000")
        self.assertEqual(upgrade.old_copies(self.home, venv),
                         [venv + ".old-20261101-000000"])

    def test_a_link_named_like_a_copy_is_not_counted(self):
        target = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, target, True)
        try:
            os.symlink(target, os.path.join(self.home, "bin.ga-old-1"))
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        self.assertEqual(upgrade.old_copies(self.home, self.venv), [])

    def test_the_row_names_the_venvs_folder_when_a_copy_is_there(self):
        side = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, side, True)
        self.venv = os.path.join(side, "analytics-mcp")
        os.makedirs(self.venv + ".old-1")
        self._dir("bin.ga-old-1")
        _ok, _label, detail = self._row(self.home)
        self.assertIn(self.home, detail)
        self.assertIn(side, detail)

    def test_payload_copies_follow_the_installs_own_list_of_names(self):
        # One rule for which folders are old payload copies: a name the
        # install learns to keep a rollback for is counted here too.
        import install
        self._dir("oldname.ga-old-1")
        with mock.patch.object(install, "LEGACY_PAYLOAD",
                               install.LEGACY_PAYLOAD + ("oldname",)):
            found = upgrade.old_copies(self.home, self.venv)
        self.assertEqual([os.path.basename(p) for p in found],
                         ["oldname.ga-old-1"])

    def test_every_payload_copy_the_install_reports_is_counted(self):
        import install
        for n in ("bin.ga-old-1", "server.ga-old-1", "companion.ga-old-1"):
            self._dir(n)
        open(os.path.join(self.home, "config.json.ga-backup-1"), "w").close()
        rollbacks = {p for p in install.find_backups(self.home, [])
                     if ".ga-old-" in os.path.basename(p)}
        self.assertEqual(rollbacks, set(upgrade.old_copies(self.home,
                                                           self.venv)))

    def test_the_size_is_every_byte_inside(self):
        a = self._dir("bin.ga-old-1", 1000)
        b = self._dir("server.ga-old-1", 2500)
        self.assertEqual(upgrade.tree_bytes([a, b]), 3500)

    def _row(self, home):
        plan = mock.Mock(venv_python="/v/bin/python", base_python="/b/py",
                         constraints=__file__, dist=ROOT, venv_dir=self.venv,
                         ga_home=home, platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None):
            checks, _ = upgrade.preflight(plan, [], running=[])
        rows = [c for c in checks if c[1] == "old copies"]
        self.assertEqual(len(rows), 1, checks)
        return rows[0]

    def test_the_plan_names_the_count_the_size_and_the_offer(self):
        self._dir("bin.ga-old-1", 3 * 1024 * 1024)
        self._dir("analytics-mcp.old-1", 1024 * 1024)
        ok, _label, detail = self._row(self.home)
        self.assertIsNone(ok)            # information, never a FIX
        self.assertIn("2 earlier copies", detail)
        self.assertIn("4.0 MB", detail)
        self.assertIn("Step 9", detail)

    def test_the_plan_says_none_when_there_are_none(self):
        ok, _label, detail = self._row(self.home)
        self.assertIsNone(ok)
        self.assertIn("none", detail)


class TestATemporaryPackageFolderIsNamed(unittest.TestCase):
    """The README says a temporary folder won't do for the package: the
    steps after the upgrade, and the next upgrade, run from it."""

    def _rows(self, dist):
        plan = mock.Mock(venv_python="/v/bin/python", base_python="/b/py",
                         constraints=__file__, dist=dist, venv_dir="/v",
                         ga_home="/g", platform="darwin")
        with mock.patch.object(upgrade, "run", return_value=(0, "3.12\n")), \
                mock.patch.object(upgrade.shutil, "which", return_value=None), \
                mock.patch.object(upgrade.os.path, "exists", return_value=True):
            checks, ready = upgrade.preflight(plan, [], running=[])
        return [c for c in checks if c[1] == "package place"], ready

    def test_a_package_under_the_temporary_folder_gets_a_warning_row(self):
        dist = os.path.join(tempfile.gettempdir(), "x", "data-noodler")
        rows, _ = self._rows(dist)
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0][0])          # information: never blocks
        self.assertIn("WARNING", rows[0][2])
        self.assertIn("temporary", rows[0][2])

    def test_macos_real_temporary_folders_are_known_without_resolving(self):
        # On a host where /tmp is not a link to /private/tmp (Windows, Linux)
        # the macOS paths must still read as temporary.
        with mock.patch.object(upgrade.os.path, "realpath",
                               side_effect=lambda p: os.path.abspath(p)):
            for p in ("/private/tmp/c/data-noodler",
                      "/private/var/folders/ab/T/c/data-noodler"):
                self.assertTrue(upgrade.in_temporary_folder(p), p)

    def test_the_usual_temporary_folders_are_known(self):
        for p in ("/tmp/c/data-noodler", "/private/tmp/c/data-noodler",
                  "/var/folders/ab/cd/T/c/data-noodler"):
            self.assertTrue(upgrade.in_temporary_folder(p), p)

    def test_a_package_in_the_users_own_folder_gets_no_row(self):
        rows, _ = self._rows(ROOT)
        self.assertEqual(rows, [])
        self.assertFalse(upgrade.in_temporary_folder(
            os.path.join(os.path.expanduser("~"), "data-noodler")))

    def test_the_folder_python_reports_counts_even_with_no_tmp_variables(self):
        env = {k: v for k, v in os.environ.items()
               if k not in ("TMPDIR", "TEMP", "TMP")}
        with mock.patch.object(upgrade.tempfile, "gettempdir",
                               return_value="/scratch/own-temp"), \
                mock.patch.dict(upgrade.os.environ, env, clear=True):
            self.assertTrue(upgrade.in_temporary_folder(
                "/scratch/own-temp/c/data-noodler"))

    def test_a_package_reached_through_a_link_into_a_temporary_folder(self):
        inside = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, inside, True)
        kept = os.path.realpath(tempfile.mkdtemp(dir=os.path.expanduser("~")))
        self.addCleanup(shutil.rmtree, kept, True)
        link = os.path.join(kept, "data-noodler")
        try:
            os.symlink(inside, link)
        except (OSError, NotImplementedError):
            self.skipTest("no links here")
        self.assertTrue(upgrade.in_temporary_folder(link))

    def test_a_folder_that_only_starts_with_tmp_is_not_temporary(self):
        self.assertFalse(upgrade.in_temporary_folder("/tmpfiles/data-noodler"))
