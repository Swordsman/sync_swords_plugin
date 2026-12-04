---
name: taught_patterns
description: "Clever, reusable engineering patterns Joe has taught or pointed out, one entry per pattern with when to use it and where it came from. Use whenever clever code happens, to persist it as knowledge. Also use before designing a tool, script, agent workflow or file format, when choosing how to hand data between programs or models, when something needs syncing or versioning, and whenever Joe teaches a new trick (add it here the same day). Meant to grow into an automatic 'did you consider…' injector."
---

# Patterns Joe has taught

Each entry: **the pattern**, *when it applies*, how, and its source. Add new ones at the top of their
section the day Joe teaches them, in his words where possible. Keep entries short and checkable.
Facts and rules about *how to work with Joe* live in the Cloud Session Anchor doc; this file is for
*engineering technique*.

## Handing data to programs and models

- **Premature truncation is the root of all evil.** *Any step that reads, passes on, or caps information:
  extraction, summaries, map cards, display slices, parsers, output limits.* Never treat cut or unprocessed
  information as understood. Chunk it; or have an agent read all of it and write a digest that is complete for the
  purpose; or say plainly that you have not processed it. Trust a digest only with a guarantee it is current (a
  content hash of what it summarizes). On the output side: don't send `max_tokens` unless the API requires it, and when it must be sent, set it
  LARGE (the model's maximum): "max tokens is MAX tokens, it's a limit, not a mandate that they MUST use an
  amount" (Joe, 2026-12-02); it also covers a reasoning model's thinking. Check whether a provider defaults
  to a small cap when none is sent; always check `finish_reason` and treat a cut-off answer as a failure; parsers must reject,
  not quietly drop, anything beyond what they keep (a second JSON object, a seventh note). Found 2026-12-02: a
  transcript extractor kept only the last text block per turn and silently lost 15% of every reply. "Never treat
  unprocessed info as being processed without a reasonably reliable guarantee." (Joe, 2026-12-02)
- **Build prompts from shared parts, one idea per file.** *Whenever two prompts would share text (labeler
  and selector, writer and checker, every role in a pipeline).* Keep each idea in its own part file and
  compose each role from a list of part names; parts can include parts. A missing part is an error, never
  an empty string. Hand copies drift. "A lot of these prompts share a lot of common text, so why don't you
  just partition stuff into parts and load in the parts that go with each prompt." (Joe, 2026-12-02;
  agent-web `design/selective-context/sim/prompts/compose.py`)
- **Say whether a list is exact or illustrative.** *Any list in a prompt, spec or instruction.* A comma
  list is ambiguous: it can mean "exactly these" or "things like these". Exact and only these items:
  ```exact-list
  - item A
  - item B
  ```
  Kinds of things like these: `this/that/other-stuff/etc (or anything similar)`. (Joe, 2026-12-02)
- **The work is the point, not how it looks.** *Everything: thinking, code, answers, instructions for people or models.* Spend the effort on whether it's correct and good. How it looks isn't a factor at all, except in frontend work (Joe, 2026-12-02). For instructions: Say what to do,
  in as few words as it takes; no backstory, no character bible, no padding that only makes it look thorough.
  Write for the reader doing the task, never for an evaluator skimming for "looks good". The picker prompt
  is one question: "Which earlier turns would you need in front of you to reply to the last message?"
  (Joe, 2026-12-02: "your thinking process needs to focus more on actual quality and correctness")
- **Talk to a model like a person, then tell it how to shape its output.** *Every prompt you write for an LLM:
  labelers, selectors, compressors, judges, drones, subagents.* An LLM approximates the mind whose writing it
  learned from, so address it as you'd brief a capable colleague: what we're doing, why it matters, the real
  situation, what good judgment looks like here; only then the output shape. Think like a person, answer to a
  schema: the output still conforms exactly to a format we specify (any format: JSON, tagged sections, one item
  per line, an s-expression), never free prose unless prose is what we asked for. Don't pre-decide what only
  the content can decide ("at most 6 notes, under 20 words"): say what makes an item worth including and what
  to leave out, and let the content set the count. Avoiding noise by capping throws the baby out with the
  bathwater; "we need to be smarter and more precise about how the prompts are written" (Joe, 2026-12-02).
  Never open with "You are a
  component / you label X for a system / do exactly as instructed": cast as a dumb part, it performs like one.
  "If we needed an approximation for code, we would use code. The reason why we use LLMs is because we need to
  stand in for human intelligence... The whole element of human-like intelligence is the fucking point."
  (Joe, 2026-12-02, agent-web selection simulations) System One models (Jev) differ: follow TypeSafe's docs
  (content in state, the judgment in instructions, criteria for subtle boundaries).
- **Validate what comes back; when it fails, pick a repair strategy, don't just give up or loop.** *Any LLM
  output that must meet a schema.* Ask "should we validate this?" (code makes it cheap, so usually yes). The
  interesting question is what to do when it fails. Options, mix and match, all configurable: (0) repair in
  code when the defect is mechanical (tolerant parse, strip a trailing object); (1) same request, same model,
  again (sampling alone often fixes it); (2) same request, different model; (3) a follow-up attempt that is
  shown the bad output, and several earlier rounds if useful, told it didn't conform, and asked to work out
  why and help, by the same or a different model. In a follow-up, the target can be the output (produce a
  conforming version) or the prompt (find what in the instructions caused it). Build iteratively on what
  didn't work rather than repeating blind. "You actually have quite a bit of room for a variety of strategies
  on how to correct nonconformant output." (Joe, 2026-12-02)
- **Give a System One model labels, never positions.** *Any Jev question about part of a text: a sentence, a
  turn, a line.* Jev isn't autoregressive, so it can't count: "turn 24 in the map" or "the third sentence" makes
  it find things by position. Put the whole text in state, one unit per line, each with a visible label, and
  ask about the label:
  ```
  (USER MSG 001:004)
  001:000: does this look infected to you?
  001:001: because it looks infected to me.
  (ASSISTANT MSG 002:002)
  002:000: That's a potato.
  ```
  then "Does replying to MSG 007 depend on line 002:000?". Measured later (forward8, 2026-12-03): addressing by
  label alone stayed unreliable; quoting the labeled unit in the question with its labels ("For the sentence:
  '💀Then who was phone?💀', ...") fixed it. Keep the labels in state and quote the labeled unit in the question.
  (Joe, 2026-12-02; agent-web sim `run_jev_units.py forward2`, which lifted missed turns from rank 12 to 3 and
  25 to 20 on its first targets.)
- **Give a typed judge an escape hatch, and route on it.** *Any Choice or yes/no question to Jev (or any
  classifier that cannot write).* Ask first whether a listed answer is good, a better answer exists that is not
  listed, there is not enough information, or the question does not apply; read the pick only on the first,
  grow the answer set on the second, fetch context on the third, drop the question on the fourth. Where a
  yes/no might hide doubt, ask it on a five-way scale too. "A way for jev to say 'I know that there is a better
  answer to this question, but I'm effectively mute, so I need to ring a bell and call in someone who can expand
  my answer set', ideally in a way that contributes to resiliency of the system as a whole, in the long term."
  Measured: the four-way gate matched 11 of 12 known cases, a yes/no gate 6. Code: jev-toolkit `jevgate.py`.
  (Joe, 2026-11-17, sentence-slice)
- **A single-step judge can't imagine; chain the steps instead.** *Any Jev (System One) question, and any
  question whose answer needs a scenario played out.* Imagining is multi-step evaluation of a scenario ("would
  the reply go wrong without this?" means: picture the reply, picture it without the passage, compare). Jev is
  single-step by definition, so a question like that can't be made to work by wording or criteria.
  Test: if answering means producing something that isn't in state, it isn't one step. "You can't get
  multistep out of single step except by chaining." (Joe, 2026-12-04, agent-web selection simulations, after
  every "is this needed for the reply" variant tied recency)
- **Jev translates language into values; code does the reasoning.** *Designing any Jev pipeline.* Think
  Curry-Howard-Lambek: Jev maps natural language to formal facts (predicates, labels, levels), and since formal
  logic is math is code, every step after that is code. So write the decision as a formula in code first, find
  the atoms only language can supply, and ask Jev exactly those: precise, closed questions whose answers are
  values to compute on. Where an answer depends on other answers, the chaining is code, not an LLM: an LLM
  precompute step "doesn't work for us here and actually just gives us more work to handle". "Jev mostly should
  be NL→code, like a translator for CHL... from lambek-1 (Natural Language) to lambek-2 (Formal Logic)... we can
  extract what we need via jev and let the code handle the rest." (Joe, 2026-12-04, agent-web selection
  simulations)
- **When you control the generator, generate the structure and render the text.** *Any LLM output that will
  later need extracting, tagging, summarizing or checking against itself.* Don't extract structure from text a
  model wrote, and don't have it annotate its own text alongside: both can drift from the text. Have the model
  write only the deconstructed form (with its sentences as string literals inside it) and build what the user
  sees from that in code. The two can't disagree, because one is computed from the other; nothing is left to
  check for fidelity. Extraction (Jev plus code) is only for text you don't generate, such as the user's
  messages. Also treat a conversation as a code file and compile it incrementally: message 1 has no context and
  is evaluated alone; each next message is evaluated against the code form of everything before it, never the
  raw text. (Joe, 2026-12-04, agent-web selective context; my first answer, inline tags, still left two copies)
- **One agent per natural unit; the reader decides how to split it.** *Fanning work out to subagents (a PR,
  a file, a document, a session).* Give each agent a whole unit plus the goal and the output contract, and let
  it choose how to read. Slicing by line count imposes a structure on data you haven't read: "you really have
  no way of knowing what parts of any particular PR are going to be interconnected or depend on eachother
  without reading them yourself in advance, which would defeat the purpose of using subagents." (Joe,
  2026-11-09, PR review crew)
- **Code moves the data; only results reach the context.** *Bulk data that must outlive a session.* Keep
  it in an artifact db that scripts read and write (lsdb), not in memory files or per-item tool calls; memory
  holds only where the store is and when to query it. "You can utilize it via code instead of having to burn
  tokens on every single I/O operation." (Joe, 2026-11-05, lsdb)
- **Line-numbered edits instead of handwritten diffs.** *When a model must edit files.* Prefix every
  line with its number (`nl -ba -s': ' file`), ask for "replace lines A–B with …", have each edit quote
  line A so drift fails loudly, apply bottom-up so numbers stay valid, refuse overlaps. Handwritten
  unified diffs from models rarely apply. (2026-11-01, drone_uav)
- **Collision-proof markers: plain if safe, token if not, grow if stuck.** *Any delimiter format whose
  content might contain the delimiter (like MIME boundaries).* Scan the content first; use plain markers
  if they don't occur; otherwise suffix a token from hash(random bytes + time) and regenerate until absent;
  after N tries, lengthen the token each pass so it can't loop forever. Make grow-vs-fail configurable.
  (2026-11-01, drone_uav)
- **Content travels by file or stdin, never argv.** *Passing prompts, bodies, transcripts to a child
  process.* One argument over 128 KiB fails exec (E2BIG) and argv shows in `ps`. Use files, stdin or
  `--data-binary @-`; close stdin of children that read it. (2026-10-13, winnow/ds)
- **One call when it fits; a loop only when it doesn't.** *Running a tool or model over a whole input (a
  transcript to winnow, a document to review).* If the whole input fits in one context, send it in one call,
  the way the tool's own docs call "the usual" path, and check the result in code; streaming per turn or per
  item is for live, in-flight use. Seen 2026-12-02: a per-exchange winnow loop would have made 156 sequential
  calls; Joe's one-shot request ("here's the spec ... here's the conversation") made one, in 117 s, and the
  result needed only mechanical repairs. Read a tool's recommended path before building around it.
- **Combine the calls, offload the weight.** *Any agent step that reads many files.* Plan all the reads,
  bundle them into one input, and send it to a cheap strong model (DeepSeek pro, max thinking) in a
  detached job that streams every artifact to disk; a watcher hands the coordinator only a digest.
  Every tool call by the coordinator re-sends its whole context. (2026-11-01, drone_uav)
- **Strip the envelope before a model reads a log.** *Feeding session logs to models.* Text only; drop
  ids, tool calls, results, thinking, and messages not written by the person (origin.kind). (2026-10-13)

- **The turn map: re-anchor a whole conversation in one pass.** *When recall across a long context matters
  (handoffs, audits, "did we lose anything").* Ask: list every turn, one sentence per user turn, one per
  assistant turn. It forces a global sweep and leaves ordered anchors in the recency zone, so every part of
  the context window becomes reachable through its neighbors and the summaries' concepts. On demand (skill or
  hook), never in a system prompt; repeat as often as needed. (Joe, 2026-11-01)
- **Ask the model what's bothering it.** *A model seems disoriented or its quality drops (context rot).* Ask
  whether anything feels paradoxical, worrying, confusing or unsaid, anywhere in its context; dismiss the
  non-issues; it settles the rest itself. (Joe, found with Kimi)
- **The agent that lived it writes the record.** *Handoffs and session summaries.* Don't re-extract a
  transcript from outside turn by turn; the live agent maps its own context and writes it in one pass.
  (2026-11-01)

## Defaults, options and failure

- **Never rewrite a running shell script in place.** *Editing any script that may be running (a waiter, a
  daemon, a hook).* Bash reads scripts piece by piece as it runs, so an in-place rewrite makes a running copy
  execute fragments of the new file at the old offset. It happened 2026-12-02: a `bgrun wait` ran junk and
  clobbered a finished job's record. Write a temp file and rename it over the original (a running process keeps
  the old file), and wrap long-lived scripts in `main() { ...; }; main "$@"; exit` so bash parses them whole.
  Python, by contrast, compiles the whole file at start.
- **Never sit blind behind a long job: start detached, watch 30 seconds, release.** *Any command that might
  run longer than about 30 seconds (model calls, labeling runs, builds, test suites, smoke tests across
  several providers).* `scripts/bgrun.sh start NAME -- CMD` runs it detached with its output in a log file,
  waits up to 30 s, then prints either the result or "still running" plus the last lines; then
  `scripts/bgrun.sh wait NAME` as a background tool call, so its exit is the notification. Or background
  from the start. Never pipe a long job into `head` (the closed pipe kills it). For incremental output, run
  `bgrun.sh progress NAME 60` under the Monitor tool: one summary line per interval becomes one notification.
  The emergency brake: `pause` / `cont` (freeze and thaw with all state kept), `stop`, then fix things and
  `resume` (same command again). Make long jobs checkpoint so a resume loses only in-flight work: append each
  finished item to the output file as it lands, and skip finished items on start. "Suspend/save your current
  progress so we can resume from where you're at if we realize from looking at the incremental output that
  something doesn't look right." (Joe, 2026-12-02) "Use a wrapper for any tasks
  that could take longer than like 30 seconds and have it release you after 30 seconds with the task still
  running in the background so that you don't get trapped without any visibility on long running tasks."
  (Joe, 2026-12-02, agent-web simulations)
- **Code for what code can do; inference only for what it can't.** *Every step of a pipeline or analysis.*
  Counting, parsing, scoring, sweeping thresholds, diffing, voting, formatting: code. Judgments over meaning:
  a model (Jev first if it is a typed judgment). "Use code for tasks which can be handled with code, inference
  is for things which code can't do." (Joe, 2026-12-02) Related: every LLM rescue comes back as code.
- **Watch every delegated agent on a clock: check at 5 minutes, presume dead at 12.** *Drones, subagents,
  any detached job.* "If an agent takes more than 5 minutes to respond, you should check on it; after 12
  minutes of no response, it probably got stuck / died." At 12 minutes start a second copy (a faster model is
  fine) and take whichever answer passes its checks; never wait on one long job. Three long-thinking drones
  died together on one connection reset the day this was taught. (Joe, 2026-11-17, build sprint)
- **Test alternatives lazily.** *Choosing among options that might suit different models or inputs (output
  formats, prompts, providers).* Start each case on a default and try alternatives only where the default
  fails; record what worked per case, and let the default follow the record. An upfront grid spends on
  combinations that never needed testing. (Joe, 2026-12-02: "we could evaluate which formats get the best
  results for various models lazily, just testing alternatives when we find that one doesn't work")
- **Configurable behavior, fail-fast default, never hardcoded policy.** *Any behavior with reasonable
  alternatives.* Offer the choice (flag, env var); default to the fail-loud option (all-or-nothing).
  "We build in guardrails, but we don't try to be people's parents." (2026-11-01)
- **Synchronization, in order of preference.** *Anything with two copies.* 1. design it away; 2. automate
  it with automatic, loud staleness detection; 3. stop and discuss. Two hand-synced copies is never the
  answer. (2026-10-15)
- **Times are expressions over a source, never literals.** *Any code or data with a timestamp.* `date -u`,
  `stat`, transcript or git times; a typed "now" drifts. Back it with a check (the timecheck hook).
  (2026-10-13/15)
- **Never delete what a provider retired.** *Docs and configs for external APIs.* Keep old endpoint docs
  when new models arrive; providers restore endpoints (DeepSeek restored V4 Pro). (2026-10-15)

## Structure

- **Every LLM rescue comes back as code or a Jev question.** *Whenever a model steps in to fix, fill or decide
  something by hand.* Let the LLM handle a kind of problem once; key its fix by the problem's signature and
  store it as a rule (code, or a typed Jev question) that is admitted only after its fixtures pass, so the same
  kind is handled procedurally from then on. Measure the share of work done with no LLM call; it should only
  rise. "Iteratively reducing the reliance on llms until the entire system is fast, cheap, largely
  deterministic, and reliably intelligent, so llms would be used when creativity is required, but all work
  requiring deterministic rigor would be handled in an efficiently procedural manner." Built that day as the
  sea-of-nodes expander and repair book, and as answer growth in the sentence-slice prototype (Swordsman/
  prototypes-scratchpad). (Joe, 2026-11-17)
- **Plan everything first, so the questions come first.** *Before any build or multi-step job, above all one the
  user hands off.* Plan the whole thing from the start, before beginning, "so nearly all questions can be
  anticipated and ideally frontloaded instead of interspersed throughout the build process"; planning first also
  gives far better perspective before starting. Then hold off only on one-way actions: decide the rest, write the
  decisions you weren't sure about down for the user's later review, checkpoint and stage where it's smart, and
  save questions for the places they matter. (Joe, 2026-11-16, handing off a build)
- **Smallest set of questions that answers the most.** *Whenever a task has many open questions or decisions
  (scoping, design, debugging, triage), before asking anyone anything or investigating item by item.* When in
  doubt, first work out the smallest number of questions that answer the most, and focus on those first; look
  for the answers that keep on giving. Example: scoping a memory pack for another person, one pair of questions
  asked of every line of memory (what is it about: general method, a particular tool, a particular project, or
  the person themselves; and does it tell the reader to do something?) settled which lines go in the pack,
  which project instructions to report, and which lines are personal, all at once, instead of a separate
  decision for every file. (Joe, 2026-11-14, memory pack)
- **Write the page once: a thin loader over its data.** *Any artifact that shows stored data.* Everything it
  shows lives in the db and renders live, so new content never needs a republish. Reads must work without
  knowing any names (a catalog the page lists, and an explanation on the page), and the page can double as a
  channel to the agent (an inbox the user writes, a dashboard the agent writes). (Joe, 2026-11-05, lsdb page)
- **A router plus "." sub-files.** *A subject too big for one memory or skill file.* The router carries the
  real trigger and says when to open each numbered sub-file; sub-files get the description "." so they don't
  clutter the listing, since they're only reached through the router. (Joe, 2026-11-05, hooks memory)
- **Protected lines plus an edit policy.** *Instruction files that both a person and an agent edit.* Mark the
  lines that must never change (`!lock`); every other line is open to curation under a written policy saying
  what must survive it. (Joe, 2026-11-05)
- **Retire a word that keeps getting conflated.** *A term that has caused misunderstandings more than once.*
  Narrowing its meaning isn't enough if people (and models) keep stretching it; rename the thing to a plain
  word, keep the old name as a deprecated alias for one release, and record why. winnow's "fold" (narrowed
  2026-10-13, still conflated with checking) became replay + check (Joe, 2026-12-02: "that word has caused a
  lot of chaos and mayhem plenty of times in the past, it gets conflated far too easily").
- **One name per job; split conflated features into modules behind one front door.** *When a word means
  several things.* winnow's "fold" became fold / frontier / digest scripts behind `wno.py`. (2026-10-13)
- **Logic chains, not scores.** *Tracking belief or confidence.* "Assuming X, we infer Y, so Y holds so
  long as X holds": premises (all needed) and reasons (one enough), cascading when a premise falls.
  Hypotheses (blame included) stay claims until shown. (2026-10-13, winnow basis)
- **Derive behavior from the authoritative docs.** *API clients.* Generate call behavior from the
  provider's docs, track doc locations to code with a dependency map, regenerate only what a doc change
  touches. (2026-10-15, direction for provider-api-library)
- **Independent switches for independent concerns.** *Features with different cost/size/audience.*
  littlewing's raw and wno recording modes, each with its own storage. (2026-10-13)

## Reuse and invalidation

- **Reuse a result while its inputs are provably unchanged; on change, redo only the delta.** *Any derived result: a search that found nothing, a Jev or LLM judgment, a review verdict, a summary, a build, a test run, an eval score.* Key each result by fingerprints of everything it depends on: the data's state (commit hash, content hash, ETag, version number, hash of an installed list), the question asked, and the method and its version. Re-check by comparing fingerprints, which is cheap: a match carries the result forward; a mismatch recomputes only what the change touches. Timers are only the fallback for inputs with no fingerprint (open web search), and the record says so. Past negatives work this way: "we checked these repos yesterday and nothing there resolved it; nothing in them changed since; so nothing there resolves it today." Existence questions are one-sided: a found solution proves yes, while a no is reported as what was checked, where, when and how. "It's a general principle, not just a fix for this specific situation." (Joe, 2026-11-12, strategy picker) Related: logic chains (cascade when a premise falls), synchronization (loud staleness detection).
- **Existence questions have three outcomes, each recorded as state with receipts; judge near-solutions against the requirement, not perfection.** *Any "has this been solved / can this be solved" question.* (1) Proven yes: show the witness itself with citations to where it is shown to work, fingerprinted, since a yes can go stale too. (2) Proven no: a logic or math proof holds for everyone, but only for the exact question as stated; list its premises, because a premise the real requirement does not need means the proof does not transfer, and an assumed premise points at what to drop. (3) Unproven: the search log (what, where, when, how). Search both ways: for solutions and for known impossibility results or bounds. Perfection can be provably unattainable while a 99.99999% solution exists, so state a tolerance and ask whether a candidate meets it; the tolerance is the owner's decision. "If we have hard proof of a no in hand, then obviously we can extend that no to everyone else, for the exact question as stated, so long as it's stated properly." (Joe, 2026-11-12)
- **State and receipts, never grades.** *Recording trust, validity or confidence in any claim.* "A grade is a score, a score is a fuzzy description of an unfuzzy thing." Record each claim as a graph node cited to an exact source span; record what supports and what depends on what; let models only propose nodes and edges, and let code verify spans and compute conclusions, so every conclusion traces to its receipts. "Checked by another model" is just another assertion. (Joe, 2026-11-12)

## Toward an injector

Later: index entries by trigger ("delimiter", "child process", "two copies", "timestamp", "model edits
files") so a hook or a SatelliteAgent can surface the matching pattern when a plan or tool call matches.
