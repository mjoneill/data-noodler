"""Search Console uses Data Noodler's own credential, and no other login.

It used to ask google.auth.default for a login. When Data Noodler's own
credential file was missing, that went on to whatever else the machine had: a
GOOGLE_APPLICATION_CREDENTIALS from another tool, gcloud's own login, a cloud
metadata server. So Search Console could quietly read as a different Google
account from Analytics, with that account's sites. Now it loads the file the
config names, and refuses, saying why, when that file is missing.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

DIST = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(DIST, "server"))
import gsc  # noqa: E402

try:
    import google.auth  # noqa: F401
    HAVE_AUTH = True
except ImportError:
    HAVE_AUTH = False


def authorized_user(client_id):
    return {"type": "authorized_user", "client_id": client_id,
            "client_secret": "placeholder-secret", "refresh_token": "placeholder-token"}


@unittest.skipUnless(HAVE_AUTH, "needs google-auth (CI installs it)")
class SearchConsoleUsesOnlyItsOwnLogin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="dn-gsc-cred-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ours = os.path.join(self.tmp, "data-noodler-credential.json")
        self.other = os.path.join(self.tmp, "someone-elses-login.json")
        with open(self.other, "w") as f:
            json.dump(authorized_user("other-login.apps.googleusercontent.com"), f)
        cfg = os.path.join(self.tmp, "config.json")
        with open(cfg, "w") as f:
            json.dump({"oauth_client_file": os.path.join(self.tmp, "client.json"), "adc_file": self.ours,
                       "venv_python": sys.executable, "properties_csv": os.path.join(self.tmp, "p.csv")}, f)
        # another login present on the machine, the way another tool would leave one
        self.env = mock.patch.dict(os.environ, {"DATA_NOODLER_CONFIG": cfg,
                                                "GOOGLE_APPLICATION_CREDENTIALS": self.other,
                                                "CLOUDSDK_CONFIG": os.path.join(self.tmp, "gcloud")})
        self.env.start()
        self.addCleanup(self.env.stop)

    def test_with_our_credential_missing_it_refuses_and_says_why(self):
        with self.assertRaises(gsc.GscError) as ctx:
            sess = gsc.authorized_session()
            self.fail(f"it signed in with another login: {getattr(sess.credentials, 'client_id', '?')}")
        msg = str(ctx.exception)
        self.assertIn(self.ours, msg, "it names the file it looked for")
        self.assertIn("credential_status", msg, "and where to go next")
        self.assertNotIn("placeholder-secret", msg)

    def test_with_our_credential_present_it_is_the_one_used(self):
        with open(self.ours, "w") as f:
            json.dump(authorized_user("ours.apps.googleusercontent.com"), f)
        sess = gsc.authorized_session()
        self.assertEqual(sess.credentials.client_id, "ours.apps.googleusercontent.com",
                         "the session must carry our login, not the one GOOGLE_APPLICATION_CREDENTIALS names")
        self.assertIn(gsc.SCOPE, sess.credentials.scopes or [])


if __name__ == "__main__":
    unittest.main()
