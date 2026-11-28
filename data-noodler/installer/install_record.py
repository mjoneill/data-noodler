"""Where an install came from (#2132 item 4).

install.py writes <home>/install-record.json when it finishes: the package
version, the folder it was installed from, the git commit when that folder
is a clone, and the time. upgrade.py --plan and probe.py read the version
from it.

The record names a folder under the user's home, so it stays on the
machine: an install report quotes its version, commit and time, never its
folder. Writing it can never fail an install that otherwise worked; a
failed write is a warning.
"""

import datetime
import json
import os
import subprocess

import safe_write

NAME = "install-record.json"
PLUGIN_JSON = ("data-noodler", "marketplace", "plugins", "data-noodler",
               ".codex-plugin", "plugin.json")


def package_version(repo_root):
    """The package's one version number: its plugin's (#2132 item 1)."""
    try:
        with open(os.path.join(repo_root, *PLUGIN_JSON), encoding="utf-8") as f:
            version = json.load(f).get("version")
    except (OSError, ValueError, AttributeError):
        return None
    return version if isinstance(version, str) and version else None


def git_head(repo_root):
    """The clone's HEAD commit, or None when git can't say."""
    try:
        proc = subprocess.run(["git", "-C", repo_root, "rev-parse", "HEAD"],
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    head = (proc.stdout or "").strip()
    return head if proc.returncode == 0 and len(head) >= 40 else None


def build(repo_root, now=None, git=None):
    commit = None
    if os.path.exists(os.path.join(repo_root, ".git")):
        commit = (git or git_head)(repo_root)
    if now is None:
        now = _now()
    return {"version": package_version(repo_root),
            "source": os.path.abspath(repo_root),
            "commit": commit,
            "recorded_at": now}


def path_in(ga_home):
    return os.path.join(ga_home, NAME)


def write(ga_home, record):
    safe_write.write_atomically(path_in(ga_home),
                                json.dumps(record, indent=2) + "\n")


def read(ga_home):
    """(record, error). (None, None) when there is no record."""
    path = path_in(ga_home)
    if not os.path.exists(path):
        return None, None
    try:
        with open(path, encoding="utf-8") as f:
            record = json.load(f)
    except (OSError, ValueError) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if not isinstance(record, dict):
        return None, f"{path} does not hold a JSON object"
    return record, None


def record_install(ga_home, repo_root, log=print):
    """Write the record; True when it was written. Never raises."""
    try:
        write(ga_home, build(repo_root))
        return True
    except Exception as exc:                  # never fails the install
        log(f"Warning: the install worked, but its record "
            f"({path_in(ga_home)}) could not be written: "
            f"{type(exc).__name__}: {exc}")
        return False


def _now():
    return datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def add_remaining(ga_home, items, now=None, log=print):
    """Add what remained when an upgrade finished (#2132 item 6): a
    snapshot with its time, which the next session reads first and then
    checks against the machine. It replaces any earlier one whole and is
    never ticked off. True when written; never raises. With no record
    there is nothing to add to, and the install has already warned."""
    try:
        record, _ = read(ga_home)
        if record is None:
            return False
        record["remaining"] = {"as_of": now or _now(), "items": list(items)}
        write(ga_home, record)
        return True
    except Exception as exc:                  # never fails the upgrade
        log(f"Warning: the upgrade worked, but what remains could not be "
            f"added to {path_in(ga_home)}: {type(exc).__name__}: {exc}")
        return False

