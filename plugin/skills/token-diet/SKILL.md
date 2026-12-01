---
name: token-diet
description: Monthly token-cost pass over every project on this machine - split SKILL.md files over 10 KB into a lean procedure plus reference/ side files, condense the largest memory files into current-state notes with the history archived, slim CLAUDE.md files over 6 KB, and switch project-specific skills off in the projects they don't belong to. Use when the "Token diet" scheduled task opens a session with "/token-diet monthly run", or when asked to "cut token usage", "make the skills/memories smaller", "run the token diet".
---

# Token diet

Everything a session loads costs tokens on every run: SKILL.md on each invocation, CLAUDE.md on
every turn, memory files every time they are recalled, and skill descriptions in every session's skill list.

| what | limit | fix |
|---|---|---|
| SKILL.md | ≤ 10 KB (aim for 6-9) | move sections verbatim into `reference/`, keep the normal-run procedure |
| memory file | ≤ 10 KB cap; this pass condenses files > 20 KB | ≤ 8 KB current-state file, original byte-for-byte in `archive/` |
| CLAUDE.md | ≤ 6 KB | move sections verbatim into `docs/claude/*.md` |
| skill list | project-specific skills off elsewhere | `skillOverrides` in the project's `.claude/settings*.json` |

## Procedure

1. **Audit** (free): `python ~/.claude/retro-kit/audit.py` lists everything over
   the limits. `--json` gives machine output. If nothing is actionable, report "clean" and stop.
2. **Budget per run** (keeps a monthly run under about 1.5M tokens): at most **8 skills** (largest first)
   and **12 memory files** (largest first, 3 per agent). Leave the rest for next month.
3. **Skip anything a peer is editing**: if `git status --short -- <path>` is dirty, check the mtime;
   edited < 2 days ago → skip it this month.
4. **Fan out** one background agent per skill, per 3 memories and per CLAUDE.md, each told to follow
   `reference/split-skill.md` or `reference/condense-memory.md` with a `<SCRATCH>` folder =
   this session's scratchpad + `\token-diet`. Memory agents run on your strongest model (condensing is
   judgement). Splits are mechanical and fine on a cheaper one. CLAUDE.md follows the split rules,
   target ≤ 6 KB, side files in `docs/claude/`.
5. **Skill overrides** (do inline): for each project the audit lists, add `"skillOverrides"`
   with each listed skill set to `"off"`. Prefer `settings.local.json`; if it is untracked, add it to
   `.git/info/exclude`; if tracked, commit it. Scopes are defined in `~/.claude/retro-kit/token-diet.json`
   (format in `token-diet.example.json` next to it).
6. **Verify and commit** each repo: see `reference/commit-and-land.md` (backup check,
   heading check, explicit-path commit, private-index landing when the push is rejected).
7. **Report** in ≤ 12 lines: what shrank (before → after), what was skipped and why, any conflicts an
   agent flagged as "(unverified which is current)" or user rules it was unsure about, and total
   subagent tokens.

## ⛔ Traps
- ⛔ Never delete text: splits move sections verbatim, and condensed memories keep the original in `archive/`.
- ⛔ Never edit a skill's `name:`/`description:` frontmatter.
- ⛔ Never `git add -A`, and never `pull --rebase` in a checkout other sessions share.
- ⛔ A memory's USER rules ("the user said…") stay even when later entries contradict them. Flag them, don't drop them.
- ⚠️ Skills synced from an upstream repo may get their split undone by the next sync. Skip them or split upstream.

## Reference: open only when needed
- `reference/split-skill.md`: the brief every skill/CLAUDE.md agent follows.
- `reference/condense-memory.md`: the brief every memory agent follows.
- `reference/commit-and-land.md`: step 6, plus shell traps (MSYS paths, CR counting, heredoc backslashes).
- `~/.claude/retro-kit/diet-auto.ps1` / `install-tasks.ps1 -Diet`: the monthly Windows scheduled task that runs the
  audit and opens this session only when something is over the limits.
