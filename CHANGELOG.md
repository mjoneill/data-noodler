# Changelog

[Data Noodler](README.md) › Changelog

What changed in how Data Noodler behaves, newest first, in plain language.

An entry is added whenever something a user or an agent can see changes: a tool, one of its options, the instructions the server gives the agent, a file in either skill, an installer flag, or the version of Google's analytics-mcp that gets installed. Each entry names the documents that were checked against the change and says which of them changed. A test compares the "Surface" code on the newest entry with those things and fails when they differ, so a change to any of them can't ship without an entry. Each entry needs a heading, a Surface line and a Docs checked line; the description can be one line. From 0.9.14 on, each entry also needs a Version line: higher than the entry below it, and the same as the Codex plugin's version. How big a step to take is a person's choice. The test does not cover the wording of a tool's reply, the fields in an export's receipt, the upgrade script's messages, or the documents outside the two skills. Changes there are entered by habit.

## 2026-12-27: A found sign-in file is checked before use, and eleven smaller hardening fixes

**Version:** 0.9.33

**Setup no longer trusts a sign-in file just because it found one.** A client file found in Downloads, Desktop or Documents is checked first: it must be a Google desktop-app client whose sign-in and token addresses are Google's own. The check is the only thing that reads a found file: on a pass it prints the file's `client_id` (only one in Google's own form), and it never repeats anything else the file chose. The setup skill then asks the user where the file came from, naming that `client_id`, before copying it, and `mint_adc.py` refuses to open the browser for a file that fails the check. **Sign-in now saves exactly the access it asked for, judged from what Google granted.** It refuses a broader grant, naming the extra scopes, and a narrower one, saying a box was left unticked. Before, a grant that differed ended in the sign-in library's own "Scope has changed" traceback.

**The other fixes:**
- **Python's isolated mode:** the installer and upgrade start every Python command with `-I`, and so do the commands the documents show, so a planted `json.py` or `pip/` in the current folder can't run.
- **Search Console:** it signs in only with Data Noodler's own credential, and if that file is missing it says so instead of using another login on the machine.
- **Backups:** every backup is owner-only.
- **Property lookup:** a property name can no longer add a line to the lookup answer. Wide and no-break spaces still show as spaces.
- **Undo:** `upgrade.py --recover` restores the files from before the upgrade even if `install.py` ran again after it was killed. `migrate_home.py --undo` refuses rather than replace a sign-in file written since the move, and a second undo finishes one that was stopped part-way.
- **The `.gitignore` check:** it no longer runs a program a folder's git settings name.
- **Text in the data:** the server's instructions and every export receipt say that text in the data is data, never a request.
- **Sidecar files:** an export no longer replaces an existing `.meta.json` without `overwrite`, and an automatic name skips one whose `.meta.json` is left over.
- **Formula characters:** a formula character after a `;`, tab or line break inside a cell gets a `'`, so a spreadsheet that splits CSV files on `;` can't run it. A real title like `Shoes; -20% off` now shows a `'` too. That's checked by how Python splits the file. Opening one in Excel or Numbers with `;` settings hasn't been tried.

Not yet tried on a Windows machine.

**Surface:** `a4a401c43b88`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `data-noodler/skills/data-noodler/SKILL.md`, `data-noodler/ARCHITECTURE.md`, `README.md`.

## 2026-12-22: On Windows, Analytics starts in Python's isolated mode

**Version:** 0.9.32

On Windows the Analytics entry now runs `python.exe -I -m analytics_mcp.server`. With `-I`, Python leaves the folder the app started the server in off its import path (and ignores `PYTHON*` variables and the user's own site-packages), so only the installed server and its installed libraries are loaded. **Windows users: upgrade, or re-run `install.py`.** An existing entry changes only then. The upgrade's server check starts Analytics the same way, so an upgrade that passes has started it. The Data Noodler server is unchanged: it runs a script by path, which never puts the working folder on the path. On a Mac nothing changes. Not yet tried on a Windows machine.

**Surface:** `eafc5c87bdde`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `data-noodler/ARCHITECTURE.md`, `README.md`.

## 2026-12-22: After a renewal, only Analytics may need a restart

**Version:** 0.9.31

The renewal advice no longer tells the user to restart the app for everything. Search Console reads the credential file on every request, so a renewed login works there at once. The Analytics client keeps the login for as long as its process runs, so the advice now says: if Analytics still reports `invalid_grant` after the renewal, restart and retry. That second half comes from reading the code; it hasn't yet been watched happen at a renewal. The same wording is in `credential_status`, the `credential_status` tool description, the server's instructions to the agent, `mint_adc.py`'s closing line, the analytics skill and the setup skill's troubleshooting page.

**Surface:** `a6abeba23093`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md`, `data-noodler/ARCHITECTURE.md`, `data-noodler/BUILD-YOUR-OWN.md`, `README.md`.

## 2026-11-29: Codex on native Windows gets its servers directly

**Version:** 0.9.30

The Codex plugin starts its servers through `/bin/sh`, which native Windows doesn't have, and a plugin's servers take their start command from the plugin. On Windows the install now gives the installed plugin an empty server list, so the plugin carries only the skill, and `install.py --codex-commands` prints (changing nothing) the two `codex mcp add` commands for this machine, with the same interpreter, script and environment the Claude apps get there. The setup skill has the agent run them, then add the plugin for the skill. A machine that already added the plugin keeps the old servers until the plugin is refreshed. On a Mac nothing changes. Not yet tried on a Windows machine.

**Surface:** `4a31d7deecfc`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `data-noodler/ARCHITECTURE.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `README.md`.

## 2026-11-29: A deployment's own profile is no longer tracked by git

**Version:** 0.9.29

The package now ships only `deployment.template.json`. A deployment's filled-in `deployment.json` stays in the same folder, and git ignores it, so updating a kept copy never collides with it and it can't be committed by accident. START-HERE has a first-time setup copy the template to `deployment.json` and fill that in, asks, when there is no `deployment.json`, whether someone gave the user the package and gets theirs first, and otherwise treats it the way it treats a blank `maintainer`; and says to zip the package folder itself for a hand-off, or send `deployment.json` alongside, since git-based copies leave it out. It no longer asks anyone to edit the plugin's `plugin.json`, which changes with every release, so the example prompts Codex shows stay as shipped. A kept copy with a filled-in `deployment.json` meets one last refusal on its first update to this version; the setup skill's four steps get through it, now ending with copying the saved file back.

**Surface:** `01ba563e158d`

**Docs checked:** `data-noodler/START-HERE.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `README.md`, `data-noodler/BUILD-YOUR-OWN.md`, `data-noodler/GOOGLE-CLOUD-SETUP.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`.

## 2026-11-29: A skill folder copied by hand is no longer refreshed over

**Version:** 0.9.28

The two skill folders in the package no longer carry the `.data-noodler-installed` marker. The marker is how `copy_skills.py` knows it put a skill folder in place and may refresh it, and the installer writes it into each folder it installs. Because the source folders carried it too, a copy of a skill made by hand looked installed, and the next install or upgrade replaced it, edits included, and reported `refreshed`. Such a copy is now reported as `not-ours-differs` with exit 2 and left as it is, which is what the setup skill already says happens; the agent asks the user before replacing it. Skill folders the installer placed are refreshed as before. A hand copy made from an earlier version still holds the marker: delete that file in the copy to keep its changes.

**Surface:** `623b62c2f7dc`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/ARCHITECTURE.md`, `README.md`.

## 2026-11-29: Four small command gaps in the install steps

**Version:** 0.9.27

Step 3 of the setup skill now gives the commands for finding a loose OAuth client file, for checking it without printing its contents, and for copying it into place; the Windows forms are on the Windows page. The install line for macOS quotes the constraints path, in the skill and in the hint `bootstrap_config.py` prints, so a package kept in a folder with a space in its name installs. The two Codex lines that add the marketplace say how to name the folder on Windows, where a program is not given `~` expanded, and the note for saving the client file gives the Windows folder. `<data-noodler home>` in the Codex lines is defined.

**Surface:** `ff082eb14b47`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `README.md`, `data-noodler/START-HERE.md`, `data-noodler/BUILD-YOUR-OWN.md`.

## 2026-11-29: An upgrade gets through when the kept copy holds a filled-in deployment profile

**Version:** 0.9.26

A deployer fills in `data-noodler/deployment.json` and the plugin's `plugin.json`, and git refuses to update a kept copy over files that were changed. The setup skill's upgrade step now gives four ordered steps for that: save each file and a record of what the user changed outside the repository, check both are there, restore the tracked copy and update, then re-apply only the user's changes to the new file and tell the user. Any other refusal still stops the upgrade. On Windows, the note a user keeps when Claude Desktop has to be quit now sends the next session to Desktop's Code tab, which can run commands; the Claude Code only registration has its own command; and the step that gets the package says how to tell whether git is installed and which unpacked folder is the package.

**Surface:** `74444d21bb5d`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/START-HERE.md`, `README.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`.

## 2026-11-29: verify.py finds the Claude configs by name, and a Windows setup that quits Claude Desktop can continue

**Version:** 0.9.25

`verify.py --config` now also takes `claude_desktop` or `claude_code`. It finds that app's config the same way `install.py` does when it registers, and prints the file it chose. So the check reads the file the registration wrote, including a Microsoft Store Claude Desktop, whose folder name differs on each machine. The setup skill's Step 7 and Step 8 use it, so they no longer need a typed path. When the agent runs inside Claude Desktop, the block it hands the user for registering Desktop now comes with a note to keep: which step to continue from, where the setup skill is, and the agent's notes so far. A new session picks up from that note, since it does not remember the old one. On a fresh install, the skill says how to get the package: where to put it, the clone command, and, without git, the zip and which unpacked folder is `<repo>`. On Windows, `references/windows.md` comes before Step 1, because the probe needs a real Python.

**Surface:** `341e9b46f823`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `README.md`, `data-noodler/START-HERE.md`.

## 2026-11-29: The setup skill gives every Windows command it needs

**Version:** 0.9.24

Steps 1 to 8 of the setup skill now give the PowerShell form wherever the command differs on Windows. Step 1 says what to do when `python` is only the Store placeholder: install Python first, then run the probe by the new interpreter's full path. Step 4 has a Windows command that names the venv directly. Step 5's check reads the credential from `probe.py`, and Step 8 is one line per config with `$env:USERPROFILE` in place of `~`. Each line that starts with a quoted path has the `& ` PowerShell needs. The skill says to ask the user when it is unclear whether the agent runs inside the Claude app or a terminal. The Windows reference links the Python download, says the install folder follows the version (`Python312`, `Python313`), and gives `bootstrap_config.py` by its full path. Troubleshooting says how the DNS setting reaches a Windows entry, and that the weekly sign-in applies to an app in Testing, not an Internal one. Paths that can hold spaces are quoted, in the docs and in the install command `bootstrap_config.py` prints on Windows, the clone command has a PowerShell form, the Windows page says PowerShell does not wait for the Python installer to finish, and the hand-off for Claude Desktop has the user confirm the config path from their own PowerShell window. The Windows page's Python section is now headed "First: a real Python", since the probe in Step 1 needs it too.

**Surface:** `79b0b88ffb2c`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/skills/data-noodler-setup/references/install-report.md` (changed), `README.md`, `data-noodler/START-HERE.md`.

## 2026-11-29: The Windows and setup pages say what is confirmed, without the dates

**Version:** 0.9.23

The Windows reference, the troubleshooting page, the install-report template and the setup skill now state what is confirmed and under which conditions: Windows 11, no administrator rights, a machine that starts with no Python. An observation about other software (Microsoft Defender, the python.org installer, the ChatGPT app, Codex) carries the month it was made. The Windows page's two "Confirmed" sections are one list. No command, path, flag or instruction changes.

**Surface:** `ee6890b8c0b0`

**Docs checked:** `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/skills/data-noodler-setup/references/install-report.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `README.md`, `data-noodler/START-HERE.md`.

## 2026-11-29: The examples use different made-up sites

**Version:** 0.9.22

The example sites and paths in the server's guidance, the query skill, the Codex plugin's starter prompts and `deployment.json` are different made-up ones: `shop.example.net`, `magazine.example.net`, `support.example.net` and `/guides/getting-started`. The guidance on a site tracked in more than one property now says "an organization-wide rollup". The hint for naming a session gives `pricing-page-review` as its example. Three helper scripts in the query skill have reworded comments. Nothing behaves differently.

**Surface:** `32df1eae11e1`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/START-HERE.md` (changed), `README.md`, `data-noodler/README.md`, `data-noodler/BUILD-YOUR-OWN.md`, `data-noodler/ARCHITECTURE.md`, `data-noodler/skills/data-noodler-setup/SKILL.md`.

## 2026-11-29: The check warns when the package is in a temporary folder

**Version:** 0.9.21

The README says a temporary folder won't do for the package, but `upgrade.py --plan` still said "ok" for one. It now adds a `package place` row with a warning when the package sits in a folder the system may empty: Python's temporary folder, TMPDIR, TEMP or TMP, `/tmp`, `/var/tmp`, or macOS's `/var/folders`. The steps after the upgrade, and the next upgrade, run from the package. The warning never blocks the upgrade. The setup skill tells the agent to move to a copy in a folder the user keeps before the hand-off. Also in this release: the base Python warning (0.9.20) now offers `brew tab --installed-on-request`, which only marks the formula, in place of `brew install`, which would upgrade an outdated one.

**Surface:** `84e1a66226c1`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `README.md`, `data-noodler/START-HERE.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`.

## 2026-11-29: The check says whether Homebrew may remove the Python the servers run on

**Version:** 0.9.20

The servers' venv is built on an existing Python. When that is a Homebrew Python Homebrew installed only because another formula needed it, a later `brew install`, `brew upgrade` or clean-up can remove it once nothing needs it, and both servers then stop starting. The machine check (`probe.py`) now has a `base_python` section saying which Python the venv is built on and who owns it, with `at_risk` set when Homebrew says it is only a dependency. `upgrade.py --plan` names the owner on its base Python row and adds a warning row in that case. The fix it names, `brew tab --installed-on-request <formula>`, marks the formula as wanted and changes nothing else (`brew install` would also upgrade an outdated formula, replacing that Python). It is the user's call, and nothing is run for them. The warning never blocks the upgrade. Everything is read from files: no brew command runs and nothing is fetched.

**Surface:** `e5e818301757`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/install-report.md`.

## 2026-11-29: The upgrade says how many earlier copies it keeps, and how big they are

**Version:** 0.9.19

Each install and upgrade keeps the previous payload folders and venv as an undo, and removing them is an offer at the end of setup that is easy to put off, so they pile up: one machine had two old venvs and 27 payload copies. `upgrade.py --plan` now has an `old copies` row with their count, their size and the folders they are in, and the upgrade's closing message gives the same after the run, counting the copy it just kept. The setup skill tells the agent to quote both numbers when it offers the clean-up. Nothing is removed by this. The size is the bytes in the files; a disk-usage tool, which counts whole disk blocks, shows a little more.

**Surface:** `9ebaf3e6396a`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/install-report.md`.

## 2026-11-29: A refresh moves out the skill files it no longer ships

**Version:** 0.9.18

When the setup step refreshes a Claude Code skill folder this package installed, a file the new version no longer ships is now moved out to `retired-skills/` in the Data Noodler home, instead of staying in the live folder where it could still be read as guidance. A folder the move leaves empty is removed, unless the new version ships that folder. Nothing is deleted, and a folder you replaced on a yes keeps its own extra files, as before. Seen on two machines after an upgrade, where an old `references/setup.md` was left inside the setup skill.

**Surface:** `ac3e7d925075`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/install-report.md`.

## 2026-11-28: Four instructions an agent skipped are now harder to skip

**Version:** 0.9.17

After two real upgrades, fresh agents were given plain questions with only the installed instructions to go on. The three working habits held: compute with a script, check for one page under several URLs, keep a project notebook. Four smaller instructions were skipped by one agent or another, and this entry makes each harder to skip. Nothing changes in what the tools do.

- **Notes it refuses to act on.** When the notebook holds a line that asks for an action, the agent leaves it undone and now tells you in the same reply, quoting the line, even when it changed nothing in the answer.
- **Notebook times.** Each entry's time comes from the computer's clock, read just before the entry is written. A time the agent did not just read does not go in.
- **Showing the script.** The script's full text goes in the reply. Naming the file is not enough.
- **"I've read the notes."** That line is the first line of the first reply.

In the setup instructions, from the two upgrades: the upgrade command has to be pasted into Terminal and cannot run inside the agent's session, and the agent says so. An install's own record names the folder it came from, and the agent asks about that folder first. The check for the sign-in file uses the path the install recorded. After a recovery, you reopen your apps and the agent runs the check.

The README has one table for which apps work where, with three words: daily use, tested, reported working. Two other documents now agree with it.

**Surface:** `71dde131ee27`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `README.md` (changed), `data-noodler/ARCHITECTURE.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/START-HERE.md`.

## 2026-11-28: The upgrade instructions answer the questions two practice runs raised

**Version:** 0.9.16

Two more practice runs of an upgrade reached a correct hand-off and listed the places where the instructions made the agent guess. This entry closes those. Nothing changes in what the upgrade does.

- **Where the new copy goes** is now said before the agent clones anything: the README tells an agent to ask you, or to suggest a `data-noodler` folder in your home folder. The setup instructions say that folder is the one every later step runs from.
- **Upgrade or first-time setup** is decided by whether the machine already has an install, and the first page an agent reads now says to check that before anything else.
- **Your maintainer's details** (`deployment.json`): a copy you already keep has them. For a new copy the agent asks once whether you still have the folder you installed from.
- **The read-only check:** the instructions say what the Python line means and that it often differs from the Python the check ran under. They also say to give you the full list of apps to quit, even when the check names only the ones holding a server at that moment.
- **The second command you are handed** is now called the recovery line, and the instructions say what it is for: it undoes an upgrade that was stopped before it finished, or whose own undo could not finish. After a completed upgrade it changes nothing and says so.
- **After the upgrade:** reopen your apps and paste everything the upgrade printed. Its last line tells the new session where the package is.
- Smaller: which checks to make before the hand-off; which part of the upgrade script to read; two more keys of the machine check explained; "session" in place of "window" for Claude Code in the Windows notes and in two of the upgrade's messages.

**Surface:** `568915c60723`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `README.md` (changed), `data-noodler/START-HERE.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/install-report.md`.

## 2026-11-28: After an upgrade, the next session knows what's left

**Version:** 0.9.15

Quitting every app for the upgrade ends the agent's session, and the new session started with no memory of what came next. Now a finished upgrade adds a list to the install record: what remained when it finished, with the time. It names only what applies to that machine: run probe.py again, refresh the Codex plugin if Codex is here, refresh the Claude Code skills, offer the move from an old home folder, offer to delete the previous venv (naming where it is), and write the install report. `probe.py` shows the list under `install_record.remaining`, and the setup skill tells the new session to read it first and check each item against the machine. It is a snapshot and is never ticked off; the next upgrade replaces it. A list that can't be built or written is a warning, never a failed upgrade.

The upgrade's closing message now also says where the package is and which file the next agent should open, because the user pastes that output into the new session, and that session still has the old setup skill until the skills are refreshed.

**Surface:** `061371ce7e9f`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/install-report.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `README.md`.

## 2026-11-28: One version number for the package, and a record of each install

**Version:** 0.9.14

Data Noodler now has one version number, and it moves with every entry in this changelog. Each entry from this one on carries it, a test checks that each is higher than the one below, and the Codex plugin carries the same number. Before this, the only number was the plugin's, and it moved only when the plugin changed. So an upgrade could show "the same version" for a package with new tools.

Each install now leaves a record, `install-record.json` in the Data Noodler home. It holds the version, the folder it was installed from, the git commit when that folder is a clone, and the time. `upgrade.py --plan` reads the installed version from it. An install from before the record shows its plugin's version, marked "from its plugin". `probe.py` reports the record in a new `install_record` section. If the record can't be written, the install or upgrade still succeeds and prints a warning. When an upgrade is undone, by itself or with `--recover`, the record goes back to what it said before, so it never names a version that isn't installed.

The record's folder is under your home folder, so it stays on your machine: the install report quotes its version, commit and time, and leaves the folder out.

Also: the upgrade's rewrite of uv's record (`uv-receipt.toml`) now keeps that file's line endings exactly.

**Surface:** `c70e463640cd`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/install-report.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler/SKILL.md`, `README.md`, `data-noodler/ARCHITECTURE.md`.

## 2026-11-28: After an upgrade, `uv tool list` shows the version that's installed

The upgrade keeps uv's record of the tool (`uv-receipt.toml`) so that `uv tool list` still recognizes the rebuilt venv. That record kept the version the venv was first made with: on one machine it said 0.7.0 with 1.1.0 installed. Now the upgrade writes the version it just installed into it. Nothing else in that file changes, and a record that can't be read is kept as it was.

A later `uv tool upgrade` might have followed the old version and gone back below the security floor. That was read from the record and not reproduced, because reproducing it means installing a package.

**Surface:** `6b489842a09d`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `README.md`. None changed: none of them describes this record.

## 2026-11-28: The upgrade check names which app holds each server, and probe.py reports Codex

When apps still need quitting, `upgrade.py --plan` used to print up to three command lines, cut off at 160 characters before the part that mattered. Now it names the app holding each of our servers, and where that app runs, for example "held by Claude Code (pid 80553, in Terminal), 2 processes". It finds the app by following each server's parent processes. When it can't name an app, it names the nearest program it found, or says the parent has exited.

`probe.py` has a new `codex` section: whether Codex is installed, the command to use for it (on a Mac with only the ChatGPT app, that app's own copy), and the marketplaces Codex lists. The setup skill reads it in Step 1 and in the upgrade's "Codex installed?" step. The install report keeps the names of other marketplaces and MCP servers out, and gives only how many there are. `--plan` finds Codex the same way, so a ChatGPT-only Mac no longer shows "not installed".

**Surface:** `6b489842a09d`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/install-report.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `README.md`. On Windows, Claude Desktop is told apart from Claude Code by its folder: `AnthropicClaude`, the one `harness_paths.py` already looks in, or a Store package under `WindowsApps\Claude_`. That second path is an assumption, and neither has been seen in a process list on a Windows machine.

## 2026-11-28: The upgrade hand-off tells you to save the commands first

Another practice run of the upgrade found three small gaps at the moment the agent hands you the command to run. Nothing changes in the software.

The agent gives you two lines, the upgrade command and the undo command, and then you quit the app the agent is running in. That takes the conversation off your screen. The agent now tells you to copy both lines first to somewhere you can still see, such as a note, and to paste only the upgrade command into Terminal, because a line pasted there runs. It also says how to quit Claude Code (`/exit` in each session, background ones included), and that the Terminal app can stay open. If the upgrade reports a failure and no maintainer is named for your setup, it now says where the output goes: into a new session with your agent.

**Surface:** `e4853119d086`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/START-HERE.md`, `README.md`.

## 2026-11-28: Places where two documents disagreed now agree

A reader who had written none of the documents read all of them and listed where two of them said different things, or where an agent couldn't follow the text. This entry fixes those. Nothing changes in what the tools do.

In the instructions for answering analytics questions: looking up a property now says to use the lookup tool first and the script only where there is no tool, matching the rest of the page. The script commands name the installed Python, because a Mac can have no plain `python` command. The agent looks for the project notebook in the folder it is working in, before any export exists. The notebook example shows a dated folder, as real ones are. Two instructions the server already gave are now in the skill too: say so when the several-URLs check could not be run, and past 2,500 rows ask you how to cut what is shown.

In the server's own guidance: the two kinds of news traffic in Search Console were described the wrong way round. `news` is the News tab in Search, and `googleNews` is news.google.com and its app. The note on timeouts now names the one call that is slow by design.

In the setup instructions: the Codex steps give the name that works first and put the removal of an old-named plugin before the add. The note on sign-in renewal no longer says a path is never created when Claude Code does have it. The ways to hand over the sign-in file match the other documents.

In the other documents: who runs the upgrade, which skills are copied into Claude Code, when dependencies are scanned, and who writes the install report now read the same everywhere. The README's description of the identity check includes tags. This changelog's introduction now says what its test covers and what it leaves to habit.

**Surface:** `c39fa88468f8`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `README.md` (changed), `data-noodler/README.md` (changed), `data-noodler/ARCHITECTURE.md` (changed), `data-noodler/START-HERE.md` (changed), `data-noodler/GOOGLE-CLOUD-SETUP.md` (changed), `CHANGELOG.md` (changed), `data-noodler/BUILD-YOUR-OWN.md`, `SECURITY.md`.

## 2026-11-28: The upgrade's read-only check says more about what it found

Three lines of `upgrade.py --plan` now say what they used to leave out. The upgrade itself does the same as before.

- **Codex.** The line no longer asks you to retire an old-named plugin when there isn't one. It asks only when Codex still lists the marketplace from before the rename, and if the list can't be read, it says so and gives the command to check by hand.
- **The Python the new venv is built from.** The line shows the full version, such as 3.14.10, and the version the old venv was built from. A different last number is normal: the new venv runs the same way.
- **Claude Desktop.** When the Mac has two Claude Desktop data folders, the line says which one was chosen over the other and why.

**Surface:** `3988b16b548a`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/BUILD-YOUR-OWN.md`, `README.md`. None changed: they describe these lines in general terms that still hold.

## 2026-11-28: Three gaps in the upgrade instructions are closed

A practice run of the upgrade showed three places where the setup instructions left an agent to guess. Nothing changes in the software.

When the upgrade's read-only check runs from inside an app, it always reports that apps still need to be quit, because the agent's own app counts. The instructions told the agent to stop on anything the check marked for fixing, which could stop it on that expected line. They now say that line is expected, that you clear it by quitting your apps before the run, and that the agent should carry on to handing you the command.

When you have no preference for where the new copy goes, the agent now suggests a `data-noodler` folder in your home folder. When the copy you used before held your maintainer's details and you can't remember where it is, the agent asks once, then carries on and tells you the install report will stay on your machine.

**Surface:** `3988b16b548a`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/START-HERE.md`, `README.md`.

## 2026-11-28: An upgrade starts by getting the newest package

To upgrade, point your agent at the Data Noodler repository and ask it to help you upgrade. It now gets the newest copy first, by updating the clone you already keep or making a new one, and follows the instructions that came with that copy. Before this, the instructions never said to do any of that, so an agent could upgrade from an old copy it found on your disk and report success.

The upgrade's read-only check now prints the version installed beside the version you're about to install, so you both see what will change. The same check now counts every running Data Noodler server. It used to miss Google's analytics server when an app started it through its shortcut, which could have let an upgrade begin while that app was still using it. The undo command makes the same check before it puts the old version back.

Smaller changes in the same instructions: a blank maintainer field no longer sends a machine that already has Data Noodler back to first-time setup. The agent gives you the undo command before you quit your apps, and tells you what to say when you come back. The Windows note about fresh installs now sits with the fresh-install steps. Two results the skill copier can print now have a description.

Also recorded here, because they merged before this changelog covered the skills: the install check lists entries registered under an older name of Data Noodler's server, which the upgrade removes, and the searches for the sign-in file look at most two folders deep.

**Surface:** `73c04afc4ee8`

**Docs checked:** `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/references/windows.md` (changed), `README.md` (changed), `data-noodler/START-HERE.md` (changed), `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/README.md`, `data-noodler/ARCHITECTURE.md`, `data-noodler/BUILD-YOUR-OWN.md`.

## 2026-11-28: A change to a skill now needs an entry here

Nothing changes in how Data Noodler behaves. From this entry on, the check behind this changelog also covers the two skills: the instructions an agent follows to answer analytics questions and to install Data Noodler, with their reference pages and scripts. A change to any file in either skill now needs an entry here, the same as a change to a tool. A wording fix that leaves the meaning alone needs one too, and one line is enough for it.

**Surface:** `6ae34dc09666`

**Docs checked:** `CHANGELOG.md` (changed), `README.md`, `data-noodler/ARCHITECTURE.md`.

## 2026-11-28: The agent checks for one page under several URLs

Before it reports by page, the agent now checks whether one page appears under several URLs: http beside https, with and without www, with and without a trailing slash, in different letter case, with a query string, or with a fragment. It shows you what it found, with the views or clicks those extra URLs carry, and asks how to treat each kind: merge, keep separate, or flag as something to fix on the site. When the extra URLs carry too little to change the answer, it says so and carries on. Your choice is recorded, so a rerun makes it again.

For Google Analytics, the agent is also told what each page field can show. The plain page path leaves out the hostname, so on a property that receives several sites it adds different sites' pages together. The agent checks the hostnames first and asks whether to break them out.

**Surface:** `64359ba33df6`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `README.md`, `SECURITY.md`, `data-noodler/README.md`, `data-noodler/START-HERE.md`, `data-noodler/ARCHITECTURE.md`.

## 2026-11-28: The agent keeps a notebook in your project

In Claude Code and Codex, the agent now keeps a notebook called `data-noodler-notebook.md` in the project folder, beside `_outputs/`. It writes short dated entries as the work happens: what you wanted to know, what it ran, what came back, hypotheses and whose they are, choices you made, and questions still open. Entries are added and never edited. A mistake is fixed by a new entry marked as a correction.

At the start of a later session in the same project, the agent reads the notebook and tells you in one line that it has. Your new question sets the direction. An earlier finding comes up only when it bears on what you're asking.

The notebook holds findings about your data. If the project is a git repository that doesn't ignore the file, the agent tells you that committing would publish it.

**Surface:** `55dff57e012b`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `README.md`, `SECURITY.md`, `data-noodler/README.md`, `data-noodler/START-HERE.md`, `data-noodler/ARCHITECTURE.md`, `data-noodler/BUILD-YOUR-OWN.md`.

## 2026-11-28: The agent does its arithmetic with a script

The agent is now told to compute with a script that reads the exported file. Plain Python is enough, and nothing gets installed without asking you first. The agent checks the script before it trusts the answer: the number of rows the script read has to match the export's receipt, and for a metric that counts events, such as page views, the script's total is compared with one figure fetched directly from Google. The script is saved in the same folder as the export and shown to you with the result. A small sum from two or three figures can still be done by hand, and the agent says when it did that. In a chat app whose code can't open files on your computer, the agent says what it couldn't compute.

Both skills also gained one sentence. When a skill and the software disagree about a fact, the agent follows the software and tells you what disagreed.

**Surface:** `55dff57e012b`

**Docs checked:** `data-noodler/skills/data-noodler/SKILL.md` (changed), `data-noodler/skills/data-noodler-setup/SKILL.md` (changed), `data-noodler/BUILD-YOUR-OWN.md` (changed), `README.md`, `SECURITY.md`, `data-noodler/README.md`, `data-noodler/START-HERE.md`, `data-noodler/ARCHITECTURE.md`.

## 2026-11-28: The changelog starts here

Nothing changes with this entry. It records the starting point: the tools, their options, the server's instructions and the installer's flags as they stood on the day the changelog began.

**Surface:** `dad42fe19a6f`

**Docs checked:** `README.md`, `SECURITY.md`, `data-noodler/README.md`, `data-noodler/START-HERE.md`, `data-noodler/GOOGLE-CLOUD-SETUP.md`, `data-noodler/ARCHITECTURE.md`, `data-noodler/BUILD-YOUR-OWN.md`, `data-noodler/skills/data-noodler-setup/SKILL.md`, `data-noodler/skills/data-noodler-setup/references/windows.md`, `data-noodler/skills/data-noodler-setup/references/troubleshooting.md`, `data-noodler/skills/data-noodler-setup/references/install-report.md`, `data-noodler/skills/data-noodler/SKILL.md`. None changed for this entry.
