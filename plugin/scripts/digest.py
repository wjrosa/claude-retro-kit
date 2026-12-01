"""Weekly retro digest - no Claude call.

digest.py <project> [--days 7] [--out FILE]

Boils a project's last week of Claude Code transcripts down to a compact markdown digest the
/weekly-retro session reads instead of the raw .jsonl files (a week is 50-200 transcripts and
tens of MB; the digest is ~20-60 KB). Per session: title, the user's prompts (corrections live
there), tokens, tools, skills, agents, errors, commands repeated in-session, files touched,
last reply. Across sessions: commands/errors/files that recur, the costliest sessions, git
commits per repo, and the current skill + memory inventory.

Exit 0 = no sessions in the window (nothing to review), 10 = digest written, 1 = error.
"""
import argparse, collections, datetime as dt, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# A retro session's own transcript is left out: "/weekly-retro ..." or the plugin form "/retro-kit:weekly-retro ...".
RETRO_CMD = re.compile(r'/(?:[\w.-]+:)?weekly-retro\b')
PROJECTS = Path.home() / '.claude' / 'projects'
SHELL_TOOLS = {'Bash', 'PowerShell'}
EDIT_TOOLS = {'Edit', 'Write', 'NotebookEdit'}


def clip(s, n):
    s = re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', str(s or ''))
    s = re.sub(r'\s+', ' ', s).strip()
    return s if len(s) <= n else s[:n - 1] + '…'


def parse_ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except Exception:
        return None


def user_text(msg):
    c = msg.get('content')
    if isinstance(c, str):
        return c
    if isinstance(c, list):
        return ' '.join(x.get('text', '') for x in c if isinstance(x, dict) and x.get('type') == 'text')
    return ''


def is_human_prompt(d):
    if d.get('type') != 'user' or d.get('isSidechain') or d.get('isMeta'):
        return False
    c = d['message'].get('content')
    if isinstance(c, list) and any(isinstance(x, dict) and x.get('type') == 'tool_result' for x in c):
        return False
    t = user_text(d['message']).strip()
    if not t or t.startswith('<command-') and 'command-name' not in t or t.startswith('<local-command') \
            or t.startswith('<system-reminder>') or t.startswith('<task-notification>') or t.startswith('Caveat:'):
        return False
    return True


def norm_cmd(cmd):
    c = re.sub(r'\s+', ' ', cmd).strip()
    c = re.sub(r'[0-9a-f]{8}-[0-9a-f-]{27,}', '<uuid>', c)
    c = re.sub(r'\b\d{3,}\b', '<n>', c)
    return c[:90]


def add_usage(seen, m, key):
    # One API message is written as one JSONL line per content block, each repeating the same usage:
    # summing every line counts a message 2-3x. Keep one per message id.
    u = m.get('usage') or {}
    o = u.get('output_tokens', 0) or 0
    i = (u.get('input_tokens', 0) or 0) + (u.get('cache_creation_input_tokens', 0) or 0)
    k = m.get('id') or key
    po, pi = seen.get(k, (0, 0))
    seen[k] = (max(po, o), max(pi, i))


def tokens_of(path):
    seen = {}
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for n, line in enumerate(f):
                if '"usage"' not in line:
                    continue
                try:
                    add_usage(seen, json.loads(line).get('message', {}), n)
                except Exception:
                    continue
    except OSError:
        pass
    return sum(v[1] for v in seen.values()), sum(v[0] for v in seen.values())


def norm_cwd(c):
    """'/d/work/app' and 'D:\\work\\app' -> 'd:\\work\\app' (lower case, backslashes)."""
    m = re.match(r'^/([a-zA-Z])(/|$)(.*)', c)
    if m:
        c = m.group(1) + ':\\' + m.group(3)
    return c.replace('/', '\\').rstrip('\\').lower()


def read_session(path, since):
    s = dict(id=path.stem, title='', prompts=[], tools=collections.Counter(), skills=collections.Counter(),
             agents=collections.Counter(), errors=[], nerr=0, cmds=collections.Counter(), files=collections.Counter(),
             last='', start=None, end=None, inp=0, out=0, models=collections.Counter(), retro=False, usage={}, cwds=collections.Counter())
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            try:
                d = json.loads(line)
            except Exception:
                continue
            t = d.get('type')
            if t == 'ai-title':
                s['title'] = d.get('aiTitle') or s['title']
                continue
            if t not in ('user', 'assistant'):
                continue
            ts = parse_ts(d.get('timestamp', ''))
            m = d.get('message') or {}
            if ts and ts < since:   # long-lived/resumed session: only this week's part counts
                if t == 'user' and not s['prompts'] and is_human_prompt(d) and RETRO_CMD.search(user_text(m)[:200]):
                    s['retro'] = True
                continue
            if d.get('cwd'):
                s['cwds'][norm_cwd(d['cwd'])] += 1
            if ts:
                s['start'] = s['start'] or ts
                s['end'] = ts
            if t == 'user':
                if is_human_prompt(d):
                    txt = user_text(m)
                    if not s['prompts'] and RETRO_CMD.search(txt[:200]):
                        s['retro'] = True
                    if ts is None or ts >= since:
                        s['prompts'].append(clip(txt, 400 if not s['prompts'] else 220))
                c = m.get('content')
                if isinstance(c, list):
                    for x in c:
                        if isinstance(x, dict) and x.get('type') == 'tool_result' and x.get('is_error') in (True, 'True', 'true'):
                            s['nerr'] += 1
                            body = x.get('content')
                            if isinstance(body, list):
                                body = ' '.join(y.get('text', '') for y in body if isinstance(y, dict))
                            if len(s['errors']) < 4:
                                s['errors'].append(clip(body, 200))
                continue
            if not d.get('isSidechain'):
                add_usage(s['usage'], m, len(s['usage']))
            if m.get('model'):
                s['models'][m['model']] += 1
            for x in m.get('content') or []:
                if not isinstance(x, dict):
                    continue
                if x.get('type') == 'text' and x.get('text', '').strip():
                    s['last'] = x['text']
                if x.get('type') != 'tool_use':
                    continue
                name, ti = x.get('name', '?'), x.get('input') or {}
                s['tools'][name] += 1
                if name == 'Skill':
                    s['skills'][ti.get('skill', '?')] += 1
                elif name == 'Agent':
                    s['agents'][ti.get('subagent_type') or 'general'] += 1
                elif name in SHELL_TOOLS and ti.get('command'):
                    s['cmds'][norm_cmd(ti['command'])] += 1
                elif name in EDIT_TOOLS:
                    p = ti.get('file_path') or ti.get('notebook_path')
                    if p and not re.search(r'[\\/](Temp|tmp)[\\/]', p):
                        s['files'][p.replace('\\', '/')] += 1
    s['out'] = sum(v[0] for v in s['usage'].values())
    s['inp'] = sum(v[1] for v in s['usage'].values())
    sub = path.with_suffix('') / 'subagents'
    s['sub_out'] = 0
    if sub.is_dir():
        for p in sub.glob('*.jsonl'):
            if dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc) < since:
                continue
            _, o = tokens_of(p)
            s['sub_out'] += o
    return s


def git_log(root, since):
    out = []
    root = Path(root)
    if not root.is_dir():
        return out
    cands = [root] + [p for p in root.iterdir() if p.is_dir()] + \
            [q for p in root.iterdir() if p.is_dir() and not p.name.startswith('.') for q in p.iterdir() if q.is_dir()][:400]
    seen = set()
    for r in cands:
        if not (r / '.git').exists() or r in seen:
            continue
        seen.add(r)
        try:
            log = subprocess.run(['git', '-C', str(r), 'log', '--all', f'--since={since.isoformat()}', '--no-merges',
                                  '--pretty=format:%ad %s', '--date=format:%m-%d'], capture_output=True, text=True,
                                 encoding='utf-8', errors='replace', timeout=60).stdout.strip().splitlines()
        except Exception:
            continue
        if log:
            out.append((str(r), log))
    return out


def skill_inventory(root, extra):
    dirs = [Path(x) for x in extra]
    rp = Path(root)
    if rp.is_dir():
        dirs += [p for p in rp.glob('.claude/skills')] + list(rp.glob('*/.claude/skills')) + list(rp.glob('*/*/.claude/skills'))
    dirs += [Path.home() / '.claude' / 'skills', Path.home() / '.claude' / 'global-skills']
    rows, seen = [], set()
    for d in dirs:
        for sk in sorted(d.glob('*/SKILL.md')) if d.is_dir() else []:
            name = sk.parent.name
            if name in seen:
                continue
            seen.add(name)
            desc = ''
            try:
                head = sk.read_text(encoding='utf-8', errors='replace')[:1500]
                mm = re.search(r'^description:\s*(.+)$', head, re.M)
                desc = mm.group(1).strip('"\' ') if mm else ''
            except OSError:
                pass
            rows.append(f'- `{name}` ({sk.parent.parent}) — {clip(desc, 140)}')
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('project')
    ap.add_argument('--days', type=int, default=7)
    ap.add_argument('--out')
    a = ap.parse_args()
    cfg_path = HERE / 'projects.json'
    if not cfg_path.exists():
        print(f'no {cfg_path}: run install.py (it generates one from your recent projects), or copy projects.example.json')
        return 1
    cfg = json.loads(cfg_path.read_text(encoding='utf-8-sig'))   # -sig: PowerShell 5.1 writes a BOM
    if a.project not in cfg:
        print(f'unknown project {a.project}; known: {", ".join(k for k in cfg if not k.startswith("_"))}')
        return 1
    p = cfg[a.project]
    now = dt.datetime.now(dt.timezone.utc)
    since = now - dt.timedelta(days=a.days)

    files = []
    for d in PROJECTS.iterdir():
        if d.is_dir() and any(d.name == px or d.name.startswith(px + '-') for px in p['transcripts']):
            for f in d.glob('*.jsonl'):
                if dt.datetime.fromtimestamp(f.stat().st_mtime, dt.timezone.utc) >= since:
                    files.append(f)
    sessions = []
    for f in files:
        try:
            s = read_session(f, since)
        except Exception as e:
            print(f'skip {f}: {e}', file=sys.stderr)
            continue
        if s['retro'] or not (s['prompts'] or s['tools']):
            continue
        s['dir'] = f.parent.name
        # A resumed session keeps writing to the project dir it STARTED in, whatever cwd it runs in,
        # so another project's work can sit under this one's transcripts and inflate its cost.
        # Mostly elsewhere -> flagged, kept out of the totals and the cost list.
        root = norm_cwd(p['root'])
        n_all = sum(s['cwds'].values())
        n_in = sum(n for c, n in s['cwds'].items() if c == root or c.startswith(root + '\\'))
        s['foreign'] = s['cwds'].most_common(1)[0][0] if n_all and n_in * 2 < n_all else ''
        sessions.append(s)
    if not sessions:
        print(f'{a.project}: no sessions in the last {a.days} days')
        return 0
    sessions.sort(key=lambda s: s['start'] or now)

    L = [f'# Weekly retro digest — {p["name"]} ({a.project})',
         f'Window: {since:%Y-%m-%d} → {now:%Y-%m-%d} UTC · {len(sessions)} sessions · generated by digest.py (no Claude call)', '']

    # ---- cross-session signals
    foreign = [s for s in sessions if s['foreign']]
    tot_out = sum(s['out'] + s['sub_out'] for s in sessions if not s['foreign'])
    cmd_sessions = collections.Counter()
    cmd_total = collections.Counter()
    file_sessions = collections.Counter()
    skill_tot = collections.Counter()
    agent_tot = collections.Counter()
    tool_tot = collections.Counter()
    err_sig = collections.Counter()
    for s in sessions:
        for c, n in s['cmds'].items():
            cmd_sessions[c] += 1
            cmd_total[c] += n
        for fp in s['files']:
            file_sessions[fp] += 1
        skill_tot.update(s['skills'])
        agent_tot.update(s['agents'])
        tool_tot.update(s['tools'])
        for e in s['errors']:
            err_sig[clip(re.sub(r'\d+', 'N', e), 90)] += 1
    L += ['## Cross-session signals', f'- Output tokens this week (main + subagents): {tot_out:,}',
          '- Tool calls: ' + ', '.join(f'{k} {v}' for k, v in tool_tot.most_common(12)),
          '- Skills invoked: ' + (', '.join(f'{k}×{v}' for k, v in skill_tot.most_common()) or 'none'),
          '- Agents spawned: ' + (', '.join(f'{k}×{v}' for k, v in agent_tot.most_common()) or 'none')]
    if foreign:
        L += [f'- Ran mostly OUTSIDE {p["root"]} (another project; not in the totals or cost list): ' +
              ', '.join(f'{s["id"][:8]} in {s["foreign"]} ({s["out"] + s["sub_out"]:,} out)' for s in foreign)]
    L += ['']
    rep = [(c, n, cmd_total[c]) for c, n in cmd_sessions.most_common() if n >= 3][:25]
    L += ['### Commands repeated across ≥3 sessions (tool/script candidates)'] + \
         ([f'- {n} sessions / {t} calls: `{c}`' for c, n, t in rep] or ['- none']) + ['']
    hot = [(fp, n) for fp, n in file_sessions.most_common() if n >= 3][:20]
    L += ['### Files edited in ≥3 sessions (churn / missing-doc candidates)'] + \
         ([f'- {n} sessions: {fp}' for fp, n in hot] or ['- none']) + ['']
    errs = [(e, n) for e, n in err_sig.most_common() if n >= 2][:15]
    L += ['### Error signatures seen in ≥2 sessions (trap / memory candidates)'] + \
         ([f'- ×{n}: {e}' for e, n in errs] or ['- none']) + ['']
    costly = sorted([s for s in sessions if not s['foreign']], key=lambda s: -(s['out'] + s['sub_out']))[:8]
    L += ['### Costliest sessions (output tokens)'] + \
         [f'- {s["out"] + s["sub_out"]:,} — {s["id"][:8]} {clip(s["title"] or (s["prompts"] or ["?"])[0], 90)}' for s in costly] + ['']

    # ---- per session
    L += ['## Sessions (oldest first)']
    small = len(sessions) > 20
    trivial = [s for s in sessions if sum(s['tools'].values()) <= 3 and len(s['prompts']) <= 1]
    for s in sessions:
        if s in trivial:
            continue
        dur = ''
        if s['start'] and s['end']:
            dur = f'{(s["end"] - s["start"]).total_seconds() / 60:.0f} min'
        model = ', '.join(m for m, _ in s['models'].most_common(2))
        L.append(f'\n### {s["start"]:%m-%d %H:%M} · {clip(s["title"], 80) or "(untitled)"} · `{s["id"]}`')
        if s['foreign']:
            L.append(f'⚠ ran mostly in {s["foreign"]}: another project\'s work, judge it there')
        L.append(f'{s["dir"]} · {dur} · out {s["out"]:,} (+{s["sub_out"]:,} subagents) · {model} · {sum(s["tools"].values())} tool calls · {s["nerr"]} tool errors')
        pr = s['prompts']
        if pr:
            L.append(f'- Prompt: {clip(pr[0], 260) if small else pr[0]}')
            for q in pr[1:(4 if small else 8)]:
                L.append(f'  - then: {clip(q, 160) if small else q}')
            if len(pr) > (4 if small else 8):
                L.append(f'  - (+{len(pr) - (4 if small else 8)} more prompts)')
        if s['skills']:
            L.append('- Skills: ' + ', '.join(f'{k}×{v}' for k, v in s['skills'].items()))
        rc = [(c, n) for c, n in s['cmds'].most_common(5) if n >= 3]
        if rc:
            L.append('- Repeated in-session: ' + '; '.join(f'{n}× `{c}`' for c, n in rc))
        if s['errors']:
            L.append('- Errors: ' + ' | '.join(clip(e, 140) if small else e for e in s['errors'][:1 if small else 4]))
        if s['files']:
            fl = [f.split('/')[-1] if small else f for f in s['files']]
            L.append(f'- Edited ({len(fl)}): ' + ', '.join(fl[:6 if small else 12]))
        if s['last']:
            L.append(f'- Last reply: {clip(s["last"], 200 if small else 400)}')
    if trivial:
        L += ['', f'### {len(trivial)} short sessions (≤3 tool calls)'] + \
             [f'- {s["start"]:%m-%d} {clip(s["title"] or (s["prompts"] or ["?"])[0], 110)}' for s in trivial]

    # ---- git + inventory
    L += ['', '## Commits this week']
    for repo, log in git_log(p['root'], since):
        L.append(f'- **{repo}** ({len(log)}): ' + ' · '.join(clip(x, 70) for x in log[:15]) + (' · …' if len(log) > 15 else ''))
    inv = skill_inventory(p['root'], p.get('skill_dirs', []))
    L += ['', f'## Existing skills ({len(inv)}) — check before proposing a new one'] + inv
    mem = Path(os.path.expandvars(os.path.expanduser(p.get('memory') or '')))
    idx = mem / 'MEMORY.md'
    nmem = len(list(mem.glob('*.md'))) if mem.is_dir() else 0
    L += ['', f'## Memory store: {mem} — {nmem} files' + (f', index {idx.stat().st_size // 1024} KB' if idx.exists() else ', no MEMORY.md'),
          'Grep it before writing; do not paste it here.']

    text = '\n'.join(L) + '\n'
    out = Path(a.out) if a.out else HERE / 'runs' / f'{a.project}-{now:%Y-%m-%d}.md'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')
    print(f'{a.project}: {len(sessions)} sessions, {len(text) // 1024} KB -> {out}')
    return 10


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as e:
        print(f'digest FAILED: {e}')
        sys.exit(1)
