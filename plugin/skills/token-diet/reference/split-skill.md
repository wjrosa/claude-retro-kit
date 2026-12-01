# Splitting an oversized Claude Code skill

When a skill is invoked its whole SKILL.md loads into context; files beside it load only when opened.
Goal: SKILL.md <= 10 KB (aim 6-9 KB), NO information lost - move, don't delete. Other Claude
sessions may work in the same repo concurrently.

1. `md5sum SKILL.md`; read the WHOLE SKILL.md (chunked; skip nothing); `ls` the dir.
2. SKILL.md keeps: frontmatter UNCHANGED (never edit name/description); short "what/when"; the
   step-by-step procedure for a normal run with exact commands; the ⛔ traps that bite on EVERY run
   (one line each); a "Reference — open only when needed" list naming each side file and exactly
   WHEN to open it.
3. Move everything else VERBATIM (whole sections with headings, ⛔⭐ markers, code blocks, links) into
   2-5 topic files under `reference/` (use an existing `references/` folder instead if present, without
   changing existing files). One-line header per file. Leave `(details: reference/x.md §Heading)`
   pointers in the procedure.
4. Write side files first, then SKILL.md. `wc -c SKILL.md` <= 10240.
5. Verify: every `## `/`### ` heading of the original appears in SKILL.md or a side file (script it),
   and new total bytes >= ~95% of the original. Keep a backup of the original under
   <SCRATCH>\<skill-name>\
   — ALL temp files go in that per-skill folder (other agents share the scratchpad; generic names
   like orig.md have collided before).
6. Re-check md5 before writing SKILL.md; if changed, a peer edited it — STOP and report.
7. Do NOT git add/commit/push; touch nothing outside the skill dir (and your scratch folder).

Report <= 5 lines: old size, new SKILL.md size, side files + sizes, heading check, anything unsure.

<SCRATCH> = the scratch folder named in your task prompt (one per run; agents share it).
