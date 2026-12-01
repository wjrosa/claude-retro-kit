# claude-retro-kit

Two routines for people who use [Claude Code](https://code.claude.com) every day and want each week to cost less
than the last, plus the small pieces they lean on.

**Weekly retro.** Once a week per project, `digest.py` reads that project's Claude Code transcripts, often tens of MB
across 50-200 sessions, with no model call. It writes a 20-60 KB digest of the following:

- per session: prompts, tokens, tools, skills, agents, errors, repeated commands, files edited and the last reply;
- across sessions: commands repeated in 3+ sessions, error signatures seen twice, files churned in many sessions,
  and the costliest sessions;
- this week's commits, and the skills and memory store that already exist.

A Claude session then reads that digest with the `weekly-retro` skill and acts on it:

| Signal in the digest | Usually becomes |
|---|---|
| Same command pattern in ≥3 sessions | a script, or a step in an existing skill |
| You correcting Claude ("no", "again", "I said") | a feedback memory |
| An error signature in ≥2 sessions | a trap line in the skill that covers that work |
| A task done ≥2 times with no skill | a new skill |
| Logs or wide greps read on the main model | a pointer to the cheap agents below |

It builds the small, safe, reversible wins (memories, skill fixes, tiny tools) and only *proposes* anything touching
production. The report lands in `~/.claude/retro-kit/runs/`, and the next week starts by checking what the last
report proposed.

**Monthly token diet.** `audit.py` measures what every session loads: SKILL.md files over 10 KB, memory files over 20 KB,
CLAUDE.md files over 6 KB, user-level skills listed in projects that don't use them, and plugins never used in 90 days.
The `token-diet` skill then fans out agents that:

- split skills into a lean procedure plus `reference/` files;
- condense memories into current-state notes, with the history archived byte for byte;
- add `skillOverrides`.

Nothing is deleted. Every section moves verbatim, and headings are checked afterwards.

**Also included:**
- `memory-hygiene` (skill): how to write memories that stay correct and cheap at hundreds of files. Fix the file that
  contradicts you, put the trap in the description, cap each file at 10 KB with its history archived, and commit by
  explicit path.
- `log-reader` (Haiku), `bulk-search` and `mechanical-edit` (Sonnet) (agents): keep log reading, wide searches and
  mechanical edits off your main model.

Requires Python 3.8+ (standard library only). The scheduled runs use Windows Task Scheduler; the rest works everywhere.

## Install

As a Claude Code plugin:

```
/plugin marketplace add wjrosa/claude-retro-kit
/plugin install retro-kit@retro-kit
/retro-kit:setup
```

Or without plugins:

```powershell
irm https://raw.githubusercontent.com/wjrosa/claude-retro-kit/main/install.ps1 | iex      # Windows
```
```sh
curl -fsSL https://raw.githubusercontent.com/wjrosa/claude-retro-kit/main/install.sh | sh  # macOS / Linux
```

The installer copies the scripts to `~/.claude/retro-kit/`. Without the plugin, it also copies the skills to
`~/.claude/skills/` and the agents to `~/.claude/agents/`. If a skill or agent with the same name already exists and
differs, it is moved to `~/.claude/retro-kit/backups/` first. A backup left inside those folders would load as a
second skill.

On first install it also writes `~/.claude/retro-kit/projects.json` from the projects you used in the last 30 days.
Check it: one entry per project, and `slot` is when that project's retro runs. Add `--dry-run` to see everything
first. `settings.json` is never touched.

## Run

**By hand, anywhere:**

```sh
python ~/.claude/retro-kit/digest.py my-project      # writes runs/my-project-<date>.md, no model call
```

Then, in Claude Code opened in that project: `/weekly-retro my-project` (with the plugin: `/retro-kit:weekly-retro my-project`).
For the diet: `python ~/.claude/retro-kit/audit.py`, then `/token-diet` (`/retro-kit:token-diet`).

**Scheduled, on Windows:**

```powershell
& "$HOME\.claude\retro-kit\install-tasks.ps1" -DryRun    # see what it would register
& "$HOME\.claude\retro-kit\install-tasks.ps1"            # weekly retro per project + monthly token diet
```

Each run works out first, with no model call, whether there is anything to do. If there is, it opens one interactive
Claude Code tab in Windows Terminal, through [claude-wt-kit](https://github.com/wjrosa/claude-wt-kit)'s throttle when
that is installed, and only between 08:00 and 23:00. With no sessions in the week or a clean audit, no tab opens.
`-Remove` deletes the tasks.

**Scheduled, on macOS/Linux:** a cron line can run the digest and then a headless session, for example:

```
0 10 * * 1  cd ~/work/my-project && python3 ~/.claude/retro-kit/digest.py my-project && claude -p "/weekly-retro my-project"
```

A headless `claude -p` run can't ask you for permission to edit files, so pass the permission flags you're comfortable
with, or run it interactively.

## Configure

- `projects.json`, one entry per project:
  - `transcripts`: folder names under `~/.claude/projects` (the project path with `:\/` replaced by `-`)
  - `root`: scanned for git repos and `.claude/skills`
  - `memory`: the project's memory folder
  - `launcher`: optional `*claude.ps1` the scheduled session opens through
  - `slot`: weekday and time

  See `projects.example.json`.
- `token-diet.json` (optional):
  - `memory_stores`: extra memory folders to audit, on top of every `~/.claude/projects/*/memory`
  - `scoped_skills`: user-level skills that belong to certain projects only

  The audit flags every other project that still lists them. See `token-diet.example.json`.

## Cost

The digest and audit are plain Python with no model calls. The model cost is the retro and diet sessions themselves,
which run on your own account. A retro reads the digest, not the transcripts, and is told to stay under about 30 minutes
and a few hundred K tokens. The diet works in batches of at most 8 skills and 12 memories per month. Both use the
cheap agents for bulk reading.

## Uninstall

```sh
python ~/.claude/retro-kit/install.py --uninstall          # scripts, skills, agents, scheduled tasks
python ~/.claude/retro-kit/install.py --uninstall --purge  # ...and projects.json, runs/, backups/
```

Skills or agents you have edited since installing are kept, and the uninstaller lists them. Anything the install
replaced is in `~/.claude/retro-kit/backups/<timestamp>/`. Copy it back if you want your old version.

## License

MIT
