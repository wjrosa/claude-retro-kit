#!/usr/bin/env python3
"""Token-diet audit: measure everything that costs tokens per session, no Claude call.

    python audit.py            human report, exit 0 = clean, 10 = findings
    python audit.py --json     same as JSON (for diet-auto.ps1 and the token-diet session)

Limits (bytes):
  SKILL.md          <= 10 KB   (split: lean procedure + reference/ side files)
  memory file       <= 10 KB   (the monthly pass condenses only files > 20 KB)
  CLAUDE.md         <=  6 KB   (detail to docs/claude/*.md)
Also reports: projects that still list skills scoped to other projects (token-diet.json), global MCP
servers, and enabled plugins never used in the last 90 days of transcripts.

Optional token-diet.json next to this file:
  {"memory_stores": ["C:/path/to/a/shared/memory-repo"],
   "scoped_skills": [{"skills": ["acme-*", "deploy-acme"], "projects": ["acme"]}]}
memory_stores are scanned in addition to every ~/.claude/projects/*/memory folder.
scoped_skills: each listed skill (fnmatch pattern) belongs only to projects whose path contains one of
"projects" (case-insensitive); every other project should switch it off with skillOverrides.
"""
import fnmatch
import json
import os
import re
import sys
import time
from pathlib import Path

HOME = Path.home()
CLAUDE = HOME / ".claude"
HERE = Path(__file__).resolve().parent
SKILL_MAX = 10 * 1024
MEMORY_FLAG = 20 * 1024          # the monthly pass condenses files above this
MEMORY_CAP = 10 * 1024
CLAUDE_MD_MAX = 6 * 1024
SKIP_MEM = re.compile(r"^(MEMORY|README|index-.*)\.md$")


def size(p):
    try:
        return p.stat().st_size
    except OSError:
        return 0


def load_config():
    try:
        return json.loads((HERE / "token-diet.json").read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def project_dirs():
    """Every project dir Claude Code has been opened in that still exists."""
    try:
        d = json.loads((HOME / ".claude.json").read_text(encoding="utf-8"))
    except Exception:
        return []
    out = []
    for k in d.get("projects", {}):
        p = Path(k.replace("\\", "/"))
        if p.is_dir() and p not in out and "Temp" not in p.parts and "AppData" not in p.parts:
            out.append(p)
    return out


def skill_dirs(projects):
    seen, out = set(), []
    roots = [CLAUDE / "skills"] + [p / ".claude" / "skills" for p in projects]
    for r in roots:
        if not r.is_dir():
            continue
        for d in r.iterdir():
            real = Path(os.path.realpath(d))
            if real in seen or not (real / "SKILL.md").is_file():
                continue
            seen.add(real)
            out.append((d.name, real))
    return out


def memory_stores(cfg):
    stores, seen = [], set()
    cands = list((CLAUDE / "projects").glob("*/memory")) + [Path(os.path.expanduser(x)) for x in cfg.get("memory_stores", [])]
    for s in cands:
        real = Path(os.path.realpath(s))
        if real.is_dir() and real not in seen:
            seen.add(real)
            stores.append(real)
    return stores


def main():
    as_json = "--json" in sys.argv
    cfg = load_config()
    projects = project_dirs()
    f = {"skills": [], "memories": [], "claude_md": [], "skill_overrides": [], "mcp_global": [],
         "unused_plugins": []}

    for name, real in skill_dirs(projects):
        s = size(real / "SKILL.md")
        if s > SKILL_MAX:
            f["skills"].append({"name": name, "path": str(real), "bytes": s})
    f["skills"].sort(key=lambda x: -x["bytes"])

    over_cap = 0
    for store in memory_stores(cfg):
        for p in store.glob("*.md"):
            if SKIP_MEM.match(p.name):
                continue
            s = size(p)
            if s > MEMORY_CAP:
                over_cap += 1
            if s > MEMORY_FLAG:
                f["memories"].append({"store": str(store), "file": p.name, "path": str(p), "bytes": s})
    f["memories"].sort(key=lambda x: -x["bytes"])
    f["memories_over_10kb"] = over_cap

    seen = set()
    for p in projects:
        for c in [p / "CLAUDE.md", p / ".claude" / "CLAUDE.md"]:
            rc = Path(os.path.realpath(c))
            if rc in seen or not c.is_file():
                continue
            seen.add(rc)
            if size(c) > CLAUDE_MD_MAX:
                f["claude_md"].append({"path": str(c), "bytes": size(c)})
    g = CLAUDE / "CLAUDE.md"
    if g.is_file() and size(g) > CLAUDE_MD_MAX:
        f["claude_md"].append({"path": str(g), "bytes": size(g)})

    # User-level skills that belong to one project still cost their description in every other
    # project's skill list. Projects outside their scope should switch them off (skillOverrides).
    user_skills = sorted(n for n, _ in skill_dirs([]))
    for rule in cfg.get("scoped_skills", []):
        names = sorted({n for n in user_skills for pat in rule.get("skills", []) if fnmatch.fnmatch(n, pat)})
        owners = [x.lower() for x in rule.get("projects", [])]
        if not names:
            continue
        for p in projects:
            low = str(p).lower()
            if any(o in low for o in owners) or p in (Path("C:/"), Path("D:/"), HOME):
                continue
            offs = {}
            for s in [p / ".claude" / "settings.json", p / ".claude" / "settings.local.json"]:
                try:
                    offs.update(json.loads(s.read_text(encoding="utf-8")).get("skillOverrides", {}))
                except Exception:
                    pass
            missing = [n for n in names if offs.get(n) != "off"]
            if missing and ((p / ".claude").is_dir() or (p / ".git").exists()):
                f["skill_overrides"].append({"project": str(p), "missing": missing})

    try:
        cj = json.loads((HOME / ".claude.json").read_text(encoding="utf-8"))
        f["mcp_global"] = sorted(cj.get("mcpServers", {}).keys())
    except Exception:
        pass

    try:
        st = json.loads((CLAUDE / "settings.json").read_text(encoding="utf-8"))
        enabled = [k for k, v in st.get("enabledPlugins", {}).items() if v]
    except Exception:
        enabled = []
    if enabled:
        # A plugin skill call is logged as "skill":"<plugin>:<skill>". Stream (some transcripts
        # are GBs) and only look at the last 90 days.
        cutoff = time.time() - 90 * 86400
        pats = {k: ('"skill":"' + k.split("@")[0] + ":").encode() for k in enabled}
        hits = {k: 0 for k in enabled}
        for t in (CLAUDE / "projects").glob("*/*.jsonl"):
            try:
                if t.stat().st_mtime < cutoff:
                    continue
                with open(t, "rb") as fh:
                    for line in fh:
                        for k, pat in pats.items():
                            if pat in line:
                                hits[k] += 1
            except OSError:
                continue
        f["unused_plugins"] = [k for k, n in hits.items() if n == 0 and "lsp" not in k]

    actionable = bool(f["skills"] or f["memories"] or f["claude_md"] or f["skill_overrides"])
    f["actionable"] = actionable
    if as_json:
        print(json.dumps(f, indent=1))
    else:
        kb = lambda b: f"{b / 1024:.0f} KB"
        print(f"skills over 10 KB: {len(f['skills'])}")
        for x in f["skills"]:
            print(f"  {kb(x['bytes']):>7}  {x['name']}  ({x['path']})")
        print(f"memories over 20 KB: {len(f['memories'])}  (over 10 KB: {over_cap})")
        for x in f["memories"][:15]:
            print(f"  {kb(x['bytes']):>7}  {x['path']}")
        print(f"CLAUDE.md over 6 KB: {len(f['claude_md'])}")
        for x in f["claude_md"]:
            print(f"  {kb(x['bytes']):>7}  {x['path']}")
        print(f"projects listing skills scoped elsewhere: {len(f['skill_overrides'])}")
        for x in f["skill_overrides"]:
            print(f"  {x['project']}  ({len(x['missing'])} skills still on)")
        print(f"global MCP servers: {', '.join(f['mcp_global']) or 'none'}")
        print(f"enabled plugins never used: {', '.join(f['unused_plugins']) or 'none'}")
    sys.exit(10 if actionable else 0)


if __name__ == "__main__":
    main()
