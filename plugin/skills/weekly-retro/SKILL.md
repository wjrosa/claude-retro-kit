---
name: weekly-retro
description: Weekly retrospective for one project - read a digest of the past 7 days of Claude Code sessions and decide whether new or updated MEMORIES, SKILLS or TOOLS would make similar work easier, faster and cheaper next time, then make the clear wins and list the rest. Use when a "Weekly retro - <key>" scheduled task opens a session with "/weekly-retro <project> <digest>" (or the plugin form /retro-kit:weekly-retro), or when asked to "review last week's work", "what should we turn into a skill/tool", "run the weekly retro".
---

# Weekly retro

One session per project per week. On Windows the Task Scheduler task `Weekly retro - <key>`
(`retro-auto.ps1 -Project <key>`) opens it in the project's folder, through its launcher if it has one; it can
also be run by hand. Args: `<project> [digest path]`. Everything lives in `~/.claude/retro-kit/` (`KIT` below):
project keys and paths are in `KIT/projects.json`.

## 0. Get the digest (do NOT read raw transcripts)
If no digest path was given, run `python -I ~/.claude/retro-kit/digest.py <project>`.
The digest (`KIT/runs/<project>-<date>.md`) covers only this window. Per session it has: the title, the user's
prompts, tokens, tools, skills, agents, errors, commands repeated within the session, files edited and the
last reply. Across sessions it has: repeats, the costliest sessions, commits per repo, the skill inventory
and the memory store path. Read it in parts if it is over ~60 KB.
Open a raw transcript only to settle one specific question, and hand that to a cheap reader agent (e.g.
`log-reader`) with `~/.claude/projects/<dir>/<session-id>.jsonl` and what to look for. Never read whole
transcripts on the main model. That is the expensive mistake this skill exists to prevent.

Read the newest previous report (`KIT/runs/<project>-*-report.md`) first. Don't propose again what it
already proposed. Check whether its proposals were done; if the same friction is still there, raise it again.

## 1. Look for these signals
| Signal in the digest | Usually becomes |
|---|---|
| The same command/script pattern in ≥3 sessions, or ≥5× in one | a **tool** (a script with args), or a step in an existing skill |
| The user correcting or redirecting ("no", "again", "I said", "why did you", a question asked twice) | a **feedback memory** (rule + Why + How to apply) |
| An error signature in ≥2 sessions | a **trap** line in the skill that covers that work, or a memory |
| A kind of task done ≥2 times with no skill invoked | a **new skill**, or a trigger fix if a skill exists and was not picked |
| A skill was invoked but the session still struggled (many errors, long, re-discovery) | a **skill update** (the missing step or trap) |
| A costly session (top of the cost list) | ask why: exploration a memory would have skipped? logs read on the main model? |
| Logs, wide searches or mechanical edits done on the main model | point them at the cheap agents (`log-reader`, `bulk-search`, `mechanical-edit`) |
| The same file edited in many sessions | a missing doc/memory about that file, or churn worth flagging |
| A fact found the hard way (in the last replies) that isn't in memory | a **reference/project memory** |

A session marked "⚠ ran mostly in <other folder>" is another project's work that only STARTED here (a
resumed session keeps its first project dir). It is left out of the totals and the cost list. Don't act on it
here; at most propose handing that kind of work to its own project.

Before proposing anything, grep the memory store and the skill inventory. Updating the file that
already covers it beats adding a new one. Most weeks should end with a few edits, not a pile of new files.

## 2. Act: build the clear wins, list the rest
**Do now** (each one small, clearly right and reversible):
- memories, in this project's store and house style (follow the `memory-hygiene` skill that ships with this kit);
- edits to existing skills: a missing trap, step, trigger phrase or path. Keep each SKILL.md under 10 KB (`token-diet`);
- a small tool (under about an hour, read-only or local-only) beside the skill that will call it, with the skill updated to use it;
- a new skill only when the procedure has been done ≥2 times and is stable. Use the frontmatter `description` to say when to use it.

**Propose only** (add to the report, don't build): anything that touches production, deploys, releases,
payments, customers or databases; new MCP servers; anything over about an hour; anything you are not sure the user wants.

Commit per the project's own rules, by explicit path. The retro changes only memories, skills and tools, never product code.

## 3. Report
Write `KIT/runs/<project>-<date>-report.md`:
1. **Done**: each change, with its file path and one line on the friction it removes (cite session ids).
2. **Proposed**: each item with its evidence (sessions, counts), the expected saving and the size of the work.
3. **Watching**: patterns seen once, to check next week.
Then reply in the tab with the same thing in ≤10 lines. If nothing earned a change, say so in one line. That is a valid result.

## Budget
Aim for under about 30 minutes and a few hundred K tokens. The point is to make next week cheaper, so the retro
must not cost more than it saves. Stop digging once the top signals are handled.

## Files (in `~/.claude/retro-kit/`)
- `projects.json`: per project: transcript dirs, root, memory store, optional launcher, task slot. The installer
  generates it from your recent projects. Add a project here, then re-run `install-tasks.ps1`.
- `digest.py <project> [--days 7]`: exit 0 = no sessions (no tab opened), 10 = digest written.
- `retro-auto.ps1 -Project <key> [-DryRun]`: what the task runs. Writes the digest, then opens the session (08-23 h by default). Log: `retro-auto.log`.
- `install-tasks.ps1 [-Retro] [-DryRun] [-Remove]`: (re)registers one weekly task per project in `projects.json`.
