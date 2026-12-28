"""Sign-in saves exactly the access it asked for, judged from what Google granted.

mint_adc.py asks for two read-only scopes. Two things were wrong:
- In google-auth-oauthlib, `creds.scopes` is what we ASKED for; what Google
  granted is `creds.granted_scopes`. So the check read the request and never
  fired, and "Scopes actually granted" printed the request.
- Without OAUTHLIB_RELAX_TOKEN_SCOPE, oauthlib itself raises on any grant that
  differs from the request, as a raw "Scope has changed" traceback nobody can
  act on.
mint_adc.py now sets that variable itself, reads granted_scopes, and refuses
both a broader grant and a narrower one (a box left unticked), in words.

These tests run mint_adc.py on the REAL sign-in library. Only the browser step
is replaced: a sitecustomize patches run_local_server to call the library's
own fetch_token against a made-up token answer, so nothing reaches Google.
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
A = "https://www.googleapis.com/auth/analytics.readonly"
W = "https://www.googleapis.com/auth/webmasters.readonly"
BROADER = "https://www.googleapis.com/auth/drive"

try:
    import google_auth_oauthlib.flow  # noqa: F401
    HAVE_OAUTHLIB = True
except ImportError:
    HAVE_OAUTHLIB = False

# Patches only the browser step. Everything after it -- parsing the token
# answer, checking scopes, building the credentials -- is the real library.
SITECUSTOMIZE = textwrap.dedent('''
    import io, json, os
    from requests import Response
    from requests.adapters import BaseAdapter
    from google_auth_oauthlib.flow import InstalledAppFlow

    class _TokenAnswer(BaseAdapter):
        def send(self, request, **kw):
            r = Response(); r.status_code = 200; r.request = request; r.url = request.url
            r.headers["content-type"] = "application/json"
            r.raw = io.BytesIO(json.dumps({
                "access_token": "placeholder-access", "refresh_token": "placeholder-refresh",
                "token_type": "Bearer", "expires_in": 3600,
                "scope": os.environ["FAKE_GRANTED_SCOPE"]}).encode())
            return r
        def close(self):
            pass

    def run_local_server(self, **kw):
        self.redirect_uri = "http://localhost"
        self.oauth2session.mount("https://", _TokenAnswer())
        self.fetch_token(code="placeholder-code")
        return self.credentials

    InstalledAppFlow.run_local_server = run_local_server
''')


@unittest.skipUnless(HAVE_OAUTHLIB, "needs google-auth-oauthlib (the installed venv has it)")
class TheGrantIsExactlyWhatWasAsked(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dn-mint-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.patch = os.path.join(self.dir, "patch")
        os.makedirs(self.patch)
        with open(os.path.join(self.patch, "sitecustomize.py"), "w") as f:
            f.write(SITECUSTOMIZE)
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
        env = {k: v for k, v in os.environ.items() if k != "OAUTHLIB_RELAX_TOKEN_SCOPE"}
        env.update(DATA_NOODLER_CONFIG=self.cfg, FAKE_GRANTED_SCOPE=" ".join(granted), PYTHONPATH=self.patch)
        return subprocess.run([sys.executable, MINT], capture_output=True, text=True, env=env, timeout=60)

    def assertRefused(self, r, *words):
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertNotIn("Traceback", out, "a refusal is a sentence, not a traceback")
        self.assertFalse(os.path.exists(self.adc), "nothing is saved")
        self.assertFalse([n for n in os.listdir(self.dir) if n.startswith("credential.json")], "nor a temporary copy")
        for w in words:
            self.assertIn(w, out)
        for secret in ("placeholder-secret", "placeholder-refresh", "placeholder-access"):
            self.assertNotIn(secret, out)

    def test_a_broader_grant_is_refused_and_names_the_extra_scope(self):
        self.assertRefused(self.mint([A, W, BROADER]), BROADER, "Nothing was saved")

    def test_a_narrower_grant_is_refused_and_says_a_box_was_left_unticked(self):
        self.assertRefused(self.mint([A]), W, "unticked")

    def test_the_exact_grant_is_saved_in_any_order(self):
        for granted in ([A, W], [W, A]):
            with self.subTest(granted=granted):
                if os.path.exists(self.adc):
                    os.remove(self.adc)
                r = self.mint(granted)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                with open(self.adc) as f:
                    self.assertEqual(json.load(f)["type"], "authorized_user")
                granted_lines = r.stdout.split("Scopes actually granted by Google:")[1]
                self.assertIn(A, granted_lines)
                self.assertIn(W, granted_lines)


if __name__ == "__main__":
    unittest.main()
