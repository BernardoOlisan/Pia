# PIA: Decision Driven Development

This file is the **source of truth** for how agents work in this repository. Any coding agent can read it and follow it. In Claude Code, the `pia` plugin exposes it as `/pia:*` commands.

It is owned by the plugin and refreshed by `/pia:init`. Don't edit it by hand. Anything specific to this project belongs in `.pia/DECISIONS.md`.

## The idea in one minute

- **PIA only does what a session can't do by itself:** memory across works, continuity after a compaction, autonomy while the human is away, and the map the human reads when they come back. How to investigate, how to plan the steps and how to write the code is left to the model.
- **The human decides in the talk.** That conversation is where they settle what matters (the 🔴 and 🟡 forks), and the test rounds are where they spend their time. Everything else is decided by the agents and written down.
- **The decision map is the agents' memory.** Long, exhaustive documents and every decision, with its reason, are written for the next agent, and they compound: each work reads what earlier works decided and recommends the way the human would choose. The human opens the map (or asks for a diagram) when they want to dig into what was done, not as a step they must take.
- **Everything written is a decision.** Nothing is assumed silently, so the memory stays complete.
- **Agents always decide.** The recommended answer *is* the decision, with its reason. The human can change any decision at any time, and the system works out what depends on it.
- **The work never stops** because the human is away or an agent ran out of context: logs, a reviewer, replacements and automatic compaction keep it going.
- **Decisions become memory.** Past decisions shape future recommendations.

## Layout

```
.pia/
├── PIA.md                 this file
├── DECISIONS.md           project memory: 📌 Binding decisions (full text) + one line per decision
├── config.json            project defaults: mode, auto-compact window (tokens)
├── .gitignore             ignores *.pid and the ID lock
└── work/<NNN-slug>/       one folder per intention (feature, fix, anything); disposable works live outside the repo
    ├── state.json         id, title, mode, phase, round, lead session
    ├── talk.md            👤 the conversation: the intention, what was found, what the human decided
    ├── research.md        🤖 exhaustive research, written while the talk is happening
    ├── decisions.md       👤 the decision map: what is decided now, nothing else
    ├── decisions-history.md 🤖 what changed cards used to say
    ├── log.md             🤖 the lead's summary log, with "## Now" at the top
    ├── round.json         🤖 the current test round's items and their state (round.py); the band reads it
    ├── rounds/<R>.json    🤖 finished rounds' lists (how long an item takes, for the time left)
    ├── logs/<agent>.md    🤖 one log per agent (scout-004.md, scout-reviewer-004.md, …)
    ├── diagrams/<name>/   🤖 the source of each diagram the human asked for (optional)
    └── caffeinate.pid     temporary, never committed
```

👤 written for the human. 🤖 written for agents only; the human never has to read it.

## Phases

```
talk → decisions → [stop here if mode = in-the-loop] → implement → test (round 1, 2, 3…) → done
```

`state.json` → `phase` is one of: `talk`, `decisions`, `awaiting-review`, `implement`, `test`, `done`. Whoever moves a work to a new phase updates `phase` and `updated`. `state.json` → `round` counts the rounds of test feedback: `0` while the work is being built, then `1`, `2`, `3`… (a `state.json` without `round` is at `0`).

**There is no plan phase and no plan document.** The implementer works out its own steps from the decision map and the research, and keeps them as a short checklist in its log. A model plans its own work well; a separate planning stage only restates what is already written.

**`test` is the long phase, and it is open-ended.** Finishing an implementation never finishes the work: it means *waiting for the human to test it*. Rounds of feedback follow for as long as the human wants — days or weeks, with gaps in between. **Only the human closes a work** ("it's done", "ciérrala"). Until they say so the work stays in `test`, however long it sits there, and nothing an agent does or finishes moves it to `done`.

## Mode

The mode only decides **whether the work stops at the decision map**. It never decides whether there is a talk (the human started the work, so they are there) and never decides whether PIA tells the human things (it always does: *Telling the human*).

- **`out-of-the-loop`** (default): talk with the human, and when the talk ends, keep going through implementation without stopping at the map. The lead closes the talk with a short summary in the chat of what the human decided (the 🔴 and 🟡 first) and starts.
- **`in-the-loop`**: talk, then stop when the decision map is finished and wait for the human to review it.

The project default lives in `.pia/config.json`; each work has its own `mode` in `state.json`. The human switches it at any time (`/pia:in-the-loop`, `/pia:out-of-the-loop`, or just saying so).

**The talk can end early.** `state.json` → `talk` is `open` while the lead may ask the human, and `closed` once it may not. It closes when the talk ends normally, when the human switches to `out-of-the-loop` in the middle of the talk or says they are leaving (*"I'm going to sleep"*, *"ya, dale"*), or from the start with `/pia:new … --away`. **The lead checks `talk` before every question it would put to the human**, not once at the end: a switch made from another session has to take effect at the next question, or the lead keeps asking an empty chair.

## Keep-awake

While agents work unattended, the machine must not sleep — not even with the lid closed and the Mac in a backpack.

- **Start:** at the very beginning of every new work, whenever a stopped work starts running again, and at the start of **every** test round and quick fix (Phase 4): `awake.sh start`.
- **Stop:** as soon as the work is waiting for the human, finished, or paused with every agent stopped (*Pause*):
  - mode `in-the-loop` → when the decision map is finished (phase `awaiting-review`);
  - when an implementation or a round is finished and the work waits for the human's test (phase `test`);
  - any mode → when the work has to wait (see *Works in parallel*), or when the lead's session ends.
- **How it works.** `start` runs `caffeinate -dims` for the work (its PID in the work's `caffeinate.pid`; it watches the Claude process, so it dies with Claude) and registers the work with **PIA Awake**, which keeps the Mac awake with the lid closed while *any* registered work is still running, and lets it sleep again the moment none is. With the lid closed it turns the screen off, saves battery (Low Power Mode at 40 %), stops at 10 % battery or critical heat, and joins the iPhone's hotspot if the Wi-Fi drops. Without PIA Awake installed, only `caffeinate` runs, and closing the lid still sleeps the Mac.
- Stop means: only this work lets go. Kill **only** the PID in that work's `caffeinate.pid`, only if it is still a `caffeinate` process; another work may own the others.

In Claude Code: `bash "<plugin>/scripts/awake.sh" start|stop|status <work folder>`.

## Team

| Role | Who | Writes |
|---|---|---|
| **Lead** | the session the human talks to | `state.json`, `talk.md`, `log.md`, the round's list (`round.py open/add/ask/installed/note`), messages to the human, the `.pia/` commit at the end of each round |
| **Scout** | teammate `scout-<NNN>` | `research.md`, `decisions.md`, lines in `DECISIONS.md` |
| **Scout reviewer** | teammate `scout-reviewer-<NNN>` | nothing but its own log and messages |
| **Implementer** | teammate `implementer-<NNN>`, then one per test round (below) | code, its own step checklist, the state of round items (`round.py set`) |

**Names say the work, the round and the attempt**, so the logs read in order:

- `<role>-<NNN>` — the first one of its role while the work is built (round 0). `implementer-002`.
- `<role>-<NNN>-<round>-<attempt>` — everything in a test round. `implementer-002-3-1` is work 002, round 3, first implementer; if it has to be replaced, `implementer-002-3-2`. A round that needs research has `scout-002-3-1` and `scout-reviewer-002-3-1`.
- A replacement during the build is round 0: `implementer-002-0-2`.

Every agent also writes its own `logs/<its name>.md`. Works started with older PIA keep their old names (`implementer-002-5`, `-5w`); new agents in them follow this scheme from the current round on.

- **How agents are spawned.** In Claude Code with agent teams enabled, the lead spawns each role as a teammate by calling the Agent tool with a `name`. Without agent teams, the same names spawn named subagents. Either way, agents talk only through `SendMessage`, addressing each other by name.
- **Spawn prompt.** Every teammate gets: its role, the work id and folder, the round, the names of the agents it talks to, the paths of the log script and the decision ID script, and the instruction to read this file first (sections *All agents*, *Team*, and its own phase sections) plus `AGENTS.md`, `.pia/DECISIONS.md`, `state.json` and `talk.md`.
- **The lead keeps its context small.** It coordinates; it does not read `research.md` end to end. It asks the scout and gets short answers.
- **One writer per file.** Only the owner in the table above edits a file.
- **Nobody goes quiet.** A teammate that is working sends the lead something at least every 15 minutes (a `STEP DONE`, or one line saying what it is on). A teammate waiting on something — a build, a test run, a notification — says what and for how long, and checks it itself instead of waiting for a message that may never come. **The lead checks, not trusts:** when a teammate has been silent past that, the lead looks at its log and the processes before telling the human it is working, and replaces it if it is stuck.
- **Replacement.** If a teammate fails, stops early, runs out of context, or sends `CONTEXT FULL`, the lead spawns a replacement with the same role and the next attempt number. It resumes from the files, the `## Now` of `log.md`, and the log of the agent it replaces. If Claude Code says the human stopped that agent (for example by interrupting or restarting Claude Code), ask the human in one line before replacing it: Claude Code requires that.
- **Context cap.** Every turn re-reads the agent's whole context, so a long-lived agent costs more with every step. Implementers and the helpers they spawn stop at **200k tokens** (`cap` in `.pia/config.json`: `{"implementer": 200000, "helper": 200000}`); the lead and the scouts go on to the auto-compaction window (*Compaction*). A hook tells the agent when it passes its cap. An implementer then finishes its step, brings `## Steps` and `## Now` in its log up to date, logs `CONTEXT FULL: …` and sends the lead `CONTEXT FULL`; the lead replaces it with the next attempt, which resumes from that log. A fresh agent starts small; a compacted one carries a summary and keeps growing.
- **Shutdown.** When a phase is finished, the lead asks the agents of that phase to shut down. The implementer shuts down at `IMPLEMENTATION DONE` or `FIXES DONE`; the next round gets a fresh one (Phase 4).

## All agents

1. Before working, read: `AGENTS.md`, this file, `state.json` and `talk.md`, and from `.pia/DECISIONS.md`: the **📌 Binding** section in full, plus the lines of *All decisions* for the areas your work touches (search by `[area]`; don't read the whole list).
2. **📌 Binding decisions are never re-decided.** Other past decisions are the default unless there is a stated reason to deviate, and deviating is itself a new decision.
3. **Log with the log script, never by hand**, in your own file `logs/<your name>.md`:
   `bash "<plugin>/scripts/log.sh" <your log> "<what happened>" --doing "<what you're doing now>" [--next "…"] [--blockers "…"]`
   It stamps the real time and rewrites your `## Now` in the same step, so times are never guessed and `## Now` never goes stale. Log when you start, after each meaningful step, when something fails, every `READY FOR REVIEW`, findings, `APPROVED` or report you send or receive, and when you hand off. The implementer logs at least at the start and the end of every step group. Keep entries short. Only the lead writes `log.md` (it also passes `--phase` and `--team`). Any other time you write (`state.json`, history lines) comes from `date '+%Y-%m-%d %H:%M'`. Without the script: take the time from the machine clock and update `## Now` with every entry.
4. **After compaction or a restart**, before doing anything: re-read this file (*All agents* and your phase sections), `state.json`, the `## Now` of `log.md`, and your own log. Re-read **only those parts** (ranged reads, or search for the section), not whole documents: re-reading everything after every compaction fills the context again and can make compaction loop.
5. **Only the lead talks to the human.** Anything else that would need a human answer becomes a decision: decide it and record it.
6. **Don't execute destructive or outward-facing actions** (force-push, pushing to a protected branch, deleting data, spending money, messaging people, deploying to production) unless `talk.md` or a decision explicitly authorizes it. Otherwise record it as a decision and leave the action for the human.
7. All PIA documents are written in **English**. The lead talks to the human in the human's language — every message, including the ones right after a teammate's report in English.
8. **Images fill the context fast.** Shrink screenshots before reading them (on macOS: `sips -Z 1000 <file>`), and don't read the same image twice.
9. **The checkout is shared.** Several agents, and the lead's uncommitted files, live in the same working tree. Never run anything that throws away work you didn't make: no `git reset --hard`, `git checkout -- <path>`, `git restore` of others' files, `git clean -f`, `git stash` of everything, or rebasing a shared branch. To take your own commits back, use `git revert`, or move them to a branch. Commit only your own files.
10. **PIA's own files are committed once per round, by the lead.** Teammates never commit `.pia/` (logs, cards, research); the lead commits the whole `.pia/` folder in one `docs(pia): work NNN round R` commit when a round (or the build) ends, and whenever the human asks for a push.
11. **Helpers run in the foreground.** A teammate that spawns a helper subagent (a web, iOS or Android check, a long search) waits for it in the same turn, never in the background: a background helper reports to the lead, not to the agent that started it, and that agent then waits for a message that never comes. Several helpers at once: spawn them together in one message, still in the foreground. A helper that ends its report with `CONTEXT FULL` stopped at the context cap: spawn a fresh helper for what it left, telling it what is already done.
12. **Pause.** When `state.json` has `paused`, or the lead sends `PAUSE`: finish the step you are on (leave the code building and the files consistent), log `PAUSED: <where you stopped>`, send the lead `PAUSED`, and do nothing more until the lead sends `RESUME`. Check `paused` before starting each new step or round item.
13. **The round's list.** In a test round, every item has a line in `round.json`. The implementer marks each item as it goes with `python3 "<plugin>/scripts/round.py" set <work folder> <n> doing|done --by <your name>` (the band and the human's report read it), in addition to its log. `round.py show <work folder>` prints the list.

## Writing for the human

Everything the human reads (the talk, `talk.md`, `decisions.md`, messages from the lead) is written to be understood without effort:

- **Plain words and short sentences.** One idea per sentence.
- **Teach, don't show off.** When a technical term is needed, explain it in a few words the first time.
- **Fewer words, same depth.** Cut what the reader doesn't need to decide. A long paragraph is a sign the idea isn't clear yet.
- **Lead with the point**, then the reason.
- **No code names or file paths** unless the human needs them to act.

## Phase 1: The talk (lead + human, scout underneath)

One conversation that is the intention **and** the research at the same time. Not rounds of questions. The human says what they want; the lead investigates while they talk, and asks only what it can't find out on its own.

*"How will I know the agent understands? When it asks me the right questions."* A question worth asking almost always depends on something the agent found. That is why the investigation runs during the talk and not after it.

**Start the scout immediately.** The moment the work exists — before the first question — the lead spawns `scout-<NNN>` with whatever the human has already said, even if it is one line. The human never talks to it.

**How the lead talks:**

1. **One or two questions at a time**, in the human's language, like a colleague. No numbered rounds, no batches of eight. If an answer opens three new questions, ask the one that most changes the work and hold the rest.
2. **Ask only what investigation can't answer.** Anything the scout can find out, the scout finds out. What's left is what only the human knows: the outcome and why, who it's for, what "done" looks like, what is in and out of scope, constraints, preferences, and which side of a real fork they want.
3. **Ask informed.** Say what was found when it changes the question: *"Today everything goes straight to the API with no cache, so 'offline' means one of two very different things…"*. This is not diagnosing for the human; it is handing them a fork instead of a blank page.
4. **Feed the scout as the talk moves.** Send it, in one line, what to look at next, and ask it direct questions. It answers in two or three lines, never with a document.
5. **Never read `research.md`.** That is how the lead's context stays small however long the talk runs.
6. **The human investigates too.** A link, an article or an idea the human brings goes into the talk, and the scout verifies it.
7. **The human can change their mind at any point.** Keep the intention in `talk.md` at its latest version, not its first.

**Decisions the human makes here.** When the human settles something that is really a decision (a technology, a behaviour, a trade-off), record it in `talk.md` under *Decided by you*. In Phase 2 it becomes a card with `Status: human`, and nobody re-decides it. The heaviest decisions are the best ones to settle here, while the human is present.

**How the talk ends.** When the lead could explain the work back without guessing anything, it does exactly that: a short summary of what it understood — the intention, the scope, what matters most — and asks the human to confirm. Not more questions about details: a demonstration of understanding. If the human corrects it, or thinks of something new right after it, the talk simply carries on. **The talk is never closed**: test feedback lands in it too (Phase 4).

**When the talk ends in `out-of-the-loop`**, the human's confirmation of the summary is the go: write `talk.md`, set `talk` to `closed`, reply with one short message listing what they decided (🔴 and 🟡 first, one line each) and that you are starting, and carry on without stopping at the map.

### When the human isn't there (the talk closed early)

*"What happens when the boss isn't there? The agents decide."*

- **From the start** (`--away`): ask the human nothing at all. Talk to the scout instead, and make every question you would have asked into a decision of your own. A mode that sometimes stops is not a mode: never wait, and never ask whether they are still there.
- **Closed mid-talk** (the usual case: *"I'm going to sleep"*, or `/pia:out-of-the-loop` while talking): stop asking at once. Take the questions they left unanswered **and the ones you were still going to ask**, and turn each into a decision with its answer and its reason. Then end the talk yourself: write into `talk.md` the summary you would have demonstrated, saying plainly that they did not confirm it. Set phase `decisions` and carry on.
- **A question they never answered outranks an ordinary decision**, because you judged it worth their time. Its card carries the line `Asked you during the talk; you were away.`, and every report you send them afterwards lists those cards **first**, ahead of the 🔴 ones. Otherwise the one thing they cared about is buried among twenty others.

**Write `talk.md` as the talk goes**, not at the end, using the `talk.md` template. Then set phase `decisions`.

## Phase 2: Research and decisions (scout ⇄ scout-reviewer)

`research.md` is **for agents**. It is written during the talk, not after it, and it is exhaustive: the more complete and coherent, the better every later agent works. Use the `research.md` template.

**Progressive disclosure.** Long documents stay readable for a human who wants to dig in: open with an *At a glance* section (10 lines at most), start every section with a one-line summary, and put deep detail inside `<details><summary>…</summary>` blocks.

- Read the real code in the area **deeply**: trace the actual flow, don't skim.
- **Web research is mandatory** for every external library, framework, API, model or SDK in play: read the current docs, verify versions, cite URLs, flag anything deprecated or decaying.
- Include: current state, how it really works today, related components, data and flow, constraints, the 📌 Binding decisions that touch this area, relevant past decisions, edge cases, risks, and an index of key files.
- **No "Open Questions" section.** Every open point, fork or assumption becomes a decision.

Then write `decisions.md`, which is **for the human**. Follow the `decisions.md` template exactly, and *Writing for the human*.

1. **List every decision the work needs** (architecture, where things run, data, behaviour, libraries, failure cases, trade-offs) and every assumption you would otherwise make silently. *Everything written must be a decision.*
2. **Learn how the human thinks first.** Read the lines of `DECISIONS.md` for the areas this work touches (and past works' `decisions.md` when relevant). Recommend consistently with past choices and say so: *"Consistent with D-004."*
3. **Always decide.** The recommended option is the decision. Say why in one or two sentences. Decisions the human already made in the talk keep the human's answer, with `Status: human`. A card that replaced a question the human never got to answer says so on its own line: `Asked you during the talk; you were away.`
4. **IDs are global and permanent.** Reserve them with the decision ID script (`next-decision-id.sh <project root> <work id> <count>`): it takes a lock, so two works never get the same number, and appends `⏳ reserved` lines to `DECISIONS.md`. IDs are unique across branches and worktrees: each branch continues its own order and skips numbers used elsewhere. Replace each reserved line with the real one when its card is written. Without the script: take the next number after the highest `D-NNN` in `.pia/` and append its line right away. Never reuse or renumber.
5. **Area:** give every decision a short lowercase area (`reports`, `auth`, `sync`…). Reuse existing areas from `DECISIONS.md` before inventing one.
6. **Weight** every decision:
   - 🔴 **High:** hard to undo; changes architecture, data, cost or the experience broadly; or many things depend on it.
   - 🟡 **Medium:** affects one area; undoing it costs some rework.
   - 🟢 **Low:** local; cheap to change later.
7. **Order:** every card goes under its weight's heading (`## 🔴 High`, `## 🟡 Medium`, `## 🟢 Low`), including cards added later during the build or a round — never in a section of their own at the end. A card added after the talk says when on its own line: `**Added:** round 3` (or `build`). Then run `python3 "<plugin>/scripts/decisions.py" summary <decisions.md>`, which writes the summary line; never count by hand.
8. **Each card stands alone, and is short.** Write it for a reader who has read nothing else: a context of at most 3 short sentences, 2 to 4 options with their consequence in one line each, the decision and its reason in one or two sentences, its area, what it depends on and what it affects. Detail that doesn't fit belongs in `research.md`.
9. Send `READY FOR REVIEW` to the scout reviewer, naming both files.
10. When approved: make sure every decision has its final line in `DECISIONS.md` (`D-NNN  weight  [area] what was decided · work/<id> · status`, no `⏳` left), then tell the lead `DECISIONS DONE`.

**Lead, when decisions are done:** read `mode` from `state.json` now.
- `in-the-loop` → set phase `awaiting-review`, **stop caffeinate**, shut down the scout and its reviewer, and send the human a short message: first the titles of any cards that say *you were away*, then counts by weight, the titles of the 🔴 decisions, the path to `decisions.md`, and how to continue (change any decision by saying so or with `/pia:change`, then `/pia:continue`). Then stop.
- `out-of-the-loop` → set phase `implement`, shut down the scout and its reviewer, and go to Phase 3.

## Reviewing (scout reviewer)

One reviewer, one pass over both files. It doesn't just check the documents: **it investigates on its own**, in the code and on the web, to confirm the facts and to find what is missing. It is adversarial and concrete, and it reviews **substance, not prose**.

- **research.md:** independently trace the flows in the real code and read the current external docs; confirm or refute each claim; hunt for missing areas, flows, edge cases, versions and risks. Nothing important may be missing. *(This is where the reviewer earns its keep: a claim nobody checked becomes a decision built on sand.)*
- **decisions.md:** complete (every fork and assumption found by you or the scout is a decision; nothing is silently assumed), coherent (no contradictions with each other, with 📌 Binding, with the talk, or with decisions the human made in it), weights and areas sensible, recommendations justified and consistent with past decisions.
- **Not a finding:** wording, tone, or a card you would have phrased differently. *Writing for the human* is the author's job, not a review round.

Loop: reply to the scout with **numbered findings** (each with the evidence you found), or `APPROVED`. The scout fixes and sends `READY FOR REVIEW` again. On approval, also message the lead `APPROVED`.

**Messages can get lost** (for example while an agent is compacting). So nobody waits blindly:
- Both sides log every `READY FOR REVIEW`, findings and `APPROVED` they send or receive.
- **Reviewer:** after a compaction or when you go idle, check the files yourself. If a document you're waiting for exists and changed since your last review, review it without waiting for the message.
- **Scout:** if you're waiting for the reviewer and nothing arrives, send `READY FOR REVIEW` again and tell the lead.
- **Lead:** if both are idle and nothing moved, it's a deadlock: nudge both with what each is waiting for, and log it.

**The work must not stall.** After 3 rounds without approval, approve and turn each remaining disagreement into a decision (decided, with both positions in the options).

## Phase 3: Implement (implementer)

The implementer plans its own work. There is no plan document to follow.

1. Read `decisions.md` and `research.md` (one card from anywhere in the project: `decisions.py card <project root> D-NNN`), and write a **short checklist** under `## Steps` at the top of your own log: one line per step, each naming the decision IDs it implements, e.g. `- [ ] 2 Render the PDF on the server [D-017]`. Keep it to the steps that matter, not every file edit. Every decision must be implemented by some step.
2. Build it, checking off each step in `## Steps` as you finish it (edit the `[ ]` to `[x]`), and running the tests/typecheck for the part you just changed.
3. **No stops in the middle.** The human may be asleep. If something blocks, decide how to proceed (a decision), log it, and keep going.
4. **No new decisions quietly.** If a real fork appears that no card covers, decide it, append the card with `Status: agent` and its line in `DECISIONS.md`, and log it so the human sees it in the map.
5. **After each step**, send the lead `STEP DONE <n> of <total>: <one line>`. The lead logs it, so its `## Now` shows real progress.
6. When everything is done, tell the lead `IMPLEMENTATION DONE` with: what was built (3 to 5 bullets), how to test it (short numbered steps), and what you could not verify yourself.

**Lead:** set phase `test` (round stays `0`), **stop keep-awake**, shut down the implementer, commit `.pia/`, and send the human that summary, short. If the work ran `out-of-the-loop`, open with the cards that say *you were away*: those are the questions you would have put to them. The work now waits for the human's test — it is **not** done.

## Phase 4: Test, in rounds (human ⇄ lead ⇄ implementer)

The human tests and gives feedback. **Each batch of feedback is a round.** Rounds keep coming until the human closes the work.

**A round, step by step:**

1. **Open it.** `round` + 1 in `state.json`, log `ROUND <R> opened`, and append the feedback to `## The conversation` in `talk.md` under `### <date> · Round <R>`, numbered, in the human's own terms. The feedback is more of the talk; it does not go anywhere else. Then write **the round's list**: `round.py open <work> <R>`, and one `round.py add <work> <n> "<title>"` per numbered item, with the same number and a short title (under 60 characters) in the human's language. Items the human adds later in the round are added the same way.
2. **Decisions first.** Feedback that contradicts a decision is recorded as a changed decision before anything is built (see *Changing a decision*); the human's feedback counts as the go. A new constraint is a new card.
3. **Ask only what you can't decide.** Before asking the human anything about the feedback, check `talk.md`: if they already said it, don't ask again — and never pass on a teammate's question the human has already answered; answer it from `talk.md` yourself.
4. **Build it** with the right size of help:
   - **Normal round:** a fresh `implementer-<NNN>-<R>-1` with the round's items in its spawn prompt. It resumes from `decisions.md`, the round in `talk.md`, and the previous implementer's log and checklist. Later items of the same round go to it by message.
   - **A round that is really new ground** (a redesign, a new behaviour nobody researched): a scout and reviewer first (`scout-<NNN>-<R>-1`), new cards, then the implementer — still inside this work and this round.
   - **Quick fix:** see below.
5. **Keep-awake on** while anyone works on the round; **off** when it reports.
6. **Keep the list true.** The implementer marks each item `doing` when it starts it and `done` when it is fixed (`--by <its name>`). An item only the human can settle: the lead runs `round.py ask <work> <n> "<question>"` (it notifies them), logs `ASKED`, keeps the rest of the round moving, and sets the item back to `doing` with the answer. If they never answer, decide it as in *When the human isn't there*. An item dropped by the human is `dropped`. A line the band should show for the whole round (e.g. what is still running) goes in with `round.py note`.
7. **Ready to test.** The moment the round is on the human's devices, the lead runs `round.py installed <work> "<where>"` (it notifies them: *round R ready to test*). Anything that keeps running after that is said with `round.py note`.
8. **Close it.** The implementer fixes each item (a failing test first when the item is a bug, then the code), logs each fix, and tells the lead `FIXES DONE` with the same short summary as `IMPLEMENTATION DONE`. The lead shuts it down, commits `.pia/`, logs `ROUND <R> done`, and tells the human, from the round's list (`round.py show`): every item by number, what changed, how to test it, and what couldn't be verified. Phase stays `test`.

**Quick fix: the lead does it, still inside PIA.** Some feedback is too small or too interactive for a fresh implementer: a deploy that keeps failing while the human pastes the logs, one wrong label, running something locally so the human can look at it. Then the lead does it itself, and it is still PIA work:
- every action goes through the log script, starting with `QUICK FIX` (`QUICK FIX: Railway build fails on missing log dir → added mkdir to the Dockerfile`);
- the round is opened and closed exactly as above, and changed decisions are recorded first;
- keep-awake on while it works, off when it waits for the human;
- if it grows past a handful of edits, or the human is going away, hand it to an implementer.

A lead that stops logging because "this is just a quick one" is the failure this rule exists for: the next session finds a work whose logs end where the real work started.

**Nothing happens outside the work.** In a lead session, everything the human asks about the work — a question, a fix, a deploy, a "can you check…" — is part of the work: log it and keep `talk.md` current. If the work was `done`, reopen it (phase `test`, a new round) instead of answering outside PIA.

**Open questions before closing.** Whenever the lead asks the human about a decision, it logs `ASKED D-NNN: <question>`, and `ANSWERED D-NNN` when the human answers. Before setting `done`, the lead lists every question still unanswered and asks once more. If the human closes without answering, those cards keep the agent's decision.

**Closing.** Only when the human says the work is done: **mark every card still `Status: agent` as `approved`** (in `decisions.md` and `DECISIONS.md`), set phase `done`, commit `.pia/`, and shut down the team.

## Approving the map

A card written by an agent is `agent` until the human has had the chance to see it. It becomes `approved` when:

- the human continues a work that was waiting at `awaiting-review` (`/pia:continue`, `/pia:out-of-the-loop`, or just saying go); or
- the human closes the work as `done`, whatever the mode.

**This applies to `out-of-the-loop` too.** Those works never pass through `awaiting-review`, so their cards would otherwise stay `agent` for ever and the map would never say what the human has actually seen.

## Changing a decision

**A card says what is decided now, and nothing else.** A reader who opens it cold must not have to replay a stack of changes to know the current answer. So a change rewrites the card, and the past goes to the work's `decisions-history.md`.

When the human changes a decision (by saying so, with `/pia:change`, or in test feedback), the lead does it:

1. **Keep the past:** `python3 "<plugin>/scripts/decisions.py" history <work folder> D-NNN "<what the card decided before>" "<its old status>" "<why it changed>"`.
2. **Rewrite the card as if it had always been this way:** the options as they stand now (the new answer among them), `✅ Decided:` with the full current answer and its reason, `**Status:** changed`. No `Was:` lines, no "Changed in round N" paragraphs: those live in the history.
3. **Its line in `DECISIONS.md`** says the current decision and status in one line. No history in it.
4. **A card in another work** (an older work's decision that this one overrides): the lead rewrites that card too, with the history in *that* work's `decisions-history.md` and the reason naming this work ("replaced by D-281, work 002"). One card per decision, always current, wherever it lives.
5. Run `decisions.py summary` on every map you touched.
6. **Find the impact:** cards whose *Depends on* includes it, steps tagged with it in the implementer's checklist, and implemented steps in the logs. Tell the human the impact as a short list.
7. If the work is already implemented, the change goes into a round (Phase 4). In `out-of-the-loop` mode start it; in `in-the-loop` mode wait for the human's go.

**Maps from older PIA** carry `Was:` lines and "Changed in test" paragraphs on their cards. When the human asks to tidy one (or before a round that will change many of its cards), the lead has an agent rewrite each changed card into its current truth with the old text moved to `decisions-history.md`, regroup the cards by weight, then runs `decisions.py summary` and `decisions.py check <project root>` until it reports nothing.

`decisions.py check <project root>` also catches what drifts on its own: ⏳ IDs never written, a card and its line disagreeing on status, summaries that no longer add up. The lead runs it when a round closes.

## Constraints the human changes mid-flight

When the human reverses or adds a constraint that governs the work ("don't commit anything" → "commit and push", "no new libraries after all"), that is a decision, not a passing remark. The lead records it as a card like any other — ID, weight, area, `Status: human` — or changes the existing card if one covers it. Otherwise the instruction lives only in the chat, and the next agent, or the next compaction, never sees it.

## 📌 Binding decisions

The `📌 Binding` section of `DECISIONS.md` holds rules every work follows, in full text (projects that had a `docs/RULES.md` had it imported here). When a decision should hold for all future work, or the human keeps repeating the same instruction, the agent records a 🔴 decision proposing to promote it to Binding. Once decided, move its full text into the Binding section.

## Disposable works

A **disposable work** (`/pia:disposable`) is PIA for small or short-lived projects: the log with `## Now`, the conversation, decisions only for real forks, keep-awake, notifications, and resuming from any session with `/pia:continue` — without a team, without `/pia:init`, and **without anything in the repository**. It lives in `~/.pia/disposable/<project key>/<NNN-slug>/` (`scripts/works.py` finds it), so the project can be migrated or handed over with no trace of PIA.

- The lead works directly. It may spawn a named helper for a long, separable job, but there is no scout, reviewer or decision map by default.
- Every rule of *All agents* that applies to one agent still applies: the log script, keep-awake, the shared checkout, writing for the human.
- Its decision IDs are local to the work until it is adopted. `/pia:disposable adopt` turns it into a normal work in `.pia/work/` with project-wide IDs; `/pia:disposable drop` deletes it after the human confirms.
- `state.json` says `"kind": "disposable"`; its phases are `work`, `test` (rounds, as in Phase 4) and `done`.

## Diagrams

**Optional, and only when the human asks.** No phase produces one and no report waits for one, in either mode. The lead may offer one in a single line when a picture would help, for example at the end of the talk or with the decision map ("Do you want a diagram of how this changes?"). If the human says no or says nothing, it moves on.

Whoever already has the context draws it with the `diagram` skill: the scout during the talk and the decisions, the implementer in a round, or the lead. Never spawn an agent just to draw. The agent writes the source in `<work folder>/diagrams/<name>/`, and PIA's script gives every diagram the same look, always dark. The lead adds the link to `talk.md`.

## Pause

The human can stop everything for a while (`/pia:pause`, or saying *pausa*) and pick it up later (`/pia:continue`). Pausing is a real stop, not a message the agents may ignore:

1. The lead sets `"paused": "<time>"` in `state.json`, logs `PAUSE requested`, and sends `PAUSE` to every teammate.
2. Each teammate finishes its current step and stops (*All agents* 12). **Keep-awake stays on until the last one has stopped**: a Mac that sleeps while an agent is still editing leaves the work half-written.
3. When every teammate has answered `PAUSED` (or is idle), the lead stops keep-awake and logs `PAUSED: everyone stopped at …` (that notifies the human).
4. `/pia:continue` removes `paused`, starts keep-awake, logs `RESUMED`, and sends `RESUME` to the teammates still alive, or spawns the next attempt for those that are gone.

While a work is paused nobody starts anything new, and PIA's watchdog stays quiet.

## Telling the human

The human is not watching the terminal. **In every mode**, PIA tells them with a macOS notification (the owl, with its own sound) when:

- the decision map is ready (the lead sets `awaiting-review`);
- a round is on their devices (`round.py installed`), or a build or a round is finished (the lead logs `IMPLEMENTATION DONE`, `FIXES DONE` or `ROUND <R> done`);
- an item or a decision waits on them (`round.py ask`, or the lead logs `ASKED D-NNN: …`), or Claude Code waits on a permission prompt;
- everything is paused (`PAUSED: …`);
- an agent is really stuck (the lead logs `STALLED: …` after checking).

These come from the lead's own log entries and the round's list, so **log those moments with exactly those words**; nothing else has to be done. Out of the loop only means PIA doesn't stop to ask; it still says when the human can test.

In Claude Code, the lead session also shows the work above the prompt, in three lines: the work, round and mode; the round's progress (items done, the rough time left, *ready to test*, *I need you*, or *paused*); and what is being done right now. A button opens the round's list beside the chat. The session is named `PIA lead <NNN>` (`PIA disposable <NNN>`) so the human can resume it by name.

PIA's watchdog looks at what each implementer or helper actually does (its own session files), not only at its log. When one has done nothing for 20 minutes, it asks the lead to check; the lead decides whether it is really stuck and logs `STALLED` only then.

## Works in parallel

Several works can run at the same time, each with its own lead session, folder and caffeinate.

- **Talking and deciding in parallel is fine.** Decision IDs and work numbers never collide, even across branches and worktrees: the scripts let each branch continue its own order and skip numbers used elsewhere.
- **Only one work implements at a time.** Before moving to `implement`, the lead checks the other works' `state.json`. If another work is in `implement`, this work stays in `decisions` with a blocker in `## Now` ("waiting for work NNN to finish implementing"), **stops caffeinate**, and tells the human. It continues with `/pia:continue` once the other work reaches `test` or `done`.

## Compaction

Auto-compaction is configured by `/pia:init` (`autoCompactWindow` in `.claude/settings.json`, from `config.json`, default 400000 tokens). It is one window for the whole session: the lead, the scouts and every agent they spawn. Implementers and their helpers don't wait for it: they hand off at the context cap (*Team → Context cap*). Nobody has to compact by hand, though the lead can run `/compact` any time.

After a compaction, a hook reminds the agent where its work stands, but **only in PIA sessions**: the lead of a work and that lead's teammates. Any other session in the project compacts normally, with nothing injected. Rule 4 of *All agents* still applies.

Teammate compaction was verified on Claude Code 2.1.270. On 2.1.260, one implementer grew past the window without compacting, so keep Claude Code up to date. Short-lived agents help too: that is why test feedback gets a fresh implementer, and why images are shrunk before reading.
