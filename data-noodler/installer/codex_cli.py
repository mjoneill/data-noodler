"""Finding Codex and reading its marketplaces (#2132 item 3).

probe.py and upgrade.py both ask "is Codex here, and what does it list?".
One module answers, so the two can't disagree. Everything here is
read-only: `codex plugin marketplace list` changes nothing.
"""

import os
import shutil
import subprocess

# The ChatGPT Mac app carries its own copy of the Codex command, which
# reads the same ~/.codex settings (the setup skill, "No codex command?").
CHATGPT_APP_CODEX = ("/Applications/ChatGPT.app/Contents/Resources/"
                     "codex-cli/bin/codex")


def find_codex(platform, which=None, exists=None):
    """(command, how it was found): "path", "chatgpt_app", or (None, None)."""
    which = shutil.which if which is None else which
    exists = os.path.exists if exists is None else exists
    on_path = which("codex")
    if on_path:
        return on_path, "path"
    if platform == "darwin" and exists(CHATGPT_APP_CODEX):
        return CHATGPT_APP_CODEX, "chatgpt_app"
    return None, None


def run_listing(codex):
    """(returncode, output) of the listing, or None when it could not run."""
    try:
        proc = subprocess.run([codex, "plugin", "marketplace", "list"],
                              capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def marketplaces(codex, runner=None):
    """The marketplace names Codex lists, or None when the listing failed.

    A name is the first word of a row, so a path containing a name is not
    one. The header row ("MARKETPLACE  ROOT") is not a marketplace."""
    result = (runner or run_listing)(codex)
    if not result or result[0] != 0:
        return None
    names = []
    for line in result[1].splitlines():
        words = line.split()
        if words and words[0] != "MARKETPLACE":
            names.append(words[0])
    return names
