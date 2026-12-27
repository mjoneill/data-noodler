---
name: data-noodler-setup
description: Install, upgrade or repair Data Noodler (Google Analytics and Search Console tools) across local LLM harnesses — Claude Code, Claude Desktop, Codex TUI, and the ChatGPT desktop app. Use when the user wants to set up GA access, upgrade Data Noodler to a newer version, add GA to another app, says GA tools are missing or a connector is broken, or when analytics tools fail in a way that is not a simple credential expiry. Also use for first-time setup on a new machine.
---

# Installing GA access into local harnesses

Nothing here needs administrator privilege. Every path written is under the user's home directory. An MCP stdio server is a child process of the LLM application: "installing" it means a program on disk plus a config entry naming a command to launch.

## Before you start

Data Noodler needs macOS 12 (Monterey) or later, or Windows 11.

**Read `deployment.json` first** (in the package's `data-noodler/` folder, beside `START-HERE.md`). It names this deployment's maintainer and says where the OAuth client file comes from. If there is no `deployment.json`, ask whether someone gave the user this package; if someone did, get their `deployment.json` from that person first. If there is still none, or its `maintainer` is blank, and this machine has no install yet, nobody has set this package up for this user, whether just for themselves or for a team, organization or institution: stop, and follow `START-HERE.md`, which walks the user through that, before installing anything. On a machine that already has Data Noodler (`~/.config/data-noodler/config.json` exists, or `~/.config/ga-mcp/config.json` from before the rename), a blank `maintainer` or a missing `deployment.json` is normal, because a copy fresh from the public repository has none (git does not track it; the package ships `deployment.template.json`): carry on with the upgrade. Blank `maintainer_contact` and `install_reports_to` with a filled `maintainer` is a finished just-for-yourself setup: carry on.

Run the whole flow from Claude Code or Codex -- these instructions are for whichever agent is installing, and where a step applies to only one app (Claude Code skills, the Codex plugin) it says so. Claude Desktop's normal chat has no shell, so it cannot install anything -- but it is a valid *target*, and this session will configure it.

**The division of labor.** You read the machine and decide; tested code in `installer/` makes every change; `verify.py` decides "done". Run the code -- do not re-create its steps by hand, even when they look simple: the code's order, refusals and undo are the point, and an improvised version is a different install nobody can support afterwards. When the code's view of the machine is wrong, correct it with its flags (`--venv-python`, `--base-python`, `CLAUDE_USER_DATA_DIR`), and if no flag fits, stop and report rather than working around it.

**This skill can be older than the software it describes.** If the two disagree about a fact (a flag's name, a path, what a step prints), follow the software and tell the user what disagreed.

**Browser surfaces cannot be served.** ChatGPT and claude.ai in a browser execute tools on the vendor's servers and cannot reach a local process. Do not attempt it; say so plainly if asked. The ChatGPT desktop app is different: it runs on the app's local Codex runtime, so the Codex plugin serves it (confirmed October 2026). Older versions of the app had separate Chat and Work modes, and only Work could reach local tools; the two have since merged. If a user on an older version reports missing tools, have them update the app.

**On Windows, read [`references/windows.md`](references/windows.md) before Step 1 and keep it open.** The steps and their order are the same there; the differences each have a measured reason. In short: Python itself may be missing, and when you run inside the Claude app the user has to install it, not you; no `uv` (stock `python -m venv` instead); no launchers (the entry names the interpreter directly, and analytics-mcp runs as `python.exe -I -m analytics_mcp.server` because Defender can block the `.exe`); no `.ps1` (execution policy blocks unsigned scripts); and quitting the application before registering is a hard requirement rather than prudence.

**If you are running inside the Claude Desktop app** -- its Code tab, which is how Claude Code is usually used on Windows -- two things must be handed to the user rather than run by you:

- **Anything that runs a system installer**, such as the Python installer. The Desktop app is a packaged (MSIX) app on Windows, and an installer launched from inside it fails: measured in October 2026, the python.org installer exited 3 (MSI error 2203) because the container redirected the files the Windows Installer service needed. The same installer run by the user from an ordinary PowerShell window worked. Give them the command; do not retry it yourself.
- **Registering Claude Desktop** (Step 7). Desktop has to be fully quit for that, and quitting Desktop ends this session.

If you can't tell which you are running in, ask the user whether they started you from inside the Claude app or from a terminal window. Both branches above, and Step 7's, depend on the answer.

**Fresh install or upgrade.** It is an upgrade when this machine already has an install (`~/.config/data-noodler/config.json` exists, or `~/.config/ga-mcp/config.json` from before the rename) and the user wants the newer package installed. Step 1's probe confirms it: `config.exists` is true and `analytics_mcp.binary` is set. `upgrade.py --plan` shows the installed version beside this package's. An upgrade is Step 1, then Step 2's "On an upgrade" (`upgrade.py`, which replaces Steps 2 and 4-8 for an existing install), then Steps 9 and 10. Do Step 3 only where its own check shows the client file missing, and Step 5 only where Step 1 shows the credential missing or expired. Make both checks before the hand-off in Step 2, while you are still running. Never upgrade by copying the payload alone: that leaves the old libraries in place, which is how vulnerable versions survived earlier upgrades. Say at the start which one this is, because the report in Step 10 records it.

**On an upgrade, get the newest package first, and follow its copy of this skill.** The copy of this skill installed on the machine came with the version being replaced, so it is the older one. Before Step 1:

1. Get the newest package onto this machine. Its source is the repository the user pointed you at, `https://github.com/mjoneill/data-noodler` unless their maintainer gave them another. If `~/.config/data-noodler/install-record.json` exists, its `source` is the folder this install came from: ask whether that is still the copy they keep. Otherwise ask whether they already keep a clone of it. If they do, update that one: `git -C <repo> pull --ff-only`. If that refuses, read what it said. When it names `data-noodler/deployment.json` or the plugin's `plugin.json` as having local changes, those are the files a deployer fills in: for each named file, do the four steps listed under this item, in order. For any other refusal, stop and tell the user what it said. Otherwise clone it into a folder the user chooses, one that stays put (never a temporary folder): the steps after the upgrade run from it too. If they have no preference, suggest `data-noodler` in their home folder (`git clone <url> ~/data-noodler`, which makes that folder `<repo>`; in PowerShell `git clone <url> "$env:USERPROFILE\data-noodler"`, because PowerShell 5.1 hands git a literal `~`) and use it once they agree. If you cloned somewhere else just to read these instructions, that copy is a throwaway: from here on use the copy the user keeps or the folder they chose, cloning again there. In commands that put `<repo>` in quotes, write the folder's full path, because a `~` inside quotes does not expand. With no git, download the repository as a zip and unpack it.
   1. Copy the file to a folder outside the repo, and save the output of `git -C <repo> diff -- <file>` beside it: that output is exactly what the user changed.
   2. Check both copies are there. The next command discards the one in the repo.
   3. `git -C <repo> checkout -- <file>`, then pull again.
   4. Re-apply the changes the saved diff shows to the new file, and nothing else, so the new `version` and any new keys stay. If the pull removed `deployment.json` (git stopped tracking it in 0.9.29), copy the saved file back instead; from then on a pull never touches it. Tell the user what you did.
2. Use that copy and no other. Do not search the disk for a Data Noodler folder and upgrade from what you find: an old copy installs an old version with no error. A filled-in `deployment.json` names their maintainer and where install reports go. A clone they updated in item 1 already has theirs. For a new clone, ask once whether they still have the folder they installed from last time; if they do and its `deployment.json` is filled in, copy that file into the new copy. If they don't know, carry on without it, and tell them the install report will stay on this machine until `deployment.json` names where to send it.
3. Open `<repo>/data-noodler/skills/data-noodler-setup/SKILL.md` in that folder and follow it from here on, in place of the installed copy.

**On a fresh install, get the package the same way.** Ask where the copy should live (a `data-noodler` folder in their home folder is a good default; never a temporary folder), then `git clone https://github.com/mjoneill/data-noodler <folder>` (in PowerShell, name the folder as `"$env:USERPROFILE\data-noodler"`), or the address their maintainer gave them. With no git (`git --version` fails), the user downloads the repository as a zip from its GitHub page (**Code**, then **Download ZIP**) and unpacks it into that folder. A zip unpacks into a folder of its own inside the one chosen, so look for the folder that holds both `README.md` and the `data-noodler/` folder.

`<repo>` in this document is that folder: the one that holds `README.md` and the `data-noodler/` folder.

**Keep notes as you go.** Step 10 asks you to write an install report, and it is required. For every step, note who ran it (you or the user), what happened, and anything you did that this document did not tell you to do. Workarounds are the most valuable thing in that report: a workaround nobody reports is a fix nobody makes, and the next install hits the same wall.

Do not translate the `bash` in this document into PowerShell by eye. Every step whose command differs on Windows gives its PowerShell form, or names the page that has it (Step 2: `references/windows.md`). In PowerShell, a line that starts with a quoted path needs `& ` in front, or it is a parse error.

## Step 1: Check what already works

Run this first, before deciding anything (on Windows with no Python yet, after the paragraph below on getting one). It is read-only — it opens files and reports what it finds, and writes nothing anywhere:

```
python3 <repo>/data-noodler/installer/probe.py
```

Any Python 3 will do; this one only reads. Add `--json` for compact output.

**On Windows, use `python`.** Whether `python3` exists depends on how Python was installed: the classic python.org installer doesn't create it, the newer Python install manager does but [Python's own docs](https://docs.python.org/3/using/windows.html) say not to rely on it, and on a machine with no Python it may be the Microsoft Store placeholder, which prints nothing. `references/windows.md` has the rest.

**On Windows with no Python yet** -- `python` prints nothing, or opens the Microsoft Store -- do `references/windows.md`'s "First: a real Python" first: the user installs Python, outside the Claude app. Then run this step with the new interpreter's full path. For the per-user 3.12 install that page describes:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" "<repo>\data-noodler\installer\probe.py"
```

**On a Mac with no usable Python yet** -- `xcode-select -p` errors, so `/usr/bin/python3` is only a stub that offers to install Apple's developer tools (common on a ChatGPT-only Mac, measured October 2026) -- do Step 2 first: it installs uv, which brings its own Python. Then run this step with `"$(uv python find)"` in place of `python3`. You do not need Apple's developer tools for anything here.

It is one command with the same keys on every platform. On Windows the agent's shell is PowerShell, so a shell script here would be something to translate by eye, and a translation is an improvisation.

What to read in the output:

- `analytics_mcp.binary` — null means Step 2 has not run.
- `analytics_mcp.imports_ok` — **false is the dangerous one.** The program is there and the interpreter cannot import what it needs, which later presents as "the tools are missing" and gets misdiagnosed as credentials.
- `base_python` — the Python the servers' venv is built on (`home`), and who owns it (`kind`: `homebrew`, `uv` or `other`). **`at_risk` true** means Homebrew installed it only as another formula's dependency (`installed_on_request` false), so a later brew install, upgrade or clean-up can remove it and the servers stop starting. Tell the user. `brew tab --installed-on-request <formula>` marks it as wanted and changes nothing else; `brew install <formula>` marks it too but also upgrades it when outdated, replacing the Python the venv runs on, so don't offer that one. Run it only on their yes. `at_risk` null means unknown, not safe.
- `config.exists` and `config.error` — an error here means the file is present but unreadable; say so rather than regenerating it.
- `credential.days_remaining` — the credential expires weekly by design. If there is time left, **leave it alone** (see Step 5).
- `harnesses.*.ga_servers_registered` — what is already installed where.
- `harnesses.*.legacy_servers` lists entries registered under an older name for this package's server. They are ours: the install or upgrade removes them, so mention them to the user and leave the removal to it.
- `harnesses.*.other_servers` — MCP servers that are not ours. You are writing into a config someone else's tools also live in; mention it.
- `install_record.version` — the package version installed here, with `install_record.commit` and `install_record.recorded_at`. Null on an install from before the record (`install_record.exists` is false). `install_record.error` set means the file is there and unreadable: say so; `--plan` then shows the plugin's version. `install_record.source` is the folder it came from; it is under the user's home, so it never goes in a report.
- `codex.installed` — whether this machine has Codex. `codex.command` is the command to use for it, which on a Mac with only the ChatGPT app is that app's own copy (`codex.found_via` is `chatgpt_app`). `codex.marketplaces` is what Codex lists; null with `codex.marketplaces_error` set means the listing could not be read, so run `codex plugin marketplace list` yourself.

`installer/` is never copied to `~/.config/data-noodler/` — only `server/`, `bin/` and `marketplace/` are (see Step 6) — so this and Step 8 both run from the repo checkout. A path under `~/.config/data-noodler/` will never exist and would silently prove nothing.

If GA tools already work in this harness and the user is not asking for an upgrade, they probably want a *different* harness added. Skip to Step 7, unless this package is newer than what is installed or the installed version reads `unknown`: then upgrade first, because Step 7 copies the new payload, and a payload copied without the upgrade is what this document forbids above.

## Step 2: Put the program on disk

Only if `analytics-mcp` is absent. On an upgrade it is present: go to "On an upgrade" below. Check first:

```bash
ls ~/.local/bin/analytics-mcp 2>/dev/null || command -v analytics-mcp
```

On Windows the program lives in the venv `references/windows.md` creates, so check for that venv:

```powershell
Test-Path "$env:USERPROFILE\.config\data-noodler\venv\Scripts\python.exe"
```

If missing:

```bash
command -v uv || curl -LsSf https://astral.sh/uv/install.sh | sh

# The installer puts uv at ~/.local/bin and edits shell rc files only, which
# does nothing for the shell you are already in. Set PATH here or the next
# line fails with "command not found: uv". This also covers the analytics-mcp
# console script, which lands in the same directory.
export PATH="$HOME/.local/bin:$PATH"
command -v uv    # must print a path before continuing
uv --version     # must be 0.13.4 or later (eMudhra/emSign); see below
uv tool install analytics-mcp==1.1.0 --with google-auth-oauthlib -c "<repo>/data-noodler/installer/constraints.txt"
uv tool update-shell    # puts the tool dir on PATH permanently
```

`uv` finds a Python 3.10 or later for `analytics-mcp`: one already on the machine (Homebrew's, for example), or one it downloads if there is none. This matters: stock macOS ships Python 3.9.6, which is too old, so never build on the system Python.

**uv must be 0.13.4 or later** (Step 1's `uv.below_floor`). Older uv trusts the compromised eMudhra/emSign certificate keys and downloads packages itself. If it is older: `brew upgrade uv` for a Homebrew uv, otherwise `UV_SYSTEM_CERTS=true uv self update`.

`-c constraints.txt` pins every library underneath to a tested, scanned set. Without it `uv` takes whatever is newest that day, and the install keeps it until something refreshes it.

**Use `uv tool install`, never `pipx run analytics-mcp`**, even though some docs suggest it. `pipx run` fetches the newest version from PyPI on every launch, so the program that reads the user's credential would update itself without anyone choosing to.

**On Windows** none of the commands above apply to a fresh install. Follow `references/windows.md` instead: first check that a real Python exists (the `python.exe` in `WindowsApps` is a Store stub, not an interpreter), have the user install one from an ordinary PowerShell window if not, then create the venv with `python -m venv` and the pinned `constraints.txt`.

### On an upgrade: refresh the libraries too -- one command, which you supervise

**Copying a new payload never touches the libraries underneath.** That is how earlier installs were found still running PyJWT 2.13.0 (a critical advisory) and a certifi that trusted compromised certificate authorities, after "upgrades". So an upgrade replaces the whole venv, with `installer/upgrade.py`.

**Why that one part is a script.** The venv can only be swapped with every app that runs our servers fully quit -- and you run inside one of them. So it is a transaction the user runs alone, and it is kept to exactly that. Read `installer/upgrade.py` before you use it: the comment at its top says what it does, and that comment is the part to read. It renames the venv aside, builds a fresh one (pip by URL and sha256, then the pins), proves both servers from the new package, re-installs and registers, verifies the servers the way the apps start them plus each Claude config, and on any failure removes only what it built and puts the originals back. It never deletes anything that existed before it started.

**Before -- you:**

1. Step 1's `probe.py`. Note `dependencies.below_floor`: those are the libraries below a security floor, which the upgrade replaces. An empty one (`{}`) is no reason to skip the upgrade: it also brings new tools and newer instructions.
2. `upgrade.py --plan` (read-only, any Python 3: `python` on Windows, and `"$(uv python find)"` on a Mac where `xcode-select -p` errors). It prints what it found -- the venv, the base Python it will build from, the package, the Claude configs, whether Codex is installed, and whether anything is still running from the venv -- then READY, "READY once every app is quit", or NOT READY. It also prints the installed version beside this package's. Every change to the package moves that number (each changelog entry carries one), and the installed side is read from the install record. An install from before the record shows its plugin's version instead, marked "from its plugin": that number moved only when the plugin or the query skill changed, so there a match does not prove the package is the same. If the two match with that mark, tell the user that the package may still be newer, and ask whether they want the rebuild. Run from inside an app, the best result you can see is "READY once every app is quit", because the app you are running in counts. **Check it against the machine and probe's output.** The base Python row names the Python the new venv will be built from, with the version the old venv was built from beside it. It is often a different Python from the one you ran `--plan` with, or the one probe reports as `python.running`, and that is normal. A `python owner` row with a WARNING means the same as probe's `base_python.at_risk`: tell the user, and offer `brew tab --installed-on-request <formula>` (their call). It never blocks the upgrade. A `package place` row with a WARNING means the package is in a temporary folder: the steps after the upgrade and the next upgrade run from it. Tell the user, and move to a copy in a folder they keep before the hand-off. Re-run with `--base-python <path>` when the `base python` or `interpreter` row is a FIX (each says so), or when the user does not want the named Python used. A FIX on the `apps quit` row is expected when you run this from inside an app, and "READY once every app is quit" confirms it is the only one: the user clears it by quitting every app before the run, so carry on to the hand-off. The row names the apps holding a server at this moment. Give the user the full list in the run section all the same: an app opened again before the run holds one again. Any other FIX that a flag cannot fix: stop and report.

**The run -- the user, alone.** Hand them this, with the base Python from `--plan` and the real folder, for Terminal (macOS) or an ordinary PowerShell window (Windows; put `& ` in front and use backslashes). Say outright that it has to be pasted into that window, because it cannot run inside this session:

```
"<base python>" "<repo>/data-noodler/installer/upgrade.py"
```

Give them the recovery line at the same time, to keep. It undoes an upgrade that was stopped before it finished, or whose own undo could not finish; after a completed upgrade it changes nothing and says so. Quitting this app takes the conversation off their screen, so tell them to copy both lines first to somewhere they can still see, such as a note. They paste only the first line into Terminal or PowerShell, and keep the recovery line in case it is needed: a line pasted there runs. By the time they need it they will have quit every agent:

```
"<base python>" "<repo>/data-noodler/installer/upgrade.py" --recover
```

Before they quit, tell them what to do afterwards: reopen their apps, say in a new session that the Data Noodler upgrade finished, and paste everything it printed. The reopened session will not remember this one; the last line of that output tells it where the package is.

They fully quit Claude Desktop (from its icon by the clock on Windows, Cmd-Q on a Mac), every Claude Code session (`/exit` in each, this one and any running in the background included; the Terminal app itself can stay open), Codex and the ChatGPT app first. It checks again and refuses -- changing nothing -- if anything is still running, and the row it prints names what holds a server, which can be a Codex or Claude process another tool started. The row gives process ids, which the user cannot match to a window: tell them how many sessions it found and that `/exit` in each one is the way. For a holder another tool started, quit that tool. If the row then says "whose parent has exited", the process outlived it: the user ends it by its pid (Activity Monitor on a Mac, Task Manager on Windows), then runs the check again. "Upgrade complete" means every check passed. "UPGRADE FAILED" or "INTERRUPTED" followed by "Restored" means it already put everything back: send the output to the maintainer and stop. Where `deployment.json` names no maintainer, the user pastes the output into a new session. If the run was killed, the window closed, or it ends "MOST of it was put back", the user runs the `--recover` line (troubleshooting.md has the details). Do not finish or undo an upgrade by hand.

**After -- you, in a reopened app:**

First read `install_record.remaining` in probe.py's output: what remained when the upgrade finished, with its time in `as_of`. It is a snapshot taken when the upgrade finished. Check each item against the machine, then do it or tell the user it is already done.

1. `probe.py` again: `dependencies.below_floor` must be empty.
2. **Codex installed?** (`codex.installed` in probe.py's output; use `codex.command` wherever this item says `codex`.) If the home is still `~/.config/ga-mcp`, do item 4 below first. If the user agrees to the move there, skip this item: item 4 does Codex once, after the move. Otherwise: `codex plugin add data-noodler@data-noodler`. Codex caches plugins by version; without this it keeps the old plugin. If `codex.marketplaces` (or `codex plugin marketplace list`) still shows `ga-tools`, first run `codex plugin remove ga-analytics@ga-tools` and `codex plugin marketplace remove ga-tools`, then `codex plugin marketplace add <home>/marketplace`, so only Data Noodler remains. `<home>` is the folder probe.py's payload section names: `~/.config/data-noodler`, or `~/.config/ga-mcp` when the user declined the move.
3. **Claude Code used?** `<venv_python> <repo>/data-noodler/installer/copy_skills.py` (on Windows `& "<venv_python>" "<repo>\data-noodler\installer\copy_skills.py"`). It refreshes only skill folders this package installed (they carry a `.data-noodler-installed` marker). It prints one line per skill; read every line, whatever the exit code. Exit 0: done. Exit 2: a folder exists that this package did not put there (`not-ours-differs`) -- an earlier hand copy, or the maintainer's own master; tell the user, and only on a yes re-run with `--replace <name>`. Exit 1: a skill could not be installed (`blocked`: a file or broken link where the folder should be; `missing-source`: the payload is missing) -- say so, and do not report the skills as installed. Exit 1 wins over 2, so check the lines for a `not-ours-differs` decision too. Exit 2 can also come from a `legacy-not-ours` line: a folder under an old name of this package's skill that this package did not install. `--replace` does not act on it, so ask the user whether to remove that folder themselves. A `retired` line means an old-named folder this package had installed was moved to `retired-skills/` in the Data Noodler home. A `refreshed` line that says "moved out, no longer shipped" names files the new version dropped, now in `retired-skills/` too. Nothing was deleted either way.
4. **Home still `~/.config/ga-mcp`?** (probe.py's payload section names it.) It keeps working, so the move is an offer, never a requirement. Run `"<base python>" <repo>/data-noodler/installer/migrate_home.py` and show the user what it prints. It renames their Google sign-in files, so ask; only on a yes, with every app fully quit, re-run it with `--yes`. Then re-run install.py (re-registers every app at the new path), copy_skills.py, and for Codex `codex plugin marketplace remove data-noodler` + `codex plugin marketplace add ~/.config/data-noodler/marketplace` (in PowerShell, `"$env:USERPROFILE\.config\data-noodler\marketplace"` in place of the `~` path) + `codex plugin add data-noodler@data-noodler` (run item 2's two `ga-tools` remove commands before these if `codex plugin marketplace list` still shows `ga-tools`), then Step 8 (verify). `NOT MOVED: ...` means nothing changed: relay the reason. Undo: `migrate_home.py --undo`, then install.py again.
5. Step 9 (offer to remove the old venv and older backups), then Step 10.

## Step 3: Make sure the shared OAuth client file is present

This is the one prerequisite you cannot satisfy yourself, and the one most likely to be missing on a machine that is not the author's. Check before going further:

```bash
ls -l ~/.config/gcloud/data-noodler-client.json
```

On Windows:

```powershell
Test-Path "$env:USERPROFILE\.config\gcloud\data-noodler-client.json"
```

That is where a new install puts it. On a machine that already has an install, the path is `oauth_client_file` in `config.json`; check that one.

If it is there, say so and move to Step 4.

If it is not, **look for it where people actually save things** before asking. People download what they are sent wherever their browser puts it, so check the Downloads, Desktop and Documents folders, the folder the package was unzipped into, and the current working folder. Search each folder and up to two levels of subfolders beneath it. Look for `data-noodler-client.json` and browser renames of it, such as `data-noodler-client (1).json`. **Never print the file's contents.** To check that a candidate is the right kind of file, read only its top-level key (`"installed"`) and its `client_id`. A `client_secret_*.json` may belong to something else entirely, so ask the user before using one.

The search, the line that prints only the top-level keys and the `client_id`, and the check that the file sends the sign-in only to Google (`<python>` is the interpreter you ran Step 1 with):

```bash
find ~/Downloads ~/Desktop ~/Documents "<repo>" . -maxdepth 3 -name 'data-noodler-client*.json' 2>/dev/null
"<python>" -I -c "import json,sys; d=json.load(open(sys.argv[1])); print(list(d), (d.get('installed') or {}).get('client_id'))" "<candidate>"
"<python>" -I "<repo>/data-noodler/skills/data-noodler/scripts/client_file.py" "<candidate>"
```

**A file you found is not yet a file you trust.** Anyone who can put a file in those folders could leave one there, and a client file decides where the person's Google sign-in is sent. So before you copy a found file:

1. Run the check above. It prints `ok` only when the file is a Desktop-app client whose two sign-in addresses are Google's own. If it prints `REFUSED`, do not copy or use the file: tell the user what it said, and ask them for the file again from its maintainer.
2. Ask the user where the file came from, naming the folder you found it in and its `client_id`: "I found `data-noodler-client.json` in your Downloads, for client `<client_id>`. Did you save it there, from <the maintainer named in `deployment.json`>?" Copy it only when they say yes. If they don't recognise it, leave it where it is and ask for the file from its maintainer.

The consent step runs the same check again before it opens the browser, so a file that slips past this step is still refused there.

On Windows, both lines are in `references/windows.md`, "Step 3: finding the client file".

If you find it, and it passed the check and the user confirmed it, **copy** it into place (create `~/.config/gcloud` first; on Windows `New-Item -ItemType Directory -Force "$env:USERPROFILE\.config\gcloud"`) and tell the user where it came from. Copy, not move: the loose original is dealt with in Step 9, with the user's say-so, once you know the installed copy works. The copy itself is `cp "<found>" ~/.config/gcloud/data-noodler-client.json`, or on Windows `Copy-Item "<found>" "$env:USERPROFILE\.config\gcloud\data-noodler-client.json"`.

If it is nowhere, **stop and ask the user for it** -- do not try to generate, download or reconstruct one. If they have no maintainer to get it from (they are setting this up just for themselves, or for their own team, organization or institution), point them to `data-noodler/GOOGLE-CLOUD-SETUP.md`: they create their own client once, then come back to this step. It is deliberately not in the repo, and there is nowhere you can fetch it from.

What to tell them: `deployment.json` names the maintainer and says how the file is handed over -- directly, by password manager, a shared drive only the team can open, or in person, never over chat or a mailing list. Save it as `data-noodler-client.json` at `~/.config/gcloud/data-noodler-client.json` (`mkdir -p ~/.config/gcloud` first; on Windows the folder is `%USERPROFILE%\.config\gcloud`, made with `New-Item -ItemType Directory -Force "$env:USERPROFILE\.config\gcloud"`). `START-HERE.md` says what it is and why it is kept out of the package.

Tell them to ask, in the same message, to be added to the test-user list. It is the other thing only the maintainer can do, and without it Step 5 fails with `access_denied`, which reads like a local fault. Only the maintainer can fix it.

A correct file has a top-level `"installed"` key, not `"web"`, and `"redirect_uris": ["http://localhost"]`. It is a Desktop-app OAuth client, so it cannot hold a confidential secret (RFC 8252), but it still belongs outside any git repo and anywhere world-readable.

Checking this here rather than later is the whole point of the step. Step 4 writes an `oauth_client_file` key naming this path whether or not anything is at it, and the failure does not surface until consent in Step 5 -- by which point nothing on screen suggests a file was ever missing.

## Step 4: Generate this machine's config

Every step after this one reads its paths from `~/.config/data-noodler/config.json`, which is what makes them portable. **Nothing else in this flow creates that file.** On a machine that has had GA access before it is already there; on a machine that has not, it is missing, and without it Step 5 has no `adc_file` to check and Steps 5–7 have no `<venv_python>` to substitute — the flow would stall with nothing to put in the command.

```bash
# A Python 3 for the installer's stdlib-only scripts. /usr/bin/python3 is a
# stub on a Mac without Apple's command-line tools (`xcode-select -p` errors);
# then use the Python uv brought in Step 2.
PY3=/usr/bin/python3
xcode-select -p >/dev/null 2>&1 || PY3="$(uv python find)"
[ -x "$PY3" ] || echo "no usable Python 3: install uv first (Step 2), then re-run"
if [ -f ~/.config/data-noodler/config.json ]; then
  echo "config already present; leaving it alone"
else
  "$PY3" <repo>/data-noodler/installer/bootstrap_config.py
fi
```

On Windows, with `<python>` the interpreter you ran Step 1 with:

```powershell
if (Test-Path "$env:USERPROFILE\.config\data-noodler\config.json") { "config already present; leaving it alone" } else { & "<python>" "<repo>\data-noodler\installer\bootstrap_config.py" --venv-python "$env:USERPROFILE\.config\data-noodler\venv\Scripts\python.exe" }
```

`--venv-python` names the venv `references/windows.md` created, so nothing has to be found by search.

A plain system Python -- the same one Step 2 says not to run the server on -- is deliberate and correct here. `bootstrap_config.py` uses only the standard library, and its whole job is to go *find* the interpreter `analytics-mcp` runs under, by reading the console script's shebang: the one place that always names it, whether the install came from `uv` or from `pipx`, and the reason nothing later has to guess. It does not need to run inside that interpreter. (The launchers themselves no longer need Python to read the config: they use `plutil`, which every Mac has.)

It writes `oauth_client_file`, `adc_file`, `venv_python`, `properties_csv`, `analytics_mcp_bin` and `mint_script`. Read `venv_python` out of it afterwards: that is the `<venv_python>` every later step substitutes. On Windows: `(Get-Content "$env:USERPROFILE\.config\data-noodler\config.json" | ConvertFrom-Json).venv_python`.

It does **not** write a `quota_project` unless `--quota-project YOUR_PROJECT_ID` is passed explicitly — both GA APIs work with no quota project header, and defaulting to a project the installing user doesn't own would require them to hold IAM there just to make GA calls succeed. Only pass the flag if the user says they own a Cloud project and want usage billed/reported against it.

It **refuses to overwrite an existing `config.json`**, printing `already exists; left unchanged`. That is intentional — an existing config names a credential and a property snapshot someone is relying on. Pass `--force` (which writes a timestamped backup first) only if the user has said the existing config is wrong.

If it errors naming `analytics-mcp` and `uv tool install`, Step 2 did not finish — the program is not on `PATH` or at `~/.local/bin/analytics-mcp`. If it errors naming "interpreter", the console script it found is not a normal Python script (rare); reinstall with `uv` or `pipx`.

## Step 5: Credential

**Never re-mint a working credential.** Check first:

```bash
# Set PY3 again here: a new shell does not remember Step 4's.
PY3=/usr/bin/python3
xcode-select -p >/dev/null 2>&1 || PY3="$(uv python find)"
[ -x "$PY3" ] || echo "no usable Python 3: install uv first (Step 2), then re-run"
"$PY3" -c "
import json, os, time
# Any Python 3 will do; this reads stdlib json only.
cfg_path = os.path.expanduser('~/.config/data-noodler/config.json')
if not os.path.exists(cfg_path):
    print('no ~/.config/data-noodler/config.json -- Step 4 did not run or failed')
else:
    cfg = json.load(open(cfg_path))
    p = os.path.expanduser(cfg['adc_file'])
    print('missing' if not os.path.exists(p)
          else f'{7 - (time.time()-os.path.getmtime(p))/86400:.1f} days left')
"
```

On Windows, run Step 1's `probe.py` again instead and read `credential.exists` and `credential.days_remaining`: it reads the same `adc_file` from `config.json`.

Read `adc_file` out of `~/.config/data-noodler/config.json` rather than assuming its filename. That config is already the authority for `venv_python` elsewhere in this doc; treating the credential path as fixed instead would give a false "missing" on any machine where it is named differently, and route them straight into an unnecessary re-mint -- the outcome this step exists to prevent.

If a credential exists with time remaining, leave it alone. Re-running consent would replace a working setup for no reason. You can also check via the data-noodler server's `credential_status` tool if it is already registered somewhere — do not re-mint just because a different harness lacks the credential file; the file is shared across every harness.

If it is missing or expired, give the user this command to run themselves — it opens a browser and you cannot click through it for them:

```bash
"<venv_python from ~/.config/data-noodler/config.json>" <repo>/data-noodler/skills/data-noodler/scripts/mint_adc.py --force
```

On Windows, give this form instead. The user runs it in an ordinary PowerShell window, where a line starting with a quoted path is a parse error without the `& ` in front:

```powershell
& "<venv_python from config.json>" "<repo>\data-noodler\skills\data-noodler\scripts\mint_adc.py" --force
```

Run the copy in the repo checkout, because at this point in the flow the payload step has not run yet, so no copy exists under `~/.config/data-noodler/`. Once the payload is installed, the equivalent installed copy is `~/.config/data-noodler/marketplace/plugins/data-noodler/skills/data-noodler/scripts/mint_adc.py` — which is what `config.json`'s `mint_script` names and what `credential_status` hands the user for weekly renewal. Where Claude Code has the skill, `~/.claude/skills/data-noodler/scripts/mint_adc.py` is one more copy of the same script. Give the user the path `config.json` names: it exists on every install, with or without Claude Code.

Expect a "Google hasn't verified this app" warning: it is the OAuth client in Testing status. Tell the user to click **Continue** (on older versions of the screen, **Advanced** first). The consent screen lists **two** permissions: the script requests both `analytics.readonly` and `webmasters.readonly`, and prints what it actually got; confirm both appear before telling the user it worked. The 7-day expiry comes from Testing status, which is deliberate. Every seven days it will look exactly like a broken install, and the fix is renewal.

**Before sending anyone into consent, check they are on the project's test-user list.** Testing publishing status means Google refuses consent to any Google account the Cloud project has not listed as a test user, and returns `Error 403: access_denied` — which to the user is indistinguishable from a broken install. Having GA access to the properties does not help. Nothing you or they can run locally fixes it: the project's maintainer must add that Google account under **Google Auth Platform → Audience → Test users**, once, ever, per person. So if `access_denied` appears, say exactly that and who to ask — do not re-run consent, and do not start debugging the config. (For the project's own maintainer on their own machine, this is already done and will not come up.) The list caps at 100 test users.

## Step 6: Install the payload

```bash
"<venv_python>" <repo>/data-noodler/installer/install.py --payload-only
```

On Windows:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\install.py" --payload-only
```

Copies `server/`, `bin/` and `marketplace/` into `~/.config/data-noodler/`. Safe to re-run.

Then install the `data-noodler` skill for Claude Code, plus this setup skill so a later upgrade can be driven the same way. Step 8 checks the first one is there. (Codex gets its skill inside the plugin in Step 7; Claude Desktop chat has no skill mechanism.)

```bash
"<venv_python>" <repo>/data-noodler/installer/copy_skills.py
```

On Windows:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\copy_skills.py"
```

That installs both into `~/.claude/skills/` (on Windows `%USERPROFILE%\.claude\skills\`) with a `.data-noodler-installed` marker, so a later upgrade can refresh them. It never overwrites a skill folder it did not put there and never deletes anything. Read every line it prints: exit 2 (`not-ours-differs`) means such a folder exists and differs -- tell the user, and only on a yes re-run with `--replace <name>` (a `legacy-not-ours` line is handled as Step 2's "On an upgrade" describes); exit 1 means a skill could not be installed at all (`blocked` or `missing-source`) -- say so. Codex users can skip this; their skill comes with the plugin.

Never leave a backup copy of a skill inside `~/.claude/skills/`. Anything there is loaded as a live skill, and a backup competes with the real one.

## Step 7: Register each harness

**Claude Code and Claude Desktop:**

```bash
"<venv_python>" <repo>/data-noodler/installer/install.py --targets claude_code,claude_desktop
```

On Windows:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\install.py" --targets "claude_code,claude_desktop"
```

Inside Claude Desktop, register Claude Code only, and hand Desktop to the user as the next paragraph says:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\install.py" --targets claude_code
```

This resolves the *active* Claude Desktop data directory itself. Two can exist — `Claude/` and `Claude-3p/` — and a config written to the inactive one is ignored with no error at all: no error, no warning, the tools just never appear. `install.py` prints which path it chose — read that line and confirm it looks right; if it looks wrong, `CLAUDE_USER_DATA_DIR` overrides it.

Both Claude Desktop and ChatGPT.app persist their own settings into the same config files this step writes. If either application is running while registration happens, its later flush back to disk can silently drop the entries just written. The safe order is: **quit the application first, register, then reopen it** — and verify again after it reopens.

**If you are running inside Claude Desktop, register Claude Desktop by handing it to the user.** Quitting Desktop ends this session, so you cannot do it yourself. Register Claude Code yourself (`--targets claude_code`), then give the user a block to paste into an ordinary terminal (on Windows, PowerShell -- not this app), with the real paths filled in. `--config claude_desktop` makes `verify.py` find the Desktop config the same way `install.py` does, so the block needs no path for it. On Windows:

```powershell
# 1. Fully quit Claude Desktop: right-click its icon by the clock, then Quit.
#    Closing the window is not enough.
# 2. Then run:
& "<venv_python>" "<repo>\data-noodler\installer\install.py" --targets claude_desktop
& "<venv_python>" "<repo>\data-noodler\installer\verify.py" --config claude_desktop --require analytics-mcp=10 --require data-noodler=15
# 3. Reopen Claude Desktop, open its Code tab, start a new session there, and paste the note below and both outputs.
```

**The setup continues in a new session, which will not remember this one.** Quitting the app takes this conversation off the user's screen, so before they quit, have them copy the block above and this note to somewhere they can still see, such as a text file:

```
Data Noodler setup: Claude Desktop has just been registered. Continue from Step 8 of
<repo>\data-noodler\skills\data-noodler-setup\SKILL.md, and read the outputs below first.
Notes so far: <one line per step: what ran, who ran it, any workaround>
```

Fill in `<repo>` and the notes yourself before handing it over: the notes are what Step 10's install report is written from, and the next session has nothing else to go on. The next session has to be one that can run commands: Desktop's Code tab, or Claude Code in a terminal. Desktop's ordinary chat has no shell; it is where Step 8's test question is asked, and nothing else.

On macOS the same block runs in Terminal, after quitting Claude with Cmd-Q. `verify.py` exiting 0 is what tells you it worked. Ask for the output. Do not take "it worked" on trust.

**On Windows, the analytics-mcp entry runs `<venv>\Scripts\python.exe -I -m analytics_mcp.server`, not `analytics-mcp.exe`.** That is deliberate. Do not "fix" it back: Defender's Attack Surface Reduction rule blocks the pip-generated `.exe` on managed machines (see `references/troubleshooting.md`, "Access is denied on Windows").

**Codex TUI and the ChatGPT desktop app** — one install serves both, because the ChatGPT app runs its own codex runtime sharing `~/.codex`:

**On Windows, Codex gets its servers directly.** The plugin starts its servers through `/bin/sh`, which native Windows doesn't have, so on Windows the install gives the installed plugin an empty server list and the plugin carries only the skill. Add the servers with the commands the installer prints for this machine, with its full paths:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\install.py" --codex-commands
```

Run each `codex mcp add` line it prints, then `codex mcp list`, and ask one GA question in Codex (`verify.py` reads Claude's configs only). Then add the plugin as below for the skill. If this machine already had the plugin from an earlier version, Codex keeps that copy's servers until the plugin is refreshed ("After" item 2). This hasn't been tried on a Windows machine yet: record in the install report what you ran and what happened.


**No `codex` command?** On a Mac with only the ChatGPT app (no separate Codex install), `codex` may not be on the PATH. The app carries its own copy, which reads the same `~/.codex` settings (checked October 2026: it lists the same plugins and marketplaces). Use it in place of `codex` in the commands below: `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex`.

**Installed before the product had one name?** Check first: if `codex plugin marketplace list` shows a marketplace called `ga-tools`, Codex still has the old plugin under the old name. Remove both before adding, so Codex shows only Data Noodler:

```bash
codex plugin remove ga-analytics@ga-tools
codex plugin marketplace remove ga-tools
```

With no old one left, add the marketplace and the plugin:

```bash
codex plugin marketplace add ~/.config/data-noodler/marketplace
codex plugin add data-noodler@data-noodler
```

On Windows a program is not given `~` expanded, so name the folder as `"$env:USERPROFILE\.config\data-noodler\marketplace"`.

Use the marketplace-qualified name `data-noodler@data-noodler` as written. Codex rejects the bare `data-noodler` once the marketplace is registered more than once, or ambiguously named.

Let the codex CLI write `~/.codex/config.toml`. **Never edit that file directly** — it holds trust levels for every project the user has opened, plus live plugin state.

## Step 8: Verify before claiming success

```bash
"<venv_python>" <repo>/data-noodler/installer/verify.py --config ~/.claude.json \
    --require analytics-mcp=10 --require data-noodler=15 \
    --require-skill data-noodler
"<venv_python>" <repo>/data-noodler/installer/verify.py --config claude_desktop \
    --require analytics-mcp=10 --require data-noodler=15
```

On Windows, one line each. PowerShell does not continue a line with `\` and does not expand `~` for a program's arguments:

```powershell
& "<venv_python>" "<repo>\data-noodler\installer\verify.py" --config "$env:USERPROFILE\.claude.json" --require analytics-mcp=10 --require data-noodler=15 --require-skill data-noodler
& "<venv_python>" "<repo>\data-noodler\installer\verify.py" --config claude_desktop --require analytics-mcp=10 --require data-noodler=15
```

`--config claude_desktop` (and `claude_code`) reads the config `install.py` registered in, and prints which file that is; a path works too.

**Use `--require`, and treat the exit code as the answer.** Without it success is a sentence you have to read and agree with, and you are the least impartial reader of your own output there is. With it, done is exit 0 and nothing else.

A server that starts but serves the wrong number of tools is reported as UNMET rather than OK. That case means the payload on disk is not the expected one. Renewing the credential won't help.

A `FAIL` with `[WinError 5] Access is denied` comes with a `why:` line. The cause is Microsoft Defender. Follow `references/troubleshooting.md`, "Access is denied on Windows".

This proves the entry is launchable. It cannot prove the tools appear in an app's UI, so finish by telling the user to **restart each application** and ask one GA question. Restart is not optional: a running client holds its old config and its old child server processes — quitting the app fully and reopening it is required. Closing its window leaves it running.

## Step 9: Clean up, with the user's say-so

Nothing in this step is removed by a script, and nothing is removed by you without asking. For each item you find, tell the user what it is, why it is no longer needed, and ask whether to remove it. Remove it only on a yes. If you are unsure whether something is safe to remove, say so and leave it.

**Loose copies of the OAuth client file.** Once consent has worked, look again in the places Step 3 searched, with the same limit of two levels of subfolders, for copies other than `~/.config/gcloud/data-noodler-client.json`. A large folder can take minutes to search, so you may run the search in the background while you continue with the rest of this step. Identify them by `client_id` only; never print the contents. Tell the user where each one is and why it should not stay there: Downloads, Documents and Desktop are often synced (OneDrive, iCloud) or shared. Offer to delete each one.

**Leftovers from an earlier install** (upgrades). The paths below are written for `~/.config/data-noodler`; on an install that kept `~/.config/ga-mcp`, look in that folder. Look for:

- **Helper scripts a previous install created** to work around a problem that this package now fixes. The known case is `fix_asr_entry.py`, written by an earlier install to switch the analytics-mcp entry to `python -m` after each re-install. `install.py` now writes that entry itself, so the helper is redundant. Read anything unfamiliar before describing it, and describe what it actually does.
- **Hand-edited entries.** Step 7 rewrote our two entries, but compare `verify.py`'s output with what you expect. Any other `mcpServers` entry belongs to the user, so leave it alone, and do not offer to remove it.
- **`retired-skills/`** in the Data Noodler home: old-named skill folders, and files the skills no longer ship, that `copy_skills.py` moved aside. Offer to delete them once the new skills work.
- **Old unzipped package folders**, for example an earlier `data-noodler-src`. Check what is in one before calling it old.
- **The previous venv** `upgrade.py` left, at the path it printed: `~/.config/data-noodler/<venv name>.old-<stamp>` (beside the venv only if that is on another disk). Installs upgraded before 2026-10-26 may also have one beside the venv, e.g. in pipx's `venvs` folder. Nothing uses it once the upgrade verified; it is only the undo. Offer to delete it -- after the user has used the upgraded tools once is a sensible time.
- **Older payload copies** (`~/.config/data-noodler/{server,bin,marketplace}.ga-old-<stamp>`, and `companion.ga-old-<stamp>` (the server folder's old name)). `install.py` keeps one per run and never removes them. Offer to delete all but the newest. Likewise any `*.failed-<stamp>` folder a rolled-back upgrade had to move aside. `upgrade.py --plan` (its `old copies` row) and the upgrade's closing message give how many earlier copies there are, their size and where they are, the previous venvs included: tell the user both numbers when you make the offer.

Leave these alone:

- `venv\Scripts\analytics-mcp.exe` and anything else inside the venv. It belongs to the pip package, is harmless when nothing runs it, and pip recreates it on the next install.
- `*.ga-backup-*` files beside the configs. They are this installer's own backups, and they are the only undo there is. You may tell the user they exist and roughly how many; any clean-up is the user's call, made by them.

Record what you found and what the user chose in the Step 10 report.

## Step 10: Write the install report

**Required, on fresh installs and upgrades alike.** Without it, anything that went wrong or needed a workaround on this machine never reaches the person who can fix it.

Use the template in [`references/install-report.md`](references/install-report.md), and save it as `~/.config/data-noodler/install-reports/<YYYY-MM-DD>-<fresh|upgrade>.md` (create the folder; on Windows `%USERPROFILE%\.config\data-noodler\install-reports\`). Then:

1. Show the user the report, or a short summary of it, and the path.
2. Ask them to send the file to the maintainer, the way `deployment.json`'s `install_reports_to` says. It contains no credentials, which is why it is safe to send that way. **If `install_reports_to` is blank** (set up just for themselves), there is no one to send it to: keep the report where it was saved, as their own record, and skip sending.
3. **Either way, mention once that Data Noodler itself welcomes install reports**: as a GitHub issue on the public `data-noodler` repository (its README links the issues page), or by email to `mjoneill+noodlerfeedback@gmail.com` for anyone without a GitHub account. It is the user's choice. Never send it yourself, and don't ask twice.

Write what actually happened, not what should have happened. If you deviated from this document, that deviation is a finding: name it, along with why you did it.

## What the user gets per surface

| Surface | GA tools | Skill |
|---|---|---|
| Claude Code | yes | yes |
| Claude Desktop, normal chat | yes | via `reporting_guide` and tool descriptions |
| Codex TUI | yes | yes, from the plugin |
| ChatGPT desktop app | yes (confirmed October 2026) | yes, from the plugin |
| ChatGPT or claude.ai in a browser | **no** -- hosted; see below | -- |

In Claude Desktop chat there is no shell, so `lookup_property`, `credential_status` and `refresh_property_snapshot` are the only route to that capability. That is what the data-noodler server is for.

A local install does not serve ChatGPT or claude.ai in a browser. Those run tools on the vendor's servers and cannot reach anything on this machine. That is a hard boundary, and no configuration or retrying closes it. For ChatGPT on the web, OpenAI documents two ways to reach a custom MCP server: give the server a public HTTPS address, or run OpenAI's Secure MCP Tunnel from inside your network ([OpenAI help, "Developer mode and full MCP connectors"](https://help.openai.com/en/articles/12584461-developer-mode-and-full-mcp-connectors-in-chatgpt), checked November 2026). Full MCP access there is for Business, Enterprise and Edu workspaces. This package provides neither route.

**Where exports land.** Nothing goes to Downloads: the server writes each file straight to disk, and the receipt names the full path. When the app is working in a folder, exports go to that project's `_outputs/` folder, in a dated subfolder per session (`<project>/_outputs/<YYYY-MM-DD>-<topic>/`). That covers Claude Code and Codex, and the ChatGPT desktop app too: it runs each conversation in its own folder under `~/Documents/Codex/<date>/<topic>/`, which counts as the project (measured October 2026). Only when there is no project, as in Claude Desktop chat, do exports fall back to the sessions folder: `~/Documents/analyst-sessions/`, again in dated subfolders, unless `sessions_root` in `~/.config/data-noodler/config.json` names another. A user who wants everything in one place asks for `save_to: sessions`.

## What comes next

Nothing further for installation: Step 4 generates the config, so this skill covers the whole path on a machine where nothing was set up before.

This is the only install procedure. A person who would rather not run an agent can follow these same steps themselves, in order: every command here can be copy-pasted into a terminal.

## When something fails

Read [`references/troubleshooting.md`](references/troubleshooting.md). Match the error text before assuming it is credentials — that is the most documented failure and therefore the default wrong guess.
