# PIA: Decision Driven Development

This file says how agents work in this repository. Any coding agent can follow it; in Claude Code the `pia` plugin exposes it as `/pia:*` commands. The plugin owns it and `/pia:init` refreshes it, so edits by hand are lost: anything specific to this project belongs in `.pia/DECISIONS.md`.

## The idea in one minute

- PIA only adds what a session can't do by itself: memory across works, continuity after a compaction or a restart, autonomy while the human is away, and a map the human can read when they come back. How to investigate, plan and write the code is left to you.
- The human decides in the talk. That is where they settle the 🔴 and 🟡 forks; the test rounds are where they spend the rest of their time. Everything else is decided by the agents and written down.
- The decision map is the agents' memory. Every decision is written with its reason, for the next agent: each work reads what earlier works decided and recommends the way the human would choose. The human opens the map, or asks for a diagram, when they want to dig in; it is not a step they must take.
- Nothing is assumed silently. An open point, a fork or an assumption becomes a decision, with the recommended answer as the decision. The human can change any of them at any time, and PIA works out what depends on it.
- The work keeps going when the human is away or an agent runs out of context: logs, replacements and compaction carry it.

## Layout

```
.pia/
├── PIA.md                 this file
├── DECISIONS.md           project memory: 📌 Binding decisions (full text) + one line per decision
├── config.json            project defaults: mode, compaction window, context caps
├── .gitignore             ignores *.pid, the ID lock and media
└── work/<NNN-slug>/       one folder per intention; disposable works live outside the repo
    ├── state.json         id, title, mode, phase, talk, round, paused, lead session
    ├── talk.md            👤 the conversation: intention, what "done" looks like, what the human decided
    ├── research.md        🤖 the research, for agents
    ├── decisions.md       👤 the decision map: what is decided now
    ├── decisions-history.md 🤖 what changed cards used to say
    ├── log.md             🤖 the lead's log, "## Now" at the top
    ├── round.json         🤖 the current test round's items (round.py); the band reads it
    ├── rounds/<R>.json    🤖 finished rounds' lists
    ├── problems.json      🤖 problems agents reported (problem.py); the band shows the open ones
    ├── logs/<agent>.md    🤖 one log per agent
    ├── diagrams/<name>/   🤖 diagrams the human asked for
    └── caffeinate.pid     temporary, never committed
```

👤 written for the human. 🤖 written for agents; the human never has to read it.

## Phases

```
talk → decisions → [stop here if mode = in-the-loop] → implement → test (round 1, 2, 3…) → done
```

`state.json` → `phase` is `talk`, `decisions`, `awaiting-review`, `implement`, `test` or `done`. Whoever moves a work to a new phase updates `phase` and `updated`. `round` counts rounds of test feedback: `0` while the work is built, then `1`, `2`… (missing means `0`).

There is no plan phase: the implementer works out its steps from the map and the research and keeps them as a checklist in its log.

`test` is the long phase. Finishing an implementation means waiting for the human to test it, and rounds of feedback can go on for days or weeks. Only the human closes a work ("it's done", "ciérrala"); until they say so it stays in `test`, whatever an agent finishes.

## Mode

The mode only decides whether the work stops at the decision map. There is a talk in both modes (the human just started the work), and PIA tells the human things in both (*Telling the human*).

- `out-of-the-loop` (default): talk, then keep going through implementation. The lead closes the talk with a short message listing what the human decided (🔴 and 🟡 first) and starts.
- `in-the-loop`: talk, then stop when the map is finished and wait for the human to review it.

The project default is in `.pia/config.json`; each work has its own `mode` in `state.json`. The human switches it at any time (`/pia:in-the-loop`, `/pia:out-of-the-loop`, or saying so).

`state.json` → `talk` is `open` while the lead may ask the human and `closed` once it may not: when the talk ends, when the human switches to `out-of-the-loop` mid-talk or says they are leaving ("me voy a dormir", "ya, dale"), or from the start with `/pia:new … --away`. The lead checks `talk` before each question it would ask, because the switch can come from another session and the human may already be gone.

## Keep-awake

While agents work unattended the Mac must stay awake, lid closed and in a backpack included: otherwise the work stops where the human left it.

- Start (`awake.sh start`) when a work is created, whenever a stopped work runs again, and at the start of each test round or quick fix.
- Stop (`awake.sh stop`) when the work starts waiting for the human or is finished: the map is ready in `in-the-loop` (`awaiting-review`), a build or a round is finished (`test`), the work waits for another (*Works in parallel*), everything is paused, or the lead's session ends.
- `start` runs `caffeinate -dims` for the work (its PID in `caffeinate.pid`; it dies with Claude) and registers the work with PIA Awake, which keeps the Mac awake with the lid closed while any registered work runs: screen off, Low Power Mode at 40 %, stop at 10 % battery or critical heat, and the iPhone's hotspot if the Wi-Fi drops. Without PIA Awake, only `caffeinate` runs and closing the lid still sleeps the Mac.
- Stopping lets go of this work only: kill only the PID in this work's `caffeinate.pid`, and only if it is still `caffeinate`, because other works own the others.

In Claude Code: `bash "<plugin>/scripts/awake.sh" start|stop|status <work folder>`.

## Team

| Role | Who | Writes |
|---|---|---|
| Lead | the session the human talks to | `state.json`, `talk.md`, `log.md`, the round's list (`round.py open/add/ask/installed/note`), messages to the human, the `.pia/` commit of each round |
| Scout | teammate `scout-<NNN>` | `research.md`, `decisions.md`, lines in `DECISIONS.md` |
| Scout reviewer | teammate `scout-reviewer-<NNN>`, only when the map has 🔴 decisions (*Reviewing*) | its own log and messages |
| Implementer | teammate `implementer-<NNN>`, then a fresh one per test round | code, its step checklist, the state of round items (`round.py set`) |

One writer per file: only the owner above edits it, so two agents never overwrite each other.

Names say the work, the round and the attempt, so the logs read in order: `implementer-002` is the first of its role while work 002 is built; `implementer-002-3-1` is round 3, first attempt, and its replacement is `implementer-002-3-2`; a replacement during the build is `implementer-002-0-2`. A round that needs research has `scout-002-3-1`. Works started with older PIA keep their old names; new agents in them follow this scheme.

Spawning. In Claude Code with agent teams enabled, the lead spawns each role with the Agent tool and a `name`; without agent teams the same names spawn named subagents. Agents talk only through `SendMessage`, by name. A teammate's spawn prompt gives its role, the work id and folder, the round, who it talks to, the paths of the log and decision ID scripts, and which sections of this file to read (*All agents*, *Team*, its phase sections), plus `AGENTS.md`, `.pia/DECISIONS.md`, `state.json` and `talk.md`.

When to delegate. The lead's context has to last the whole talk and every round after it, so the lead hands work to a teammate when doing it would fill that context: research that takes more than a few reads, and building. For a question one or two reads answer, the lead looks itself. The scout usually starts during the talk, early, because the questions worth asking the human depend on what it finds (*Phase 1*); for a small, well-understood work the lead may investigate alone. The lead asks the scout for short answers rather than reading `research.md` end to end, for the same reason.

Helpers. An implementer or a scout may spawn a helper subagent when part of the job needs its own context: another platform's build and simulator running at the same time, or a long search whose reading it doesn't need to keep. Work it can do in a few steps it does itself: every helper re-reads the work's files from the start, and helpers have been more than half of what a work costs. Helpers run in the foreground: a background helper reports to the lead, not to the agent that started it, which then waits for a message that never comes. Several at once go in one message, still in the foreground.

Knowing how teammates are doing. The lead reads their logs (`## Now` and the last entries carry real times) instead of asking. Teammates don't send progress messages; they message the lead when there is something to act on: a finished phase, a decision the lead must make, a problem, `CONTEXT FULL`. A teammate waiting on something (a build, a test run) says what and for how long in its log (`--doing`) and checks on it itself. PIA's watchdog tells the lead when an implementer or a helper has done nothing for 20 minutes (*Telling the human*); the lead then looks at its log and processes, and replaces it if it is stuck.

Replacement. When a teammate fails, stops early or sends `CONTEXT FULL`, the lead spawns the same role with the next attempt number. It resumes from the files, the `## Now` of `log.md`, and the log of the agent it replaces. If Claude Code says the human stopped that agent (by interrupting or restarting Claude Code), Claude Code requires asking the human in one line before replacing it.

Context cap. Every turn re-reads the agent's whole context, so a long-lived agent costs more with every step. Implementers and their helpers hand off at 300k tokens (`cap` in `.pia/config.json`, `{"implementer": 300000, "helper": 300000}`); the lead and the scouts go on to the compaction window (*Compaction*). A hook tells the agent when it passes its cap: an implementer then finishes its step, updates `## Steps` and `## Now` in its log, logs `CONTEXT FULL: …` and sends the lead `CONTEXT FULL`; a helper ends with its report and the words `CONTEXT FULL`. `scripts/measure.py` shows what each role cost in a work.

Shutdown. When a phase is finished, the lead asks its agents to shut down. The implementer shuts down at `IMPLEMENTATION DONE` or `FIXES DONE`; the next round gets a fresh one, which starts small.

## All agents

1. Before working, read `AGENTS.md`, this file, `state.json`, `talk.md`, and from `.pia/DECISIONS.md` the 📌 Binding section in full plus the lines for the areas you touch (search by `[area]`).
2. 📌 Binding decisions are not re-decided. Other past decisions are the default unless you have a reason to deviate, and deviating is a new decision.
3. Log with the log script in your own `logs/<your name>.md`:
   `bash "<plugin>/scripts/log.sh" <your log> "<what happened>" --doing "<what you're doing now>" [--next "…"] [--blockers "…"]`
   It stamps the real time and rewrites your `## Now`, which is how the lead, the band and the next agent know where you are. Log when you start, after each meaningful step, when something fails, each review request, finding or approval, and when you hand off. Only the lead writes `log.md` (also passing `--phase` and `--team`). Other times you write (`state.json`, history lines) come from `date '+%Y-%m-%d %H:%M'`.
4. After a compaction or a restart, re-read *All agents* and your phase sections of this file, `state.json`, the `## Now` of `log.md` and your own log — those parts only: re-reading whole documents after each compaction fills the context again.
5. Only the lead talks to the human. Anything else that would need the human's answer becomes a decision you make and record.
6. Destructive or outward-facing actions (force-push, pushing to a protected branch, deleting data, spending money, messaging people, deploying to production) need an authorization in `talk.md` or a decision. Without one, record the action as a decision and leave it for the human.
7. PIA's documents are written in English. The lead talks to the human in the human's language, including right after a teammate's report in English.
8. Shrink screenshots before reading them (on macOS `sips -Z 1000 <file>` to a copy) and read each image once: images fill a context fast.
9. The checkout is shared by several agents and the lead's uncommitted files. Don't run what throws away work you didn't make: `git reset --hard`, `git checkout -- <path>`, `git restore` of others' files, `git clean -f`, a blanket `git stash`, rebasing a shared branch. Take your own commits back with `git revert`, and commit only your own files.
10. The lead commits `.pia/` once per round, in one `docs(pia): work NNN round R` commit when a round (or the build) ends and whenever the human asks for a push. Teammates don't commit `.pia/`.
11. Pause. When `state.json` has `paused` or the lead sends `PAUSE`: finish the step you are on (code building, files consistent), log `PAUSED: <where you stopped>`, send the lead `PAUSED`, and wait for `RESUME`. Check `paused` before starting each new step or round item.
12. In a test round, the implementer marks each item as it starts and finishes it: `python3 "<plugin>/scripts/round.py" set <work folder> <n> doing|done --by <your name>`. The band and the human's report read it; `round.py show <work folder>` prints the list.
13. When the task or its environment looks broken and you can't fix it from where you are — a credential that is refused, a file or service the task needs that doesn't exist, a tool that fails without saying why, an instruction that contradicts the code — report it: `python3 "<plugin>/scripts/problem.py" report <work folder> "<what is broken, where>" --by <your name>`. Name what is broken, never a secret value or a file's contents. The human is notified and the band shows it; nobody answers during the run, so carry on with what you can and decide around it. The lead resolves it (`problem.py resolve <work folder> <n> "<how>"`) once handled.

## Writing for the human

What the human reads (the talk, `talk.md`, `decisions.md`, the lead's messages) should be understood without effort: plain words and short sentences, a technical term explained in a few words the first time, the point first and then the reason, and no code names or file paths unless they need them to act. Cut what the reader doesn't need to decide; a long paragraph usually means the idea isn't clear yet.

## Phase 1: The talk (lead + human, scout underneath)

One conversation that is the intention and the research at the same time. The human says what they want; the lead investigates while they talk and asks only what it can't find out. *"How will I know the agent understands? When it asks me the right questions."* A question worth asking almost always depends on something found, which is why the scout investigates during the talk and not after it.

How the lead talks:

- One or two questions at a time, in the human's language, like a colleague; when an answer opens three questions, ask the one that changes the work most and hold the rest.
- Ask what only the human knows: the outcome and why, who it's for, what "done" looks like, scope, constraints, preferences, and which side of a real fork they want. What the code or the web can answer, the scout finds out.
- Say what was found when it changes the question ("today everything goes straight to the API with no cache, so 'offline' means one of two different things…"): the human gets a fork instead of a blank page.
- Send the scout, in a line, what to look at next and direct questions; it answers in two or three lines.
- A link, an article or an idea the human brings goes into the talk, and the scout checks it.
- Keep the intention in `talk.md` at its latest version, not its first.

What the human settles in the talk (a technology, a behaviour, a trade-off) goes in `talk.md` under *Decided by you*, becomes a card with `Status: human`, and is not re-decided. "Done looks like" in `talk.md` is the work's completion criteria: write it as observable results, because the implementer checks its work against it.

The talk ends when the lead could explain the work back without guessing: it summarises the intention, the scope and what matters most, and asks the human to confirm. If they correct it or add something, the talk carries on; test feedback later lands in it too.

When the talk ends in `out-of-the-loop`, the confirmation is the go: write `talk.md`, set `talk` to `closed`, reply in one short message with what they decided (🔴 and 🟡 first) and that you are starting, and carry on.

Write `talk.md` as the talk goes, from its template. Then set phase `decisions`.

### When the human isn't there (the talk closed early)

*"What happens when the boss isn't there? The agents decide."*

- From the start (`--away`): ask the human nothing. Talk to the scout instead, and make each question you would have asked into a decision of your own. Don't wait, and don't ask whether they are still there.
- Closed mid-talk ("me voy a dormir", or `/pia:out-of-the-loop` while talking): stop asking. Turn the questions they left unanswered, and the ones you were still going to ask, into decisions with answers and reasons. Write into `talk.md` the summary you would have shown them, saying they did not confirm it. Set phase `decisions` and carry on.
- A question they never answered outranks an ordinary decision, because you judged it worth their time. Its card carries the line `Asked you during the talk; you were away.`, and every report to them afterwards lists those cards first, ahead of the 🔴 ones.

## Phase 2: Research and decisions (scout)

`research.md` is for agents. It is written during the talk and is as complete as the work needs, because every later agent builds on it. Use its template. Open with an *At a glance* section (10 lines at most), start each section with a one-line summary, and put deep detail in `<details><summary>…</summary>` blocks, so a human who digs in can still read it.

- Cover how the area really works today in the code, related components, data and flow, constraints, the 📌 Binding decisions and past decisions that touch it, edge cases, risks, and an index of key files.
- Read current documentation, with URLs, when the work adds, upgrades or depends on a library, framework, API, model or SDK whose current behaviour or version you can't confirm from the code: new dependencies, upgrades, APIs that change between versions, anything deprecated. A library the code already uses the way the work needs doesn't need it.
- There is no "Open questions" section: each open point becomes a decision.

Then write `decisions.md`, which is for the human. Follow its template and *Writing for the human*.

- List every decision the work needs (architecture, where things run, data, behaviour, libraries, failure cases, trade-offs) and every assumption you would otherwise make silently.
- Recommend the way the human has chosen before: read the lines of `DECISIONS.md` for the areas this work touches, and say so ("Consistent with D-004").
- The recommended option is the decision, with its reason in one or two sentences. The human's own decisions from the talk keep their answer, with `Status: human`. A card that replaced a question the human never answered says `Asked you during the talk; you were away.`
- IDs are global and permanent. Reserve them with `next-decision-id.sh <project root> <work id> <count>`: it takes a lock and skips numbers used on other branches and worktrees, so two works never get the same number, and it appends `⏳ reserved` lines to `DECISIONS.md` that you replace with the real lines. IDs are never reused or renumbered.
- Give every decision a short lowercase area (`reports`, `auth`, `sync`…), reusing the areas already in `DECISIONS.md`.
- Weight: 🔴 High — hard to undo, changes architecture, data, cost or the experience broadly, or many things depend on it. 🟡 Medium — one area; undoing it costs some rework. 🟢 Low — local, cheap to change.
- Each card goes under its weight's heading (`## 🔴 High`, `## 🟡 Medium`, `## 🟢 Low`), cards added during the build or a round included, with `**Added:** round 3` (or `build`) on its own line. `python3 "<plugin>/scripts/decisions.py" summary <decisions.md>` writes the summary line.
- A card stands alone for a reader who has read nothing else: a context of at most 3 short sentences, 2 to 4 options with their consequence in one line each, the decision and its reason, its area, what it depends on and what it affects. Detail that doesn't fit belongs in `research.md`.

When the map has 🔴 decisions, send `READY FOR REVIEW` to the scout reviewer (*Reviewing*) and fix what it finds. Then make sure every decision has its final line in `DECISIONS.md` (`D-NNN  weight  [area] what was decided · work/<id> · status`, no `⏳` left) and tell the lead `DECISIONS DONE`.

Lead, when decisions are done, read `mode` from `state.json`:
- `in-the-loop` → set phase `awaiting-review`, stop keep-awake, shut down the scout and the reviewer, and send the human a short message: the titles of the cards that say *you were away* first, then counts by weight, the titles of the 🔴 decisions, the path to `decisions.md`, and how to go on (change any decision by saying so or with `/pia:change`, then `/pia:continue`). Then stop.
- `out-of-the-loop` → set phase `implement`, shut down the scout and the reviewer, and go to Phase 3.

## Reviewing (scout reviewer)

A 🔴 decision is hard to undo, so the facts it rests on get one independent check before anything is built on them. The lead spawns `scout-reviewer-<NNN>` when the map has 🔴 decisions; a map with none goes straight on.

The reviewer makes one pass. It checks the claims the 🔴 decisions rest on in the real code and the current docs, and whether those decisions are complete (no fork silently assumed) and consistent with each other, with 📌 Binding and with what the human decided in the talk. It sends the scout numbered findings, each with its evidence, or `APPROVED`, and messages the lead `APPROVED` when the scout has answered every finding. Wording and tone are not findings: writing for the human is the scout's job. A finding the scout disagrees with becomes a decision with both positions among its options; there is no second review round.

## Phase 3: Implement (implementer)

1. Read `decisions.md`, `research.md` and the "Done looks like" of `talk.md` (one card from anywhere: `decisions.py card <project root> D-NNN`), and write a short checklist under `## Steps` in your own log: one line per step, naming the decision IDs it implements, e.g. `- [ ] 2 Render the PDF on the server [D-017]`. Every decision is implemented by some step. The band shows progress from these checkboxes.
2. Build it, checking off each step as you finish it.
3. Don't stop in the middle: the human may be asleep. If something blocks, decide how to proceed (a decision), log it and keep going. A real fork no card covers gets a card with `Status: agent` and its line in `DECISIONS.md`, so the human sees it in the map.
4. Before reporting, check the finished work against "Done looks like" and the decisions, running whatever shows it works (tests, typecheck, the app itself where you can).
5. Tell the lead `IMPLEMENTATION DONE` with what was built (3 to 5 bullets), how to test it (short numbered steps), and what you could not verify yourself.

Lead: set phase `test` (round stays `0`), stop keep-awake, shut down the implementer, commit `.pia/`, and send the human that summary, short. In `out-of-the-loop`, open with the cards that say *you were away*. The work now waits for the human's test.

## Phase 4: Test, in rounds (human ⇄ lead ⇄ implementer)

Each batch of feedback from the human is a round, and rounds come until the human closes the work.

1. Open it: `round` + 1 in `state.json`, log `ROUND <R> opened`, and append the feedback to `## The conversation` in `talk.md` under `### <date> · Round <R>`, numbered, in the human's words. Write the round's list: `round.py open <work> <R>`, then `round.py add <work> <n> "<title>"` per item, same number, a title under 60 characters in the human's language. Items added later go in the same way.
2. Feedback that contradicts a decision is recorded as a changed decision before anything is built (*Changing a decision*); the feedback is the go. A new constraint is a new card.
3. Before asking the human anything about the feedback, check `talk.md`: what they already said, and a teammate's question they already answered, are answered from there.
4. Build it:
   - Normal round: a fresh `implementer-<NNN>-<R>-1` with the round's items in its spawn prompt. It resumes from `decisions.md`, the round in `talk.md`, and the previous implementer's log. Later items of the round go to it by message.
   - New ground (a redesign, a behaviour nobody researched): a scout first (`scout-<NNN>-<R>-1`, and a reviewer if it adds 🔴 decisions), new cards, then the implementer, in this same work and round.
   - Quick fix: below.
5. Keep-awake is on while anyone works on the round and off when it reports.
6. The implementer marks each item `doing` and `done` (*All agents* 12). An item only the human can settle: the lead runs `round.py ask <work> <n> "<question>"` (it notifies them), logs `ASKED`, keeps the rest moving, and sets the item back to `doing` with the answer; unanswered, it is decided as in *When the human isn't there*. An item the human drops is `dropped`. A line the band should show for the whole round goes in with `round.py note`.
7. The moment the round is on the human's devices, the lead runs `round.py installed <work> "<where>"` (it notifies them: ready to test).
8. Close it: the implementer fixes each item (for a bug, a failing test first, then the code) and tells the lead `FIXES DONE` with the same summary as `IMPLEMENTATION DONE`. The lead shuts it down, commits `.pia/`, logs `ROUND <R> done`, and tells the human from `round.py show`: each item by number, what changed, how to test it, what couldn't be verified. Phase stays `test`.

Quick fix. Feedback too small or too interactive for a fresh implementer — a deploy failing while the human pastes logs, one wrong label, running something locally for the human to look at — the lead does itself, still as PIA work: each action logged with the script starting with `QUICK FIX` (`QUICK FIX: Railway build fails on missing log dir → added mkdir to the Dockerfile`), the round opened and closed as above, changed decisions recorded first, keep-awake on while it works. If it grows past a handful of edits, or the human is leaving, it goes to an implementer. Logging matters most here: a quick fix nobody logged leaves the next session a work whose logs end where the real work started.

In a lead session, everything the human asks about the work — a question, a fix, a deploy, "can you check…" — is part of the work: log it and keep `talk.md` current. If the work was `done`, reopen it (phase `test`, a new round).

Open questions. When the lead asks the human about a decision it logs `ASKED D-NNN: <question>`, and `ANSWERED D-NNN` with the answer. Before setting `done`, it asks once more about each one still unanswered; if the human closes without answering, those cards keep the agent's decision.

Closing, only when the human says the work is done: mark every card still `Status: agent` as `approved` (in `decisions.md` and `DECISIONS.md`), set phase `done`, commit `.pia/`, and shut down the team.

## Approving the map

A card written by an agent is `agent` until the human has had the chance to see it. It becomes `approved` when the human continues a work waiting at `awaiting-review` (`/pia:continue`, `/pia:out-of-the-loop`, or saying go), or closes the work, in either mode — otherwise `out-of-the-loop` cards would stay `agent` for ever and the map would never say what the human has seen.

## Changing a decision

A card says what is decided now and nothing else, so a reader who opens it cold doesn't have to replay a stack of changes. A change rewrites the card, and the past goes to the work's `decisions-history.md`. When the human changes a decision (saying so, `/pia:change`, or test feedback), the lead:

1. Keeps the past: `python3 "<plugin>/scripts/decisions.py" history <work folder> D-NNN "<what it decided before>" "<old status>" "<why it changed>"`.
2. Rewrites the card as if it had always been this way: the options as they stand now, `✅ Decided:` with the current answer and its reason, `**Status:** changed`. No `Was:` lines or "Changed in round N" paragraphs.
3. Updates its line in `DECISIONS.md` to the current decision and status.
4. For a card in another work that this one overrides, rewrites that card too, with the history in that work's `decisions-history.md` and the reason naming this work ("replaced by D-281, work 002").
5. Runs `decisions.py summary` on every map it touched.
6. Finds the impact — cards whose *Depends on* includes it, steps tagged with it, implemented steps in the logs — and tells the human as a short list.
7. If the work is already implemented, the change goes into a round: started now in `out-of-the-loop`, after the human's go in `in-the-loop`.

Maps from older PIA carry `Was:` lines and "Changed in test" paragraphs. When the human asks to tidy one, or before a round that changes many of its cards, the lead has an agent rewrite each changed card into its current truth with the old text in `decisions-history.md`, regroup the cards by weight, and run `decisions.py summary` and `decisions.py check <project root>` until it reports nothing. The lead also runs `decisions.py check` when a round closes: it catches ⏳ IDs never written, a card and its line disagreeing, and summaries that no longer add up.

## Constraints the human changes mid-flight

When the human reverses or adds a constraint that governs the work ("don't commit anything" → "commit and push", "no new libraries after all"), the lead records it as a card (`Status: human`) or changes the card that covers it. Said only in the chat, it would be lost at the next compaction or agent.

## 📌 Binding decisions

The `📌 Binding` section of `DECISIONS.md` holds rules every work follows, in full text (a project's old `docs/RULES.md` was imported there). When a decision should hold for all future work, or the human keeps repeating the same instruction, an agent records a 🔴 decision proposing to make it Binding; once decided, its full text moves into that section.

Write each one so an agent can apply it without asking:

```
### D-NNN · {the rule as a short title}  [{area}]
{The rule in one to three sentences, in plain words.}
*Why:* {what goes wrong without it.}
*Enforced by:* {the test, lint or check that catches a violation, or "review" if nothing does.}
```

No capitals or "strict" for emphasis: the reason is what makes an agent take a rule seriously and apply it to cases the rule doesn't name.

## AGENTS.md

`AGENTS.md` holds only what an agent can't see by reading the code: the command that proves a change works and how to run the app, what is off-limits and why, environment traps, and the project's own words. Stack, folder tours and history don't go there: the code shows the first two, and history belongs in `DECISIONS.md` or `docs/`. A line that stops being true is fixed or deleted in the same change that made it false.

## Disposable works

A disposable work (`/pia:disposable`) is PIA for small or short-lived projects: the log with `## Now`, the conversation, decisions only for real forks, keep-awake, notifications, and resuming from any session with `/pia:continue` — without a team, without `/pia:init`, and with nothing in the repository. It lives in `~/.pia/disposable/<project key>/<NNN-slug>/` (`scripts/works.py` finds it), so the project can be handed over with no trace of PIA.

- The lead works directly. It may spawn a named helper for a long, separable job; there is no scout, reviewer or map by default.
- The rules of *All agents* that apply to one agent still apply: the log script, keep-awake, the shared checkout, writing for the human, problems.
- Its decision IDs are local until it is adopted. `/pia:disposable adopt` turns it into a normal work with project-wide IDs; `/pia:disposable drop` deletes it after the human confirms.
- `state.json` says `"kind": "disposable"`; its phases are `work`, `test` (rounds, as in Phase 4) and `done`.

## Diagrams

Only when the human asks; no phase produces one and no report waits for one. The lead may offer one in a line when a picture would help ("¿Quieres un diagrama de cómo cambia esto?") and moves on if the answer is no or nothing. Whoever already has the context draws it with the `diagram` skill — the scout during the talk and the decisions, the implementer in a round, or the lead — rather than a new agent spawned just to draw. The source goes in `<work folder>/diagrams/<name>/`, PIA's script gives every diagram the same dark look, and the lead adds the link to `talk.md`.

## Pause

The human can stop everything (`/pia:pause`, or "pausa") and pick it up later (`/pia:continue`). It is a real stop:

1. The lead sets `"paused": "<time>"` in `state.json`, logs `PAUSE requested`, and sends `PAUSE` to every teammate.
2. Each teammate finishes its step and stops (*All agents* 11). Keep-awake stays on until the last one has stopped: a Mac that sleeps while an agent is editing leaves the work half-written.
3. When every teammate has answered `PAUSED` (or is idle), the lead stops keep-awake and logs `PAUSED: everyone stopped at …` (that notifies the human).
4. `/pia:continue` removes `paused`, starts keep-awake, logs `RESUMED`, and sends `RESUME` to the teammates still alive or spawns the next attempt for those that are gone.

While paused nobody starts anything new and the watchdog stays quiet.

## Telling the human

The human is not watching the terminal. In every mode, PIA sends a macOS notification (the owl, with its own sound) when:

- the decision map is ready (the lead sets `awaiting-review`);
- a round is on their devices (`round.py installed`), or a build or a round is finished (the lead logs `IMPLEMENTATION DONE`, `FIXES DONE` or `ROUND <R> done`);
- an item or a decision waits on them (`round.py ask`, or the lead logs `ASKED D-NNN: …`), or Claude Code waits on a permission prompt;
- everything is paused (`PAUSED: …`);
- an agent is stuck (the lead logs `STALLED: …` after checking);
- an agent reports a problem (`problem.py report`).

These come from the lead's log entries, the round's list and `problems.json`, so those moments are logged with exactly those words. Out of the loop only means PIA doesn't stop to ask; it still says when the human can test.

In Claude Code the lead session shows the work above the prompt in three lines: the work, round and mode; the round's progress (items done, the rough time left, ready to test, I need you, paused); and what is being done now. Open problems add a line with a PROBLEM pill. A button opens the round's list beside the chat. The session is named `PIA lead <NNN>` (`PIA disposable <NNN>`) so the human can resume it by name.

PIA's watchdog looks at what each implementer or helper actually does (its own session files), not only at its log. After 20 minutes with no activity it asks the lead to check; the lead logs `STALLED` only if it is really stuck.

## Works in parallel

Several works can run at once, each with its own lead session, folder and keep-awake. Talking and deciding in parallel is fine: decision IDs and work numbers don't collide, even across branches and worktrees. Only one work implements at a time, because they share one checkout: before moving to `implement`, the lead checks the other works' `state.json`, and if one is in `implement`, this work stays in `decisions` with a blocker in `## Now` ("waiting for work NNN to finish implementing"), stops keep-awake, and tells the human. It continues with `/pia:continue` once the other work reaches `test` or `done`.

## Compaction

`/pia:init` sets auto-compaction (`autoCompactWindow` in `.claude/settings.json`, from `config.json`, default 400000 tokens). It is one window for the whole session: the lead, the scouts and every agent they spawn. Implementers and their helpers hand off at their cap before reaching it (*Team*). The lead can run `/compact` at any time.

After a compaction, a hook reminds the agent where its work stands, only in PIA sessions (the lead of a work and its teammates); other sessions in the project compact normally. *All agents* 4 still applies.
