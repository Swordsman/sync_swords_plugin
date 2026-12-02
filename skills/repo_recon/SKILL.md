---
name: repo_recon
description: "Map an unfamiliar repo before planning work in it: a cheap agent (Haiku) reads every tracked file and writes an append-only recon log, one entry per file with its git blob hash, appended right after each file is read, ending in a 'what's what' report. Later sessions compare blob hashes and re-read only what changed. Use before designing changes to, or depending on, a repo nobody has mapped; when a repo's NOTES/recon-log-*.md is out of date (delta recon); or when the user asks to scout, recon, survey or map a repo."
---

# repo_recon

Before planning work in a repo you haven't mapped, have a cheap agent read every file and write an append-only recon log as it goes. Each entry carries the file's git blob hash, so later sessions re-read only the files that changed. First used on hearthphoenix, 2026-12-01 ([Swordsman/hearthphoenix PR #5](https://github.com/Swordsman/hearthphoenix/pull/5)).

Two ideas carry it:

- **Notes are written while each file is fresh.** The agent appends an entry right after reading a file, before reading the next. Details don't get lost in the middle of a long context and reconstructed badly at the end.
- **Blob hashes make the work reusable.** `git ls-files -s` shows which files changed since the log, so nobody repeats the full read.

## When to run it

- Before designing changes to, or depending on, a repo nobody has mapped yet.
- When a repo's recon log exists but files have changed since: run a delta recon (below), not a full one.
- When the user asks to scout, recon, survey or map a repo.

## Steps

1. **Check for an existing log.** Look for `NOTES/recon-log-*.md` in the repo. If one exists, compare its blob hashes with `git ls-files -s` and go to Delta recon.
2. **Measure the repo.** Total bytes, file count, the largest files, and file counts per top-level folder:
   ```bash
   git ls-files -z | xargs -0 cat | wc -c; git ls-files | wc -l
   git ls-files -z | xargs -0 ls -l | awk '{print $5, $9}' | sort -rn | head -15
   git ls-files | awk -F/ '{print $1}' | sort | uniq -c
   ```
   Pick out bulk data files: transcripts, JSONL, large JSON or DAG files, generated HTML. They get structure-only notes, so the agent's context goes to code and docs.
3. **Brief the agent.** Use a Haiku general-purpose subagent, run in the background. Tell it why you care, meaning the question behind the recon, but have it scout everything. Fill in the template in `references/agent-prompt.md`.
4. **The agent reads and logs.** It's read-only: no running code or tests, no commits. Every file gets its entry before the next file is read.
5. **Check the result.** The log should be the only changed file (`git status --short`). Scan it for secrets copied out of transcripts or config:
   ```bash
   grep -n -i -E '(api[_-]?key|token|secret|password|bearer)\s*[:=]\s*\S{12,}|sk-[A-Za-z0-9]{12,}|ghp_[A-Za-z0-9]{10,}' NOTES/recon-log-*.md
   ```
6. **Publish.** Commit the log on a branch and open a PR. Add or update the repo's tab under Repos in the Cloud Session Anchor doc, with the key facts and a pointer to the log.

## The log format

- **Path:** `NOTES/recon-log-YYYY-MM-DD.md`, dated by `date -u`.
- **Header:** repo, full commit hash, UTC time from `date -u` (never typed), author, and a short "how this log works" note.
- **One entry per file:** path, the first 12 characters of the git blob hash, size, and specifics: classes, functions, commands, claims, status markers, dates.
- **Append-only.** A later file that changes the reading of an earlier one gets a "Correction to <file>:" note. Earlier entries are never edited, so read the log top to bottom.
- **Reading order:**
  1. top-level docs;
  2. docs and design;
  3. source;
  4. examples and tools;
  5. tests, noting what each covers rather than transcribing them;
  6. work orders and handoffs;
  7. bulk data, structure only.
- **Small files** under 3 KB may be read up to three at a time, each still logged before reading on.
- **Closing "Report: what's what":**
  - purpose;
  - architecture;
  - what's implemented vs design-only vs stale, with evidence;
  - contradictions between docs and code;
  - the specific interfaces the recon was for;
  - open questions.

## Delta recon

1. Compare `git ls-files -s` with the latest log's hashes. Note new, changed and deleted files.
2. Have the agent read only the new and changed files, using the delta prompt in `references/agent-prompt.md`. It writes a new dated log that names the previous one.
3. Its closing report covers what changed and whether it invalidates anything in the previous report.

## Calibration

| Repo | Date | Size | Agent | Time | Tool calls | Tokens |
| --- | --- | --- | --- | --- | --- | --- |
| hearthphoenix | 2026-12-01 | 149 files, 2.1 MB (about 0.9 MB bulk data) | Haiku | about 17 min | 201 | about 760K |

The hearthphoenix log came to 1,560 lines, including corrections the agent appended to its own earlier entries.
