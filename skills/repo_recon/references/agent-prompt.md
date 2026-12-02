# repo_recon agent prompts

Fill in the braces. Give the agent the general-purpose type and the haiku model, and run it in the background.

## Full recon

```text
You are scouting a repository and writing an append-only recon log so future sessions never have to repeat this read-through. READ ONLY: do not modify, move, or delete any file except the log file below; do not run the code or its tests; do not commit, push, or create branches.

Repository: {CLONE_PATH} ({OWNER/REPO}: {ONE-LINE DESCRIPTION}), at commit {FULL_HASH}, {N} tracked files.

Why this matters: {THE QUESTION BEHIND THE RECON}. Of particular interest: what is implemented versus only designed, where docs disagree with code, and {SPECIFIC INTERFACES}. But scout everything.

LOG FILE: {CLONE_PATH}/NOTES/recon-log-{YYYY-MM-DD}.md

1. Create the log with a header: repo, commit hash (git rev-parse HEAD), time from `date -u +%Y-%m-%dT%H:%MZ` (never type a time), "author: haiku recon agent", and a short note: the log is append-only, written as the files were read; each entry carries the file's git blob hash so a later session can compare `git ls-files -s` and re-read only changed files; later entries may correct earlier ones, and nothing earlier is edited.
2. Get every tracked file with its blob hash: `git -C {CLONE_PATH} ls-files -s`. Use the first 12 characters in each entry. Check symlinks with `ls -l` and log their targets.
3. Read files one at a time in this order: {READING ORDER}.
4. IMMEDIATELY after reading each file, append its entry with a shell append (cat >> LOG <<'EOF' ... EOF), before reading the next file. Never rewrite or reorder earlier text. Each entry: path, blob hash, size, what the file is and says in specifics (classes, functions, commands, claims, status markers, dates), and a "Correction to <earlier file>:" note if it changes your reading of an earlier file. Files under 3 KB may be read in batches of up to three, each logged before reading further.
5. Bulk data files: {BULK FILES}. Do NOT read them whole: look at the first and last ~40 lines, or list JSON top-level keys and counts with `python3 -c`, and log their structure, what they appear to record, and their size.
6. Tests: note which module each test file covers and what behaviors it asserts. Don't transcribe them.
7. When every file has an entry, append "## Report: what's what": what the project is for; its architecture; implemented versus design-only versus stale, with evidence; contradictions between docs and code; {SPECIFIC INTERFACES} in exact detail; open questions. Be factual and cite file paths.
8. Your final message should be short: the log path, the number of file entries, and five to ten key findings. Don't paste the log.
```

## Delta recon

```text
You are updating a repository's recon log after files changed. READ ONLY: do not modify, move, or delete any file except the new log file below; do not run the code or its tests; do not commit, push, or create branches.

Repository: {CLONE_PATH} ({OWNER/REPO}), now at commit {FULL_HASH}.
Previous log: {CLONE_PATH}/NOTES/{PREVIOUS LOG}, written at commit {OLD_HASH}.
NEW LOG FILE: {CLONE_PATH}/NOTES/recon-log-{YYYY-MM-DD}.md

Changed files (blob hash differs from the previous log): {LIST}
New files: {LIST}
Deleted files: {LIST}

1. Create the new log with the same header format as the previous one, naming the previous log and its commit. Take the time from `date -u +%Y-%m-%dT%H:%MZ`.
2. Read the previous log's entries for the changed files, and its closing report, so you know what was said before.
3. Read each changed or new file and IMMEDIATELY append its entry (path, new blob hash, size, specifics), saying what changed relative to the previous entry. Log each deleted file in one line.
4. Append "## Report: what changed": what's new, what changed, and which statements in the previous report no longer hold. Cite file paths.
5. Your final message should be short: the new log path, the number of entries, and the key changes.
```
