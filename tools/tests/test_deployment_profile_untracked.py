"""A deployment's filled-in profile is never tracked.

data-noodler/deployment.json names a deployment's maintainer and where its
install reports go. The repository ships only deployment.template.json;
the filled-in copy is ignored, so an update never collides with it and it
cannot be committed by accident. The leak guard's profile rule still
refuses one that is force-added.
"""

import os
import subprocess
import unittest

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def git(*args):
    r = subprocess.run(["git", *args], cwd=TOP, capture_output=True, text=True)
    return r.returncode, r.stdout


class TestTheProfileIsNotTracked(unittest.TestCase):

    def test_no_deployment_json_is_tracked(self):
        rc, out = git("ls-files")
        self.assertEqual(rc, 0)
        files = out.split("\n")
        self.assertIn("data-noodler/deployment.template.json", files)
        tracked = [f for f in files if os.path.basename(f) == "deployment.json"]
        self.assertEqual(tracked, [])

    def test_a_deployment_json_beside_the_template_is_ignored(self):
        rc, _ = git("check-ignore", "-q", "data-noodler/deployment.json")
        self.assertEqual(rc, 0, "git would track a filled-in data-noodler/deployment.json")

    def test_the_template_itself_is_not_ignored(self):
        # The control for the row above: an ignore pattern wide enough to
        # catch the template would also pass it.
        rc, _ = git("check-ignore", "-q", "data-noodler/deployment.template.json")
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
