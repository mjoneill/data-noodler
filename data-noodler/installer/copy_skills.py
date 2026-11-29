#!/usr/bin/env python3
"""Install or refresh the Claude Code skills, without touching anyone's own.

The installing agent runs this (Step 6 of a fresh install; after an upgrade),
not upgrade.py: skills are per app, and only Claude Code reads
~/.claude/skills. Codex gets its skill inside the plugin.

The rule (decided 2026-10-25): a skill folder is refreshed only when this
package put it there, which the marker file inside it records. A folder
without the marker is someone's own -- edits a user made to their copy, or a
copy they wrote themselves -- and an upgrade that overwrote it would silently
replace them. (The skills' source is the repo's skills/ folder, #2106.)
Those are reported, never touched; the agent tells the user and, only on a
yes, re-runs with --replace NAME.

Nothing is ever deleted. In a folder with the marker, a file the new version
no longer ships is moved out to <home>/retired-skills/, because left in place
it can still be read as guidance; a folder that only empties because of the
move is removed. In a folder refreshed on --replace, such files were the
user's, so they are reported and left where they are.

    python copy_skills.py   exit 0: done
                            exit 2: a folder this package did not install
                                    differs -- the user decides (--replace)
                            exit 1: a skill could not be installed at all
    python copy_skills.py --replace data-noodler

Standard library only.
"""

import argparse
import filecmp
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import home as home_mod  # noqa: E402

MARKER = ".data-noodler-installed"
# #1999: the marker's name before the product had one name; still ours.
LEGACY_MARKERS = (".ga-" "mcp-installed",)
MARKER_TEXT = ("Installed by Data Noodler. Its presence lets a later "
               "install refresh this folder. Delete this file to keep your "
               "own changes from being refreshed.\n")


def sources(ga_home, dist):
    # #2106: both skills install from the package's own skills/ folder. The
    # analytics skill used to come from the Codex plugin inside ga_home; the
    # install still puts a copy there for Codex, but this is its source.
    # ga_home is kept for callers; retire_legacy still needs it.
    return {
        "data-noodler": os.path.join(dist, "skills", "data-noodler"),
        "data-noodler-setup": os.path.join(dist, "skills", "data-noodler-setup"),
    }


def _is_marked(folder):
    return any(os.path.exists(os.path.join(folder, m))
               for m in (MARKER,) + LEGACY_MARKERS)


def _same_tree(a, b):
    cmp = filecmp.dircmp(a, b, ignore=[MARKER, *LEGACY_MARKERS, "__pycache__"])
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    # dircmp's diff_files is a SHALLOW compare: same size and mtime reads as
    # the same file whatever it holds (#2009). Read the bytes.
    _match, mismatch, errors = filecmp.cmpfiles(a, b, cmp.common_files,
                                                shallow=False)
    if mismatch or errors:
        return False
    return all(_same_tree(os.path.join(a, d), os.path.join(b, d))
               for d in cmp.common_dirs)


def _first_link(folder):
    """The first link anywhere inside `folder`, or None. Not followed."""
    for root, dirs, files in os.walk(folder):
        for name in dirs + files:
            path = os.path.join(root, name)
            if os.path.islink(path):
                return path
    return None


def _extra_files(src, dest):
    extra = []
    for root, dirs, files in os.walk(dest):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        rel = os.path.relpath(root, dest)
        for f in files:
            if f == MARKER or f in LEGACY_MARKERS:
                continue
            if not os.path.exists(os.path.join(src, rel, f)):
                extra.append(os.path.normpath(os.path.join(rel, f)))
    return extra


# Statuses, and what each means for the exit code. Structured rather than
# read out of the message text (code review #6).
DONE = ("installed", "refreshed", "unchanged", "not-ours-same")
DECIDE = ("not-ours-differs", "legacy-not-ours")
FAILED = ("missing-source", "blocked")


def _retire_extra(src, dest, extra, retire_dir):
    """Move each extra file (relative to dest) under retire_dir, keeping its
    relative path, then remove folders the moves left empty that src does not
    have. Returns the folder the files went to."""
    for rel in extra:
        target = os.path.join(retire_dir, rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.move(os.path.join(dest, rel), target)
    for root, _dirs, _files in os.walk(dest, topdown=False):
        rel = os.path.relpath(root, dest)
        if rel != "." and not os.listdir(root) \
                and not os.path.isdir(os.path.join(src, rel)):
            os.rmdir(root)
    return retire_dir


def install_skill(name, src, skills_dir, replace=False, retire_to=None):
    """(status, detail); status is one of DONE, DECIDE or FAILED.

    retire_to: the folder that files a marked folder no longer ships are
    moved into. None reports them and leaves them in place."""
    dest = os.path.join(skills_dir, name)
    if not os.path.isdir(src):
        return "missing-source", f"nothing to install from {src}"
    if os.path.islink(dest):
        # A linked skill folder points somewhere this package did not choose
        # -- often someone's working copy. Refreshing or replacing it would
        # write into that, so it is never touched, even on --replace (#2009).
        return "blocked", (f"{dest} is a link (to {os.path.realpath(dest)}). "
                           "Left untouched; the skill is NOT installed. "
                           "Replace the link with a real folder, or remove "
                           "it, and re-run.")
    if os.path.lexists(dest) and not os.path.isdir(dest):
        return "blocked", (f"{dest} exists and is not a folder (a file or a "
                           "broken link). Left untouched; the skill is NOT "
                           "installed.")
    if not os.path.exists(dest):
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc"))
        _mark(dest)
        return "installed", dest
    marked = _is_marked(dest)
    if not marked and not replace:
        if _same_tree(src, dest):
            return "not-ours-same", (
                f"{dest} was not installed by this package (no {MARKER}), "
                "but its files match the new version. Left untouched.")
        return "not-ours-differs", (
            f"{dest} was not installed by this package (no {MARKER}) and "
            "its files differ from the new version. Left untouched.")
    # Everything below writes into dest, and copytree follows a link inside
    # it -- a linked subfolder or file -- into whatever it points at. The
    # top-level check above is not enough on its own (review of
    # PR #22), so nothing is written while any link is inside.
    inner = _first_link(dest)
    if inner is not None:
        return "blocked", (f"{inner} is a link (to {os.path.realpath(inner)})."
                           f" Left {dest} untouched; the skill is NOT "
                           "refreshed. Replace the link with a real file or "
                           "folder, or remove it, and re-run.")
    if _same_tree(src, dest):
        _mark(dest)
        return "unchanged", dest
    shutil.copytree(src, dest, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    _mark(dest)
    extra = _extra_files(src, dest)
    if extra and marked and retire_to:
        import datetime
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        moved_to = _retire_extra(src, dest, extra, os.path.join(
            retire_to, f"{name}.no-longer-shipped-{stamp}"))
        return "refreshed", (f"{dest} (moved out, no longer shipped: "
                             f"{', '.join(extra)} -> {moved_to})")
    return "refreshed", dest + (
        f" (not removed, no longer shipped: {', '.join(extra)})" if extra
        else "")


# #1999: skill names this package used before the product had one name.
LEGACY_SKILLS = ("google-analytics", "ga-mcp-setup")


def retire_legacy(skills_dir, ga_home):
    """Move this package's old-named skills out of the skills folder.

    [(status, detail)]. Moved to <ga_home>/retired-skills/, never deleted,
    and never beside the skills: any folder there registers as a skill, so a
    renamed copy would still show up. A folder without the marker is
    someone's own and is only reported (status legacy-not-ours, a DECIDE).
    """
    import datetime
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    results = []
    for name in LEGACY_SKILLS:
        old = os.path.join(skills_dir, name)
        if not os.path.isdir(old):
            continue
        if not _is_marked(old):
            results.append(("legacy-not-ours", (
                f"{old} has an old name of this package's skill but was not "
                f"installed by it (no {MARKER}). Left in place; it now "
                "duplicates the data-noodler skill. Ask the user whether to "
                "remove it.")))
            continue
        retired = os.path.join(ga_home, "retired-skills")
        os.makedirs(retired, exist_ok=True)
        dest = os.path.join(retired, f"{name}.ga-old-{stamp}")
        shutil.move(old, dest)
        results.append(("retired", f"{old} -> {dest}"))
    return results


def _mark(dest):
    with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
        f.write(MARKER_TEXT)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--home", "--ga-home", dest="ga_home",
                    default=home_mod.default_home())
    ap.add_argument("--dist", default=os.path.dirname(here))
    ap.add_argument("--skills-dir",
                    default=os.path.expanduser("~/.claude/skills"))
    ap.add_argument("--replace", action="append", default=[],
                    metavar="NAME",
                    help="refresh this skill even though this package did "
                         "not install it -- only after the user said yes")
    args = ap.parse_args()
    os.makedirs(args.skills_dir, exist_ok=True)
    statuses = []
    for name, src in sources(os.path.normpath(args.ga_home),
                             args.dist).items():
        status, detail = install_skill(
            name, src, args.skills_dir, replace=name in args.replace,
            retire_to=os.path.join(os.path.normpath(args.ga_home),
                                   "retired-skills"))
        print(f"{status:<16} {name}: {detail}")
        statuses.append(status)
    for status, detail in retire_legacy(args.skills_dir,
                                        os.path.normpath(args.ga_home)):
        print(f"{status:<16} {detail}")
        statuses.append(status)
    if any(s in FAILED for s in statuses):
        return 1
    if any(s in DECIDE for s in statuses):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
