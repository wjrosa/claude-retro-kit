# Condensing oversized memory files

Store: the memory store named in your task (a ~/.claude/projects/<dir>/memory folder, or a git repo
shared with other live Claude sessions). Use that store's dir wherever this brief says <STORE>.
Why: every session that recalls a memory file READS it whole, so a 60-100 KB file costs
15-25k tokens per read. Each of your target files becomes a <= 8 KB current-state file;
the original is archived byte-for-byte in archive/ (keep archive/ out of whatever indexes or recalls memories).

Do this for EACH target file, one at a time:
1. `cd <STORE>`; record `md5sum <file>`.
2. Read the WHOLE file (chunked Read; skip nothing).
3. `mkdir -p archive && cp <file> archive/<file>` (byte-for-byte).
4. Rewrite the root file, HARD LIMIT 8 KB (`wc -c` <= 8192; aim 4-7 KB):
   - Keep the frontmatter keys unchanged except `description:`; rewrite it to <= 250 chars, topic
     words first (only the start of a description is shown in most listings).
   - Body: (a) one paragraph "how it works now"; (b) procedure/commands as they stand today;
     (c) "Traps" - every trap STILL TRUE, 1-2 lines each, keep ⛔ markers for severe ones, keep
     exact commands/paths/ids/flags needed to act; (d) "Related:" with the important [[links]].
   - DROP dated narration, card-by-card war stories, measurements that only justified a rule, and
     anything a later entry says was superseded/fixed. Newest dated entry wins on conflict; if you
     can't tell, keep both briefly, flagged "(unverified which is current)".
   - If the file records a USER instruction/preference (e.g. "the user said always X"), keep it even
     if later entries seem to contradict it, and flag the conflict.
   - Do not invent facts; do not verify against the codebase.
   - Last line: `Full history (dated entries, evidence, ticket numbers): archive/<file> — grep it for a ticket number or date; do not read it whole.`
5. Re-run md5sum just before writing step 4. If it changed, a peer edited it: re-copy to archive and
   fold the new content in.
6. Scratch/temp files: if you need any, put them under
   <SCRATCH>\<your-first-target-slug>\
   (other agents share the scratchpad - never use generic names like orig.md).
7. Do NOT git add/commit/push. Touch no other files.

Report <= 3 lines PER FILE: old -> new size, md5 changed yes/no, anything unsure (especially
dropped user rules).

<SCRATCH> = the scratch folder named in your task prompt (one per run; agents share it).
