# Verifying and committing token-diet changes (every repo is shared with live sessions)

## Before committing a split skill
For each skill: `cd` INTO its repo first (Windows git cannot open `/d/...` paths passed to
`git -C` once `MSYS_NO_PATHCONV=1` is set), then:
- origin's SKILL.md blob == the backup the agent saved (`git hash-object --no-filters <backup>`
  or `--path=<rel>/SKILL.md <backup>`; either match is fine) — otherwise a peer changed it: skip.
- every `##`/`###` heading of the backup exists in SKILL.md or reference/*.md (script it).
- `git status --short -- <skill dir>` shows nothing except SKILL.md and the new reference files.
- Line endings: count real CRs with `CR=$(printf '\r'); grep -c "$CR"` — NOT `$'\r'` inside
  `$(...)` (it expands empty and counts every line). If origin's blob is CRLF and the new files are
  LF (or vice versa), make them match before committing.

## Before committing condensed memories
- `archive/<f>` hashes equal to `HEAD:<f>` (`--no-filters` or `--path`), new file ≤ 8.3 KB.
- `git status --short` in the store shows only your files (+ `archive/`).

## Commit — by explicit path, never `git add -A`
```bash
git add -N -- <new paths>              # intent-to-add so --only can see untracked files
git -c core.autocrlf=false commit -q --only -F msg.txt -- <paths>
git push -q origin HEAD
git fetch -q && git rev-list --left-right --count @{u}...HEAD   # "0 0" = landed
```
If you run a SessionEnd hook that auto-commits a memory store with `git add -A`, it may sweep your
files into its commit first. That is fine if the content is yours: verify, don't redo.

## Push rejected (checkout is behind/diverged with peers' unpushed commits)
Never `pull --rebase` in a shared tree. Land the same blobs on origin with a private index,
after checking origin's copy of every touched path equals your commit's parent copy:
```bash
export MSYS_NO_PATHCONV=1      # else "origin/main:path" gets mangled into a Windows path
U=$(git rev-parse --abbrev-ref @{u}); B=$(git rev-parse $U)
for p in $(git diff --name-only HEAD~1 HEAD); do
  [ "$(git rev-parse -q --verify HEAD~1:$p)" = "$(git rev-parse -q --verify $B:$p)" ] || echo "CONFLICT $p"
done                            # any CONFLICT -> stop, report, do not push
export GIT_INDEX_FILE="$(git rev-parse --git-dir)/index.token-diet.$$"
git read-tree $B
for p in $(git diff --name-only HEAD~1 HEAD); do
  git update-index --add --cacheinfo 100644,$(git rev-parse HEAD:$p),$p
done
C=$(git log -1 --format=%B HEAD | git commit-tree $(git write-tree) -p $B)
rm -f "$GIT_INDEX_FILE"; unset GIT_INDEX_FILE
git diff --name-only $B $C      # must list only your paths
git push -q origin $C:refs/heads/${U#origin/}
```
Your local commit stays in the checkout; the next reconcile drops it as already applied.

## Shell traps (Git Bash on Windows)
- Python inside a bash heredoc: `'\\b'` reaches Python as `\b` (a backspace). Build backslashes
  with `chr(92)` when writing Windows paths.
- `$s` right after a `\\` in a double-quoted Windows path is eaten — use `cygpath -w`.
- Agents sharing one scratchpad must use per-target subfolders; generic names (`orig.md`)
  collided and briefly gave one skill another skill's frontmatter.
