# Package contents

[Data Noodler](../README.md) › Package contents

Welcome to the data-noodler folder.  Look around. Isn't it snazzy? 

## What's in here

| | |
|---|---|
| `analytics-mcp` | Google's own GA4 server, installed from PyPI at a pinned version. 10 tools. Its optional write tools are never enabled. |
| `server/` | A second server built here. 15 tools: property lookup, credential status, a reporting guide, exports to CSV, and Search Console. |
| `installer/` | Scripts the agent runs: probe the machine, write its config, register the apps, verify. One more, `upgrade.py`, the user runs alone; it rolls back on failure. |
| `skills/` | The instructions an agent follows: `data-noodler-setup` to install, and [`data-noodler`](skills/data-noodler/SKILL.md) to answer questions about your data. |
| `marketplace/` | The Codex plugin, which packages both servers for Codex and the ChatGPT desktop app. The install adds the `data-noodler` skill to it. |
| `tests/` | The test suite. Run it with the interpreter `analytics-mcp` is installed under. |

[`ARCHITECTURE.md`](ARCHITECTURE.md) explains why it's shaped this way.

## Setting up, installing, or upgrading Data Noodler?

Open this folder in Claude Code or Codex and tell your agent:

> Read START-HERE.md and help me set this up.

To install by hand instead, follow the same steps the agent does: [`skills/data-noodler-setup/SKILL.md`](skills/data-noodler-setup/SKILL.md).
