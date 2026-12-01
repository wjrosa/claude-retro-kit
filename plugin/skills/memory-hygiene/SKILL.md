---
name: memory-hygiene
description: Write what this session learned into the project's Claude Code memory store the way that keeps it useful at hundreds of files - decide what earns a memory, correct the file that already contradicts it (and every copy of the wrong claim), write descriptions that carry the trap not the topic, cap files at 10 KB with history archived, keep MEMORY.md one line per file, and commit by explicit path when the store is a shared git repo. Use when asked to "update your memory", "remember this", or at the end of a session that produced a finding worth keeping.
---

# Memory hygiene

The steps are cheap. The real work is deciding *what* to write and *which existing file is now wrong*.

## 0. Which store?
Memory is per project. The `# Memory` section of your system prompt names this session's memory
directory. Write there. Never write into another project's store, and never copy one project's facts into another's.
If the store is a git repo that other sessions share, §5 applies.

## 1. What earns a memory
Write it when it is **a fact about the world that the repo can't tell you**, and getting it wrong would
cost a future session real time:
- a trap that already cost hours (mark it `⛔`, `⛔⛔`, `⛔⛔⛔` by what it cost);
- a mechanism proved by measurement: an address, a column index, a config key, an exact error;
- a decision and its *reason* (the numbers change, but the constraint behind them doesn't);
- a correction to something already written. This is the most valuable kind (§2).

**Don't write it when** the repo already records it (code structure, git history, what a script does), it
only matters in this conversation, or it is bare good practice. A future session nods at *"Always check X first"*
and skips it. Even with that rule already written in those words, sessions break it.
⇒ **Record the incident that bought the habit, not the tidy rule it produced:** what happened, what it cost,
who corrected whom.

⭐ **A diagnosis is a hypothesis until its mechanism is verified.** Unmeasured ⇒ mark it `⏳ UNPROVEN` and
say what would prove it. A section that reads as settled is what the next session cites as settled.

## 2. ⛔⛔⛔ Correct the contradiction first
Before writing anything new, grep the claim across the **whole** store. If two files disagree, put the
correction **where the WRONG claim is**, not in a new file. A store that answers a question in two
contradictory places is worse than one that never answers it, because the reader stops at the first hit.
When correcting your own earlier memory, say you were wrong and why the error was reachable.

⛔⛔ **A correction is done only when NO reachable copy still says the old thing.** Typical failure: the prose
gets fixed, but a runnable command 70 lines down, or in another file, still has the old flag. Each partial fix
also removes the friction that used to stop readers, so the wrong command now runs cleanly. Grep every
TOKEN you changed across the whole store, and separate prose from runnable copies:
```bash
grep -rn '<the command>' *.md | python -c "import sys;[print(('OK   ' if '<the fix token>' in l else 'BARE ')+l.rstrip()) for l in sys.stdin]"
```

## 3. House style
- One fact or topic per file, frontmatter as your system prompt shows it; `name:` equals the file name.
- ⭐⭐ **`description:` carries the trap, not the topic.** It is often all a future session reads before deciding
  to open the file. ⛔ `"How the release pipeline works"` → ✅ `"release pipeline: ⛔ the staging copy is a full
  COPY, not a hardlink, on exFAT drives"`. Keep it ≤ ~400 chars, topic first. **Rewrite** it when the truth
  changes; never stack `CORRECTED <date>` clauses on the front.
- Markers: `⛔⛔⛔` cost a day or broke production, `⛔` a real trap, `⚠️` watch out, `⭐` the insight. Don't inflate them.
- Lead each section with the conclusion, then the evidence. Quote the exact error, path or number
  (`⭐ Measured, not read`). Use absolute dates only. Link related files with `[[slug]]` freely.
- ⛔⛔ **Size cap ≤ 10 KB.** A recalled file is read whole every time. When a file goes over: append the full text
  to `archive/<slug>.md` under `## <date> snapshot`, and rewrite the root file as *how it works now / procedure /
  traps still true / Related*. New findings **replace** what they supersede. End the root file with
  `Full history: archive/<slug>.md (grep it, do not read it whole).`

## 4. The index
`MEMORY.md` is loaded into every session: **one line per file** (`- [Title](slug.md) — hook`), no content,
each file linked exactly once. Update an existing line rather than adding a second one. Only rules that apply to
every session belong in its wording. If it grows past what you want auto-loaded, split topical lines into
section index files and keep only pointers in `MEMORY.md`.

## 5. Shared git-backed stores: commit by explicit path
```bash
git status --porcelain                         # LOOK: other sessions' work lives here
git diff -- <your-files>                       # is every hunk yours? a peer may have edited the same file
git -c core.autocrlf=false commit --only <your-files> -m "<what and why>"
git fetch -q && git rev-list --left-right --count @{u}...HEAD   # "0 N" = just push
git push -q origin HEAD && git branch -r --contains HEAD          # must name the remote branch
```
- ⛔⛔⛔ Never `git add -A`, and never `git add` followed by a bare commit: the index is shared, so you'd commit
  a peer's half-written edit. `--only` never leaves your paths staged.
- ⛔ If a SessionEnd hook auto-commits the store, commit your own work first, with a real message.
  The content survives a sweep, but the reasoning doesn't.
- ⛔ Don't rebase unless you are behind. Never hide a pull behind a pipe (`| tail && git commit` hides a failed rebase).

## 6. Before you finish
- [ ] Does any existing file now **contradict** what you wrote? (§2)
- [ ] Does the `description:` carry the trap, not the topic? (§3)
- [ ] Is it in THIS project's store? (§0)
- [ ] Is `MEMORY.md` updated, one line per file, every file linked? (§4)
- [ ] Is every file you touched ≤ 10 KB, with its history in `archive/`? (§3)
- [ ] Git-backed: committed by explicit path, push verified? (§5)
- [ ] Is anything unproven marked `⏳` with the test that would settle it? (§1)
