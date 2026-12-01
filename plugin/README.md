# retro-kit (plugin)

Tools for people who run Claude Code every day and want each week to cost less than the last.

- **weekly-retro** (skill): `digest.py` boils a project's last 7 days of transcripts (often tens of MB) into a
  compact digest. The skill reads it and turns repeated commands, corrections and recurring errors into new
  tools, memories and skill fixes. It builds the small, safe wins and lists the rest.
- **token-diet** (skill): `audit.py` measures what every session loads: SKILL.md files over 10 KB, memory files over
  20 KB, CLAUDE.md files over 6 KB, and skills listed in projects that don't use them. The skill splits and condenses
  them without deleting anything.
- **memory-hygiene** (skill): rules for memories that stay correct and cheap at hundreds of files.
- **log-reader**, **bulk-search**, **mechanical-edit** (agents): keep log reading, wide searches and mechanical edits
  off your main model.

Install:

```
/plugin marketplace add wjrosa/claude-retro-kit
/plugin install retro-kit@retro-kit
```

Then run `/retro-kit:setup` once. It installs the scripts to `~/.claude/retro-kit/` and generates
`projects.json` from the projects you used in the last 30 days. On Windows it can then schedule the weekly retros
and the monthly diet. Requires Python 3.8+. Full documentation is in the repository README.
