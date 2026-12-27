"""A sign-in that Google granted more access than we asked for is not saved.

mint_adc.py asks for two read-only scopes. If Google's answer carries others
(a consent screen for a broader client, a tampered flow), it used to print a
warning and save the credential anyway, so the saved login could do more
than read. It now refuses to save it and says which scopes were extra.

The sign-in flow is replaced by a stand-in google_auth_oauthlib that answers
with chosen scopes, so no browser opens and nothing reaches Google.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MINT = os.path.join(ROOT, "skills", "data-noodler", "scripts", "mint_adc.py")
ASKED = ["https://www.googleapis.com/auth/analytics.readonly",
         "https://www.googleapis.com/auth/webmasters.readonly"]
BROADER = "https://www.googleapis.com/auth/analytics.edit"

STAND_IN = textwrap.dedent('''
    import json, os
    class _Creds:
        def __init__(self):
            self.scopes = json.loads(os.environ["STAND_IN_SCOPES"])
            self.refresh_token = "placeholder-token"
            self.client_id = "123456789012-abcdefghijklmnop.apps.googleusercontent.com"
            self.client_secret = "placeholder-secret"
    class InstalledAppFlow:
        @classmethod
        def from_client_secrets_file(cls, path, scopes):
            return cls()
        def run_local_server(self, **kw):
            return _Creds()
''')


class TheGrantIsExactlyWhatWasAsked(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dn-mint-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        pkg = os.path.join(self.dir, "stand-in", "google_auth_oauthlib")
        os.makedirs(pkg)
        open(os.path.join(pkg, "__init__.py"), "w").close()
        with open(os.path.join(pkg, "flow.py"), "w") as f:
            f.write(STAND_IN)
        client = os.path.join(self.dir, "client.json")
        with open(client, "w") as f:
            json.dump({"installed": {
                "client_id": "123456789012-abcdefghijklmnop.apps.googleusercontent.com",
                "client_secret": "placeholder-secret", "redirect_uris": ["http://localhost"],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token"}}, f)
        self.adc = os.path.join(self.dir, "credential.json")
        self.cfg = os.path.join(self.dir, "config.json")
        with open(self.cfg, "w") as f:
            json.dump({"oauth_client_file": client, "adc_file": self.adc, "venv_python": sys.executable,
                       "properties_csv": os.path.join(self.dir, "p.csv")}, f)

    def mint(self, granted):
        env = {**os.environ, "DATA_NOODLER_CONFIG": self.cfg, "STAND_IN_SCOPES": json.dumps(granted),
               "PYTHONPATH": os.path.join(self.dir, "stand-in")}
        return subprocess.run([sys.executable, MINT], capture_output=True, text=True, env=env, timeout=60)

    def test_a_broader_grant_is_refused_and_nothing_is_saved(self):
        r = self.mint(ASKED + [BROADER])
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertFalse(os.path.exists(self.adc), "a credential broader than asked for was saved")
        self.assertIn(BROADER, r.stdout + r.stderr, "it names the extra scope")
        self.assertFalse([n for n in os.listdir(self.dir) if n.startswith("credential.json")],
                         "no temporary copy is left either")
        self.assertNotIn("placeholder-secret", r.stdout + r.stderr)
        self.assertNotIn("placeholder-token", r.stdout + r.stderr)

    def test_the_exact_grant_is_saved(self):
        r = self.mint(ASKED)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(self.adc) as f:
            self.assertEqual(json.load(f)["type"], "authorized_user")


if __name__ == "__main__":
    unittest.main()
