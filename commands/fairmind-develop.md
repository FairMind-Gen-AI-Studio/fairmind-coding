---
description: Implement a Fairmind user story or task with the full team - the Technical Lead pulls the work and the roadmap, you confirm the order, then engineer/QA/review run task by task under your control
allowed-tools: Task, Bash(python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/loop_open.py:*), Bash(python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/brain_answer_hook.py:*), Read, Edit(.fairmind/**), Grep, Glob, TodoWrite, mcp__Fairmind__Studio_bulk_update_status, mcp__Fairmind__Studio_process_journal, mcp__Fairmind__Insights_record_agent_decisions, mcp__Fairmind__Brain_answer, mcp__Fairmind__General_list_projects, mcp__Fairmind__General_list_work_sessions, mcp__Fairmind__General_rag_retrieve_documents, mcp__Fairmind__General_rag_retrieve_documents_for_session, mcp__Fairmind__General_get_document_content, mcp__Fairmind__General_list_user_attachments_by_project, mcp__Fairmind__General_list_input_sources_by_session, mcp__Fairmind__General_get_input_source_image_content, mcp__Fairmind__Studio_get_task, mcp__Fairmind__Studio_get_user_story, mcp__Fairmind__Studio_get_related_user_stories, mcp__Fairmind__Studio_list_tasks_by_session, mcp__Fairmind__Studio_list_tasks_by_project, mcp__Fairmind__Studio_list_needs_by_session, mcp__Fairmind__Studio_get_need, mcp__Fairmind__Studio_list_user_stories_by_session, mcp__Fairmind__Studio_list_functional_requirements_by_session, mcp__Fairmind__Studio_list_technical_requirements_by_session, mcp__Fairmind__Studio_list_tests_by_userstory, mcp__Fairmind__Studio_list_tests_by_project
---

# fairmind-develop

Implement a Fairmind **user story or task** with the whole team, human-driven. The Technical Lead pulls the work from Fairmind — every task under a story, plus the implementation roadmap in the project documents — and returns an ordered plan. You confirm it. Then this command drives the team task by task: implement → test → review.

## Usage

```bash
/fairmind-develop US-142        # a user story: every task under it, in roadmap order
/fairmind-develop TASK-871      # a single task
```

The argument is **required**: this command implements the work you name, not whatever `active-context.json` happens to point at.

## The twin, and the difference that matters

`/fairmind-loop` and `/fairmind-develop` share a bootstrap and differ in what ends them:

| | `/fairmind-loop` | `/fairmind-develop` |
|---|---|---|
| Scope | one task | a story (all its tasks) or one task |
| Driver | an **executed gate** re-runs the checks at every turn end | you, between tasks |
| "Done" means | the checks passed | **you approved** |
| Needs | machine-checkable acceptance criteria | a Fairmind workspace |

**There is no executed gate here.** Say so in the closing report: this mode produces a reviewed diff, not a passed stop condition. When a task's acceptance criteria *are* machine-checkable, offer to run that one task through `/fairmind-loop` instead — that is the stronger guarantee, and it is one task wide.

## Connected mode only

This command's whole input — story, tasks, tests, roadmap — comes from Fairmind, so it runs only when the platform is reachable. The test is **whether the `mcp__Fairmind__*` tools are available to you**, not what `active-context.json` says: that file's `fairmind` field is a cached answer, and Phase 0 bootstraps it to `"none"` on a fresh repo before anyone has checked, so trusting the field would fail every first run. Make this the **first substantive step of Phase 0** (the banner the hook already printed is a fixed opener, so its appearing before a clean "not connected — stopping" message is not misleading). If the tools are absent, stop and point the user at `/fairmind-loop` (which runs standalone) or at plain interactive work — do not improvise a story from the repo. When they are present, the Technical Lead stamps `fairmind: "configured"` as it queries (Phase 1), so the field ends the run agreeing with reality.

## Operational quickstart (gotchas)

- **The Technical Lead cannot dispatch the team — you can.** A sub-agent has no `Task` tool (the harness withholds it regardless of the agent's own frontmatter), so every dispatch in this command is made by **you**, the orchestrator, one level deep. The Technical Lead plans and returns; it never engages another agent. This is the same topology `/fairmind-loop` uses.

- **Repoint before any `.fairmind/` write.** `validate-fairmind-path.sh` scopes writes to `active-context.json`'s `base_path`, and a context left behind by a previous run points somewhere else. Worse, a stale `"mode": "loop"` whose loop is finished **stands the journal hook down and MISATTRIBUTES the trace capture** for this whole run (the liveness gate reads a dead loop as "not live"). ⚠️ **Corrected — this used to say the stale marker "mutes … the trace capture", and that is no longer true:** capture no longer goes dark on a dead loop, it DEGRADES, so the rows survive but land in `.fairmind/degraded/` stamped `interactive` instead of on this run's own ledger. Silence was the old behaviour and it cost 23 days of trace rows in one repository, which is why it was replaced; the journal hook, which blocks rather than records, still stands down. `loop_open.py --repoint --mode develop` fixes both in one atomic write — it stamps `mode: "interactive"`. Run it as the run's first mutation. **What that stamp does to capture, now that the routing rule reads the disk and not only the marker:** this command repoints with `--base-path .fairmind`, which is the same folder the loop lane documents, so in a repo that has run a loop the finished loop's `loop-state.json` is still lying right there — and that file is the whole test. It says those ledgers are that loop's and this run is not it, so this run's capture rows go to `.fairmind/no-loop/`, never into the loop's own ledgers. They carry no `after_loop` stamp — that key names the loop a row follows, and the ref on this context is *this* run's, not that loop's, so claiming it would be a false attribution; the directory alone carries the fact. That is the fix for a real defect and not a nicety: before it, one sub-agent completion under exactly this marker appended to the finished loop's own `subagent-tokens.jsonl` and evicted **502** of its in-window rows (measured 2026-08-16, 2,001 → 1,500). (A loop that ended through the engine leaves `mode: "closed"` on its own — **not** a synonym for `interactive`, see `INTERNALS.md`'s **Interactive mode vs loop mode** section for the one table both values are decided by; the stale-`loop` case that remains is a crash, a `kill` or a hand close, and the repoint covers it either way.)

- **A story's tasks are paginated.** `Studio_list_tasks_by_session` returns 20 at a time. "All the tasks" means paging until `hasMore` is false — a first-page fetch silently drops the rest of the story.

## Phase 0 — Opening

The **banner** is printed for you by the plugin's `UserPromptExpansion` hook the moment `/fairmind-develop` is invoked — you do **not** print it. (A banner run from the command body as a Bash *tool* call is collapsed by the client to "Ran 1 shell command" and never shown; the hook emits it as a rendered `systemMessage` instead.) Your first action is the connected-mode check:

**Check connected mode** (see above): if no Fairmind MCP tools are available to you, stop here with a clear "not connected" message and the pointer to `/fairmind-loop`. Only continue when they are. ⚠️ **Test for the FAMILY, not for the literal `Fairmind`.** The server key is whatever the checkout configured and only has to match `^fairmind` case-insensitively (`_FAIRMIND_NAME_RE` in `scripts/_mcp_config.py`) — `Fairmind` on prod, `Fairmind-dev` on dev — so the tools may reach you as `mcp__fairmind-dev__Studio_get_task` and a check for the exact `mcp__Fairmind__` spelling would stop this command on a perfectly connected repository. Use whichever mount you actually have for every Fairmind call below; the `allowed-tools:` line above can only spell one, so a different mount asks you for permission rather than refusing.

Then repoint the context at the work starting now (`<ref>` is the command's argument):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/loop_open.py --repoint --mode develop --task-ref <ref> --base-path .fairmind
```

`.fairmind` is deliberately wide at this point: the real `base_path` is `.fairmind/<project-slug>/<session-slug>`, and those slugs are only known after Phase 1a queries Fairmind. Narrow it in Phase 2, once you know them.

Everything after this is silent preparation until the plan lands: no play-by-play of which file or tool you are reading.

## Phase 1 — Plan (you fetch, the Technical Lead plans)

🔴 **The fetching is yours, not the sub-agent's, and this is not a style choice.** A
sub-agent's `tools:` line is a literal roster that cannot follow the per-checkout mount name
described above, so an agent granted `mcp__Fairmind__Studio_get_task` is simply blind wherever
the key is spelled otherwise. You inherit the session's real mounts; the Technical Lead does
not, and since 2026-09-12 holds no Fairmind tool at all.

### Step 1a — resolve the context and stage the inbox

1. `mcp__Fairmind__General_list_projects` and `mcp__Fairmind__General_list_work_sessions` →
   the project and session, **name and id for each**. Slugify both the way the Technical
   Lead does (lowercase, non-alphanumerics to hyphens) so you can name the base path:
   `FAIRMIND_BASE=.fairmind/<project-slug>/<session-slug>`.
2. Retrieve what the run needs and **write it verbatim** under `${FAIRMIND_BASE}/inbox/`:

   | File | From |
   |---|---|
   | `task.json` (one per task) | `Studio_get_task` |
   | `user-story.json` | `Studio_get_user_story`, `Studio_get_related_user_stories` |
   | `requirements.json` | `Studio_list_functional_requirements_by_session` + `..._technical_...` |
   | `tests.json` | `Studio_list_tests_by_userstory`, falling back to `..._by_project` |
   | `documents/` | `General_rag_retrieve_documents_for_session`, then `General_rag_retrieve_documents`, then the story's attachments |
   | `input-sources/` | `General_list_input_sources_by_session` — the session's input sources, **images included**; list every one by name even when you cannot read it. For an image one, fetch it with `General_get_input_source_image_content` (`document_id` only) when that tool is on your mount, then **look at it and write what you see** to `input-sources/<image name>.md` (below). Its failure strings (not an image, not found, over 4MB) and the tool's absence are both staged the same way as "not read" |

   **An image reaches the team as a description you write, not as a file.** The tool hands
   you the picture; no client gives you its bytes to save, and the team cannot call the tool.
   `input-sources/<image name>.md` holds, from the image alone: its `document_id`; every
   visible text word for word; every control with its state; and **where each element sits
   relative to its neighbours** (above, below, left, right, inside which group), top to
   bottom. Write "not legible" where you cannot tell, never a guess. Do not shorten it: what
   you leave out, the engineer cannot build. If you were given no picture (your client
   showed only text), that is "not read".

   Resolving a **user story** means the story *and every task under it*: there is no
   "tasks by user story" door, so filter `Studio_list_tasks_by_session` (or `..._by_project`)
   by `userStoryId` and **page until `hasMore` is false** — the page size is 20 and an unpaged
   call silently drops the rest of a large story.

   **A task listing that comes back empty at the project level is not proof the work
   doesn't exist.** `Studio_list_tasks_by_project` (and `..._by_session` filtered to zero)
   only surfaces tasks saved to the project context; a task created inside a Studio work
   session and never saved there stays invisible to that listing by design. Before staging
   a ref as "no tasks found":
   - You already have the session list from step 1 above — for the user's own sessions and
     any public one, also call `Studio_list_tasks_by_session` directly (not filtered by
     `userStoryId`), **paging each until `hasMore` is false**, and check whether it surfaces
     tasks the project-level listing missed. Page the session list the same way.
   - Stage any you find under `${FAIRMIND_BASE}/inbox/sessions.md`, naming the session each
     lives in and that it is **not saved to the project context** (`savedToContext: false`).
     The Technical Lead reads this and asks the user whether to use them — it does not fold
     them silently into the ordered task list.
   - Read a task's effective status as `implementation.state`, falling back to `status`,
     falling back to `ready` when neither field is present — that is what Studio itself
     shows, and the raw `status` field alone can be stale. Prefer an `effectiveStatus` field
     when the task payload carries one.
3. Write `${FAIRMIND_BASE}/inbox/inbox.md`: what you fetched, **what came back empty, and
   what failed**. Those last two are different facts and lead to opposite actions — an empty
   set is something to proceed on, a failed call is not. Say which listings you paged, and
   whether the session-scoped fallback above found anything the project-level listing did
   not.

### Step 1b — dispatch the planner

Dispatch **one** `Technical Lead / Architect` sub-agent. It bootstraps the workspace, pulls the work, finds the roadmap, writes the work packages, and **returns**. Its brief must be explicit that it plans and does not dispatch:

> This is an **interactive develop** run — never enter loop mode, never set `mode: "loop"`, and skip the loop contract/budget phase. Resolve `<ref>` and prepare the work, then STOP and report — do not engage any other agent (you have no `Task` tool; the orchestrator dispatches the team).
> 0. Your context is already on disk: read `${FAIRMIND_BASE}/inbox/`, starting with `inbox.md`. You hold no Fairmind tool and must not look for one; an input that is neither in the inbox nor in your brief is a gap to report, never one to fetch.
> 1. Phase 0 bootstrap: the project and session slugs are in your brief and in `inbox.md` — build the `.fairmind/<project>/<session>/` tree and `context.json` from them. **Merge** `.fairmind/active-context.json` — set `base_path` and the identity fields, and set `fairmind: "configured"` (you reached the platform), but keep the `mode: "interactive"` the command already wrote; do not overwrite it.
> 2. Resolve the ref against the inbox. A **task** → that task's `task.json`. A **user story** → the story and *every* task staged under it; if `inbox.md` does not say the listing was paged to exhaustion, say so rather than assuming the set is complete. If `inbox/sessions.md` exists, it lists tasks found in a work session but not saved to the project context — report those by name and session, and ask the user whether to use them before including them in the order; a task that file records as confirmed by the user is an ordinary task: plan it.
> 3. Find the implementation roadmap in `inbox/documents/` and persist it under `execution_plans/`. Derive the task order from it. No roadmap → `.no-roadmap` marker, order by dependencies then priority.
> 4. Turn `inbox/tests.json` into one markdown file per test under `requirements/tests/` (the QA Engineer's single source of truth), or the `.no-tests` marker when it is empty by design.
> 5. Write one work package per task and role, and the conductor summaries. Every work package's `## Verbatim Source Material` section carries the acceptance criteria, constraints, and ordering/sequencing statements from the story AND the task copied word for word — never paraphrased — and its `## Session Inputs` section lists every mockup or attachment staged under `inbox/input-sources/`, naming any that could not be read.
> Report back: the ordered task list with the reason for the order, the roadmap document you used (or that none exists), the work-package paths, every session-only task found and not yet confirmed, every unreadable mockup/attachment, and every other gap or risk you found.

## Phase 2 — Confirm the plan (the one mandatory human touchpoint)

Narrow the scope to the real workspace now that the slugs exist:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/loop_open.py --repoint --mode develop --task-ref <ref> --base-path .fairmind/<project-slug>/<session-slug>
```

**Ask the company brain before you put a question to the user.** Decisions already recorded there may answer part of what you are about to ask (the order, the budget, the gaps). Before composing the questions:

1. Run `python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/brain_answer_hook.py --mode`. It prints `off`, `suggest` or `answer`. Continue only when it prints `suggest` or `answer`; when it prints `off`, skip every step below and ask as usual.
2. Call `mcp__Fairmind__Brain_answer` with `questions` (each question and the labels of its options), `apply: true` in `answer` mode and `apply: false` in `suggest` mode (nothing is skipped in `suggest` mode, so nothing is applied), and `session_ref: "${CLAUDE_SESSION_ID}"`.
3. In `answer` mode, drop every question whose verdict is `answered`. Only an `answered` verdict removes a question, and only in `answer` mode: in `suggest` mode drop nothing.
4. For each dropped question, print `◆ Fairmind Brain: answered "<question>" with "<answer>" — <decided by a person | decided by an agent | decider not recorded>, <date>`. The person can overrule any of them in their next reply; when they do, run `python3 "${CLAUDE_PLUGIN_ROOT}"/scripts/brain_answer_hook.py --hold --session '${CLAUDE_SESSION_ID}' --question '<question>' --node '<node_id of the decision>' --decision-id '<its decision_id, when the reply names one>' --choice '<answer>'` (single quotes around every value, and a single quote inside one written as `'\''`, because double quotes would let the shell run backticks and `$` in the question), then ask that question again through `AskUserQuestion` with the same text and the same options. The choice they make is recorded as replacing the decision; do not record it yourself.
5. Ask the `suggested` questions as usual, and in `suggest` mode the `answered` ones too, showing the brain's choice as the suggested option: a proposal says it is only proposed, a confirmed decision says when it was recorded.
6. When the reply's `status` is not `ok`, or the tool is unavailable, ask everything.

Then present, in this order, and **wait**:

1. **The ordered task list** — one line per task, with what it delivers.
2. **Where the order comes from** — the roadmap document by name, or "no roadmap found: ordered by dependencies, then priority". Two distinct questions, in order: first, *is this the right document?* — a retrieved doc is a candidate, so have the user confirm it is the roadmap they mean. Then, once confirmed, its order is the **default**: if it conflicts with a task's own steps, the roadmap wins — say so out loud. The user may still override the order explicitly; what you must never do is silently pick the roadmap over an order the user stated, or silently pick your own over the roadmap.
3. **The dispatch budget** — a **floor**, not a cap: `1 + tasks × 3` (one Technical Lead plan already spent, plus engineer + QA + review for each task; the closing report is your own message, not a dispatch). On top of that, budget for what the run may still need and cannot pre-count: **up to two repair dispatches** per failing task, and a **Security Engineer** for each task that warrants one. Present the floor and these add-ons together so the confirmed number is not one a single failing task blows through. The run **stops between tasks** for your go-ahead; offer the alternative (run through, report at the end) rather than assuming it.
4. **Gaps** — a task with no acceptance criteria, a story with no tests, a missing blueprint, a session-only task not yet confirmed for use, or a mockup/attachment the engineer cannot read. These do not block, but they are the things that will make the review inconclusive.

The user confirms or adjusts the order, the budget, and the stop-between-tasks default before a single line of code is written.

**When the user takes a session-only task**, it has no work package yet. Before Phase 3: fetch it and its story, requirements, tests and session input sources exactly as Step 1a does, stage them in the inbox, record the user's confirmation in `inbox/sessions.md`, and dispatch the planner again (count it in the budget) to write its packages and the new order. Show that order and wait. Never dispatch an engineer on a task whose work package has no `## Verbatim Source Material`.

## Phase 3 — Implement, task by task

For each task, in the confirmed order:

1. **`Software Engineer`** — brief it with its work-package path, `fairmind-tdd`, and the acceptance criteria. It implements the `## Verbatim Source Material` section's criteria and constraints exactly, and preserves the integration order/sequencing/loop structure the story or task describes — a deviation is flagged back to you, never made silently. It writes its own journal; the `SubagentStop` hook refuses its completion otherwise.
2. **`QA Engineer`** — brief it with the test files under `${FAIRMIND_BASE}/requirements/tests/`. It reads them from disk; it does not re-query Fairmind.
3. **`Code Reviewer`** — the diff for this task against the work package's `## Verbatim Source Material` section, built into an explicit checklist with one entry per criterion/constraint, checked off item by item. It also confirms the diff preserves the order/sequencing/loop structure from that section; a change there is reported to you as a finding, not waved through because the checks still pass.
4. **`Security Engineer`** — **only when the task touches** authentication, authorization, secrets, cryptography, payments, personal data, or an externally-reachable input. Say why you did or did not engage it; do not run it by reflex.
5. **Fixes** — send failures back to the `Software Engineer` with a targeted fix package, at most **twice**. Still failing after the second round means the problem is not a coding slip: stop the task, summarise what fails and the two attempts, and hand it to the user. Do not keep re-dispatching.
6. **Stop** and report the task's outcome before starting the next one, unless the user chose run-through.

Track progress with `TodoWrite` so the user can see where the run is without asking.

## Exit

1. **Report** — per task: delivered / failed / handed back, the review verdict, the journals. Then the run totals against the budget. State plainly that this was a human-reviewed run, not a gated one.
2. **The final approval gate — this is what "done" means here.** There is no executed gate, so *your approval of the completed work* is the entire stop condition. Present the report and **wait for the user to approve it**, even in run-through mode — run-through skips the between-task check-ins, not this. Do not treat the plan approval in Phase 2, or a passing review, as this approval: those are about *what to do* and *whether a step succeeded*; this is the human signing off on the result. Nothing below happens until the user approves; if they reject, the rejected tasks go back to Phase 3, not forward.
3. **Write back to Fairmind — a second, separate ask.** Only after the approval above, and asked for on its own: advance the task status (`Studio_bulk_update_status`) and attach the journals (`Studio_process_journal`). This mutates the platform outside this repo — never automatic, never folded into the approval in step 2.
4. **Offer the stronger guarantee** — for any task whose acceptance criteria are machine-checkable, offer `/fairmind-loop <task-ref>`: the same work, driven by an executed gate instead of by a review.
