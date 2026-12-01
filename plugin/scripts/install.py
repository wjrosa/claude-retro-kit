#!/usr/bin/env python3
"""Install / uninstall claude-retro-kit. Python 3.8+, standard library only.

    python install.py                 scripts -> ~/.claude/retro-kit, skills -> ~/.claude/skills,
                                      agents -> ~/.claude/agents, and a projects.json generated from
                                      the projects you used in the last 30 days (only if none exists)
    python install.py --no-skills --no-agents   (the plugin provides those itself)
    python install.py --dry-run       show what would happen
    python install.py --uninstall     remove the scripts, skills, agents and (Windows) scheduled tasks;
                                      keeps projects.json, runs/ and backups/ unless --purge

A skill or agent that already exists with different content is moved to ~/.claude/retro-kit/backups/
first: a backup left inside ~/.claude/skills or ~/.claude/agents would load as a second skill/agent.
Scheduled tasks are separate (Windows): run install-tasks.ps1 from ~/.claude/retro-kit.
"""
import argparse
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CLAUDE = HOME / ".claude"
KIT = Path(os.environ.get("RETRO_KIT_HOME") or CLAUDE / "retro-kit")
SRC = Path(__file__).resolve().parent
PLUGIN = SRC.parent
SCRIPTS = ["digest.py", "audit.py", "install.py", "retro-auto.ps1", "diet-auto.ps1", "install-tasks.ps1",
           "projects.example.json", "token-diet.example.json"]
SKILLS = ["weekly-retro", "token-diet", "memory-hygiene"]
AGENTS = ["log-reader.md", "bulk-search.md", "mechanical-edit.md"]
STAMP = time.strftime("%Y%m%d-%H%M%S")
# Run from the installed copy (~/.claude/retro-kit/install.py), the shipped skills/agents come from the
# pristine copy kept there, never from ~/.claude itself (that would compare a skill with itself).
FROM_KIT = SRC.resolve() == KIT.resolve()
ORIG = KIT / "pristine" if FROM_KIT else PLUGIN


def say(dry, msg):
    print(("[dry-run] " if dry else "") + msg)


def same_tree(a, b):
    if a.is_file():
        return b.is_file() and filecmp.cmp(a, b, shallow=False)
    if not b.is_dir():
        return False
    cmp = filecmp.dircmp(a, b)
    if cmp.left_only or cmp.right_only or cmp.diff_files or cmp.funny_files:
        return False
    return all(same_tree(a / d, b / d) for d in cmp.common_dirs)


def put(src, dst, dry):
    """Copy a file or folder; move a differing existing one to KIT/backups first."""
    if dst.exists():
        if same_tree(src, dst):
            say(dry, "same     %s" % dst)
            return
        bak = KIT / "backups" / STAMP / dst.parent.name / dst.name
        say(dry, "updated  %s (old one moved to %s)" % (dst, bak))
        if not dry:
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(dst), str(bak))
    else:
        say(dry, "added    %s" % dst)
    if dry:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)


def transcript_dir_name(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def recent_projects(days=30):
    """Project folders Claude Code was used in, with transcripts newer than `days`."""
    try:
        d = json.loads((HOME / ".claude.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    cutoff = time.time() - days * 86400
    out = []
    for raw in d.get("projects", {}):
        p = Path(raw)
        if not p.is_dir() or p.parent == p or p == HOME or "Temp" in p.parts or "AppData" in p.parts:
            continue  # skip drive roots, home and temp folders: they mix many unrelated tasks
        if p == CLAUDE or CLAUDE in p.parents:
            continue  # Claude's own config folder is not a project
        native = str(p)
        tdir = CLAUDE / "projects" / transcript_dir_name(native)
        if not tdir.is_dir():
            tdir = CLAUDE / "projects" / transcript_dir_name(raw)
        if not tdir.is_dir():
            continue
        newest = max((f.stat().st_mtime for f in tdir.glob("*.jsonl")), default=0)
        if newest >= cutoff:
            out.append((native, tdir.name, newest))
    # A subfolder's transcripts are already counted under its parent (digest.py matches the parent's
    # transcript-folder prefix), so a nested project would be reviewed twice: keep only the outermost.
    paths = [Path(x[0]) for x in out]
    out = [x for x in out if not any(q != Path(x[0]) and q in Path(x[0]).parents for q in paths)]
    out.sort(key=lambda x: -x[2])
    return out


def make_projects_json(dry):
    target = KIT / "projects.json"
    if target.exists():
        say(dry, "kept     %s (already exists)" % target)
        return
    cfg, used = {}, set()
    for i, (path, tdir, _) in enumerate(recent_projects()):
        base = re.sub(r"[^a-z0-9]+", "-", Path(path).name.lower()).strip("-") or "project"
        key, n = base, 2
        while key in used:
            key, n = "%s-%d" % (base, n), n + 1
        used.add(key)
        minutes = 10 * 60 + 20 * i
        cfg[key] = {
            "name": Path(path).name,
            "transcripts": [tdir],
            "root": path,
            "memory": str(CLAUDE / "projects" / tdir / "memory"),
            "skill_dirs": [],
            "launcher": "",
            "slot": "Monday %02d:%02d" % (minutes // 60 % 24, minutes % 60),
        }
    if not cfg:
        say(dry, "no recent projects found: copy projects.example.json to %s and fill it in" % target)
        return
    say(dry, "created  %s with %d project(s): %s" % (target, len(cfg), ", ".join(cfg)))
    if not dry:
        target.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def install(a):
    dry = a.dry_run
    if not FROM_KIT:
        for name in SCRIPTS:
            put(SRC / name, KIT / name, dry)
        if not dry:  # pristine copy: what uninstall compares against, and what a re-run from KIT installs
            for sub in ("skills", "agents"):
                shutil.rmtree(KIT / "pristine" / sub, ignore_errors=True)
                shutil.copytree(PLUGIN / sub, KIT / "pristine" / sub)
    make_projects_json(dry)
    if not a.no_skills:
        for s in SKILLS:
            put(ORIG / "skills" / s, CLAUDE / "skills" / s, dry)
    if not a.no_agents:
        for g in AGENTS:
            put(ORIG / "agents" / g, CLAUDE / "agents" / g, dry)
    print()
    print("Next:")
    print("  1. Check %s (one entry per project; 'slot' = when its weekly retro runs)." % (KIT / "projects.json"))
    if os.name == "nt":
        print("  2. Schedule it: powershell -ExecutionPolicy Bypass -File \"%s\" -DryRun, then without -DryRun."
              % (KIT / "install-tasks.ps1"))
    else:
        print("  2. Scheduling is Windows-only; elsewhere run it by hand (see the README for a cron line).")
    print("  3. Or run one now: python \"%s\" <project>, then in Claude Code: /weekly-retro <project>"
          % (KIT / "digest.py"))


def uninstall(a):
    dry = a.dry_run
    if os.name == "nt" and (KIT / "install-tasks.ps1").exists():
        args = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(KIT / "install-tasks.ps1"), "-Remove"]
        if dry:
            args.append("-DryRun")
        subprocess.run(args)
    for s in SKILLS:
        d = CLAUDE / "skills" / s
        if d.is_dir() and same_tree(ORIG / "skills" / s, d):
            say(dry, "removed  %s" % d)
            if not dry:
                shutil.rmtree(d)
        elif d.exists():
            say(dry, "kept     %s (differs from this kit's copy)" % d)
    for g in AGENTS:
        f = CLAUDE / "agents" / g
        if f.is_file() and same_tree(ORIG / "agents" / g, f):
            say(dry, "removed  %s" % f)
            if not dry:
                f.unlink()
        elif f.exists():
            say(dry, "kept     %s (differs from this kit's copy)" % f)
    if a.purge:
        say(dry, "removed  %s" % KIT)
        if not dry and KIT.exists():
            shutil.rmtree(KIT)
    else:
        for name in SCRIPTS:
            f = KIT / name
            if f.exists() and f.resolve() != Path(__file__).resolve():
                say(dry, "removed  %s" % f)
                if not dry:
                    f.unlink()
        print("kept %s (projects.json, runs/, backups/; --purge deletes them)" % KIT)


def main():
    ap = argparse.ArgumentParser(description="Install claude-retro-kit")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-skills", action="store_true", help="don't copy the skills (the plugin provides them)")
    ap.add_argument("--no-agents", action="store_true", help="don't copy the agents (the plugin provides them)")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--purge", action="store_true", help="with --uninstall: also delete ~/.claude/retro-kit")
    a = ap.parse_args()
    if sys.version_info < (3, 8):
        sys.exit("Python 3.8+ is required")
    uninstall(a) if a.uninstall else install(a)


if __name__ == "__main__":
    main()
