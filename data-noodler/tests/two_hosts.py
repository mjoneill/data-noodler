"""Tests here run on macOS and on Windows. Read this before comparing paths.

The suite runs on both hosts, and many tests build a macOS scenario that is
then run on a Windows host too. A path comparison that is right on the host
it was written on can be wrong on the other. Three shapes account for most of
it:

1. A path that resolves on one host only. On macOS /tmp is a link to
   /private/tmp, so resolving one gives the other. On Windows /tmp is not a
   link, and the two are different paths. Code that needs both to count
   names both; a test that relies on the link passes on a Mac alone.

2. A separator kept from the caller. os.path.expanduser("~/x.json") keeps the
   "/" it was given, so on Windows it returns C:\\Users\\example/x.json, while
   os.path.join builds C:\\Users\\example\\x.json. Both name one file, and the
   strings differ.

3. A variable only one host reads. On Windows "~" comes from USERPROFILE, and
   HOME is ignored. A test that moves the home folder sets both.

The rule that covers the first two: never compare a path the code made with
one the test built another way. Build the expectation with the same call, or
compare with same_path() below, which is the short way to do it right.

Nothing can run Windows before a push, so the Windows job in CI is the only
check of that host. A test that fakes sys.platform still runs on the real
host's os.path.
"""

import os


def same_path(a, b, flavor=os.path):
    """True when a and b name the same path by the path module's rules:
    separators and redundant parts are normalized, and case is folded where
    the path module folds it, which is on Windows. On macOS the filesystem
    usually folds case and this does not, so "/a/X" and "/a/x" compare as
    different here though they open one file there. Nothing on disk is read,
    so links are not followed. `flavor` is the path module to judge by
    (ntpath or posixpath), for a test that checks one host's rules from the
    other."""
    return flavor.normcase(flavor.normpath(a)) == flavor.normcase(flavor.normpath(b))
