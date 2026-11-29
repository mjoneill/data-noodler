"""Who owns the Python a venv is built on, read from files only.

The venv records its base Python in pyvenv.cfg (`home`). When that Python is
Homebrew's, whether it stays depends on how Homebrew came to install it: a
formula the user asked for stays until they remove it, but one installed
only as another formula's dependency can be removed by a later `brew
install`, `brew upgrade` or clean-up once nothing needs it, and the venv
built on it then stops starting. Homebrew records which in the formula's
INSTALL_RECEIPT.json (`installed_on_request`).

This reads files and runs nothing: no brew command, no download.

Standard library only.
"""

import json
import os
import re

_CELLAR = re.compile(r"^(.*/Cellar)/([^/]+)/([^/]+)(?:/|$)")


def owner(path):
    """{kind, formula, version, installed_on_request} for an interpreter, or
    for the folder pyvenv.cfg names as `home`. kind is "homebrew", "uv" or
    "other". installed_on_request is True, False, or None when unknown."""
    real = os.path.realpath(path).replace(os.sep, "/")
    out = {"kind": "other", "formula": None, "version": None,
           "installed_on_request": None}
    m = _CELLAR.match(real)
    if m:
        out.update(kind="homebrew", formula=m.group(2), version=m.group(3))
        receipt = os.path.join(m.group(1), m.group(2), m.group(3),
                               "INSTALL_RECEIPT.json")
        try:
            with open(receipt, encoding="utf-8") as f:
                value = json.load(f).get("installed_on_request")
        except (OSError, ValueError, AttributeError):
            value = None
        if isinstance(value, bool):
            out["installed_on_request"] = value
    elif "/uv/python/" in real:
        out["kind"] = "uv"
    return out


def for_venv(venv_dir):
    """owner() of the base Python named in venv_dir's pyvenv.cfg, plus its
    `home`; None when there is no readable pyvenv.cfg or no home in it."""
    try:
        with open(os.path.join(venv_dir, "pyvenv.cfg"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in lines:
        key, _, value = line.partition("=")
        if key.strip().lower() == "home" and value.strip():
            home = value.strip()
            return dict(owner(home), home=home)
    return None


def at_risk(o):
    """True only when Homebrew says it installed this Python as a
    dependency; an unknown answer is not reported as a risk."""
    return bool(o) and o["kind"] == "homebrew" \
        and o["installed_on_request"] is False


def note(o):
    """A few words for the base Python row."""
    if not o or o["kind"] == "other":
        return ""
    if o["kind"] == "uv":
        return "managed by uv"
    said = {True: "installed on request",
            False: "installed only as a dependency",
            None: "how Homebrew installed it is unknown"}
    return f"Homebrew's {o['formula']} {o['version']}, " \
           f"{said[o['installed_on_request']]}"


def warning(o):
    """What to tell the user when at_risk(o)."""
    return (f"Homebrew installed {o['formula']} only as another formula's "
            "dependency, so a later brew install, upgrade or clean-up can "
            "remove it once nothing needs it, and the venv built on it would "
            f"stop starting. `brew tab --installed-on-request {o['formula']}` "
            "marks it as wanted and changes nothing else. (`brew install` "
            "marks it too, but it also upgrades the formula when it is "
            "outdated, which would replace the Python the venv runs on.) "
            "That is the user's call.")
