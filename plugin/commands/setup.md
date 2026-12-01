---
description: Install or update the claude-retro-kit scripts into ~/.claude/retro-kit and generate projects.json from your recent projects
argument-hint: "[--dry-run | --uninstall [--purge]]"
---

Set up claude-retro-kit for this user.

1. Find a Python 3.8+ interpreter: try `python3 --version`, then `python --version`, then (Windows) `py -3 --version`.
   Use the first that prints 3.8 or newer. If none, tell the user to install Python 3 and stop.
2. Run, passing the user's arguments through:
   `<python> "${CLAUDE_PLUGIN_ROOT}/scripts/install.py" --no-skills --no-agents $ARGUMENTS`
   (`--no-skills --no-agents` because this plugin already provides the skills and agents.)
3. Show what it printed, especially the generated `~/.claude/retro-kit/projects.json`. Ask the user whether
   that project list is right, and edit the file if they want changes.
4. On Windows, offer to schedule the runs: first
   `powershell -ExecutionPolicy Bypass -File "$HOME/.claude/retro-kit/install-tasks.ps1" -DryRun`, then without
   `-DryRun` once they agree. Scheduled runs start interactive Claude sessions on the user's account, so ask
   before registering them. Elsewhere, point them at the README's manual / cron instructions.

Do not edit ~/.claude/settings.json.
