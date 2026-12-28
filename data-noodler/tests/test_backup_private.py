"""A backup is never readable by more people than the file it backs up.

bootstrap_config --force writes the new config owner-only (0600), but its
backup used to keep the original's mode. On a machine where an older version
left config.json 0644, the backup beside it stayed readable by every account
on the machine after the config itself was tightened. Every backup is now
owner-only, whatever the original was.
"""
import json
import os
import shutil
import stat
import sys
import tempfile
import unittest

DIST = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(DIST, "installer"))
import bootstrap_config  # noqa: E402
import safe_write  # noqa: E402

mode = lambda p: stat.S_IMODE(os.stat(p).st_mode)


@unittest.skipIf(os.name == "nt", "POSIX permission bits")
class BackupsAreOwnerOnly(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dn-bak-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_a_loose_original_gets_an_owner_only_backup(self):
        p = os.path.join(self.tmp, "config.json")
        with open(p, "w") as f:
            f.write("{}\n")
        for loose in (0o644, 0o664, 0o666, 0o604):
            with self.subTest(mode=oct(loose)):
                os.chmod(p, loose)
                b = safe_write.backup_copy(p)
                self.assertEqual(mode(b) & 0o077, 0, f"backup of a {oct(loose)} file is {oct(mode(b))}")
                self.assertTrue(mode(b) & 0o600 == 0o600, "and its owner can still read and write it")

    def test_a_forced_config_rewrite_leaves_no_looser_backup(self):
        p = os.path.join(self.tmp, "config.json")
        with open(p, "w") as f:
            json.dump({"adc_file": "/x"}, f)
        os.chmod(p, 0o644)                       # what an older version left behind
        bootstrap_config.write_config(p, {"adc_file": "/y"}, force=True)
        backups = [os.path.join(self.tmp, n) for n in os.listdir(self.tmp) if ".ga-backup-" in n]
        self.assertEqual(len(backups), 1)
        self.assertEqual(mode(p) & 0o077, 0, "the new config is owner-only")
        self.assertLessEqual(mode(backups[0]) & 0o077, mode(p) & 0o077,
                             f"the backup ({oct(mode(backups[0]))}) is looser than the config ({oct(mode(p))})")


if __name__ == "__main__":
    unittest.main()
