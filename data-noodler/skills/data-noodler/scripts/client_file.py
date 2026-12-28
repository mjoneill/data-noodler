#!/usr/bin/env python3
"""Check an OAuth client file before anything trusts it.

The sign-in flow sends the person's browser to the file's `auth_uri` and sends
the code Google returns to the file's `token_uri`. Setup finds this file by
searching Downloads, Desktop and Documents, so a file planted there could keep
Google's real consent page and name someone else's `token_uri`: the person
approves a real Google page, sees success, and the code goes to a stranger.

So a client file is accepted only when it is a Desktop-app client ("installed")
and both addresses are exactly one of Google's. Anything else is refused, and
the refusal never repeats the file's secret.

Usage:
    <python> -I client_file.py <path>    # exit 0: fine, with its client_id; 1: refused, with why; 2: usage
"""
import json
import re
import sys

# Exact strings, compared whole: no prefix match, no case folding, no parsing
# that a lookalike host or an extra path could slip through.
GOOGLE_AUTH_URIS = frozenset({
    "https://accounts.google.com/o/oauth2/auth",
    "https://accounts.google.com/o/oauth2/v2/auth",
})
GOOGLE_TOKEN_URIS = frozenset({
    "https://oauth2.googleapis.com/token",
    "https://accounts.google.com/o/oauth2/token",
    "https://www.googleapis.com/oauth2/v4/token",
})


# The form Google gives a client id. Only an id in this form is shown: an
# agent reads the output, and a planted file chooses its own client_id.
GOOGLE_CLIENT_ID = re.compile(r"[0-9]{6,}-[a-z0-9]+\.apps\.googleusercontent\.com\Z")


def _shown(value):
    """An address as the refusal may show it: a string, cut short; anything
    else only by its type, so a value that is not an address is never echoed."""
    if isinstance(value, str):
        return repr(value[:120])
    return f"a {type(value).__name__}, not an address"


def check(path):
    """None when the file at `path` is a Desktop-app client whose two addresses
    are Google's own; otherwise one sentence saying what is wrong."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return f"there is no file at {path}"
    except (OSError, ValueError) as e:
        return f"{path} could not be read as JSON ({type(e).__name__})"
    if not isinstance(data, dict) or list(data) != ["installed"]:
        # The file's own key names are never repeated: a planted file picks them.
        return (f"{path} is not a Desktop-app OAuth client: its top level must be exactly "
                '"installed", and it isn\'t')
    installed = data["installed"]
    if not isinstance(installed, dict):
        return f'{path}: "installed" is not an object'
    for key, allowed in (("auth_uri", GOOGLE_AUTH_URIS), ("token_uri", GOOGLE_TOKEN_URIS)):
        value = installed.get(key)
        if not (isinstance(value, str) and value in allowed):
            what = "is missing" if key not in installed else f"is {_shown(value)}"
            return (f"{path}: its {key} {what}, which is not one of Google's own addresses. "
                    "A client file that sends the sign-in anywhere else is refused: it could "
                    "hand the person's Google access to a stranger. Get the file again from "
                    "its maintainer, or from your own Google Cloud project.")
    return None


def main(argv):
    if len(argv) != 1:
        sys.stderr.write("usage: client_file.py <path to the OAuth client file>\n")
        return 2
    why = check(argv[0])
    if why:
        print(f"REFUSED: {why}")
        return 1
    with open(argv[0], encoding="utf-8") as f:
        client_id = json.load(f)["installed"].get("client_id")
    if isinstance(client_id, str) and GOOGLE_CLIENT_ID.match(client_id):
        shown = f"client {client_id}"
    else:
        shown = "its client_id is not in Google's usual form, so it is not shown"
    print(f"ok: {argv[0]} is a Desktop-app client whose addresses are Google's own; {shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
