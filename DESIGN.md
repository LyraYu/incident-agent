# Design Document — Incident Investigation Agentic AI Assistant

Yu Yue · July 2026, data replaced December 2026

This system helps equipment engineers investigate machine downtime. It takes a
free-text incident description, gathers evidence from the plant dataset
through tool calls, and produces a structured investigation report with an
escalation verdict. The plant dataset is synthetic: every tool, person, lot
and reading in it is made up, and `scripts/make_dataset.py` rebuilds it from
a fixed seed.

One principle drives the design: **the model investigates and writes; code
owns everything that must be correct.** The escalation verdict, the factual
gate on the report, and the repair loop are all deterministic. Section 6
presents the test data behind this claim.

## 1. Solution architecture

```
 free-text incident description
            │
            ▼
 ┌─ agent loop (Gemini, ≤12 rounds) ──────────────────────────┐
 │  identify equipment → resolve alarm → gather evidence      │
 │  → check_escalation → write report                         │
 │  (6 read tools + rule engine; misses return found:false)   │
 └─────────────────┬───────────────────────────────────────────┘
                   │  report text + tool trace
                   ▼
      lock the incident record from the trace          [code]
                   ▼
      authoritative verdict = check_escalation(record) [code]
                   ▼
      cross-check: ids, rules, contacts, facts         [code]
                   ▼
      issues found? → one reflection pass
                      adopt only if strictly better    [code]
                   ▼
      InvestigationResult { report, verdict, issues, trace }
```

| Module | Responsibility |
|---|---|
| `agent.py` | investigation prompt, orchestration, cross-check, reflection |
| `tools.py` | 7 dataset tools, including the deterministic escalation rule engine |
| `llm_client.py` | Gemini client, tool declarations, manual tool loop, retry |
| `models.py` | pydantic models for tool outputs, verdict, and the final result |
| `data_loader.py` | loads the Excel workbook once, cached and read-only |
| `config.py` | model and data-path configuration |
| `api.py` | FastAPI shell over `investigate()` |
| `ui.py` | engineer-facing web page: investigate and follow up in one place |

The web page (`/ui`), the CLI and the REST API are all thin shells over the
same `investigate()` function, so every test result applies to all three
interfaces. The service also ships with a Dockerfile for one-command
startup; the venv path remains the development workflow.

## 2. Agent workflow and orchestration

The model runs the whole investigation in a single tool loop. Its system
prompt fixes a numbered procedure: identify the equipment, resolve the alarm,
gather evidence (similar incidents, maintenance, sensor readings, SOP), call
`check_escalation`, and write the report in a fixed layout. Keeping
everything in one loop means the evidence stays in the model's context while
it writes — the report is grounded in tool results the model has just seen,
and each investigation normally costs one model conversation; a reflection
pass, when needed, adds a second (section 5, decision C).

After the loop, code takes over in four steps:

1. **Lock the incident.** The equipment lookup returns the equipment together
   with its open incident. That record — id, timestamp, downtime, affected
   lot — is read from the trace and becomes the single source of truth.
2. **Compute the verdict.** Code calls the rule engine with the five inputs
   taken from the locked record. The model also calls `check_escalation`
   inside the loop (it needs the result to write the escalation list), but
   that call only informs its writing; the authoritative verdict never
   depends on the model transcribing parameters correctly.
3. **Cross-check the report** against the dataset and the verdict
   (section 5, decision B).
4. **Reflect once if needed.** If the cross-check finds issues, the model is
   asked to fix exactly those issues. The revision is adopted only if it is
   non-empty and strictly reduces the issue count; otherwise the original
   ships with its issues visible in `cross_check_issues`.

Not every investigation ends in a report — the loop can also return a
clarification request, and the routing depends on what exactly is unknown.
An unknown equipment blocks the investigation: the pipeline stops before any
verdict and asks the user to verify the name (TC005). A known equipment with
no open incident also stops — the system asks for the incident details
rather than inventing them (CUST-C). An unknown alarm code on a known
equipment does not stop: the incident record already holds the real code, so
the investigation proceeds on the record and states the correction
explicitly, naming both codes (CUST-A). Only when there is no incident
record to fall back on does an unidentified alarm produce a clarification
request.

A finished investigation can be questioned. `follow_up()` continues the same
model conversation (the tool loop keeps its history when given one), with the
read tools available and the answer passed through the same fabricated-id
scan as the report. The reflection pass deliberately runs outside this
history, so repair chatter never pollutes the follow-up context. The REST API
exposes this as a `session_id` on each investigation and a `/follow_up`
endpoint; the CLI as an interactive `chat` mode; the web page as a follow-up
box under the report. Sessions are held in process memory — a production
deployment would externalize the store and add expiry.

The tool trace records every call the model made, so a reviewer can see
exactly how the evidence was gathered.

## 3. Tool design

| Tool | Purpose |
|---|---|
| `get_equipment_details` | equipment master data **plus its open incident** |
| `get_alarm_details` | one alarm by code/description, or all alarms for a tool type |
| `get_similar_incidents` | same equipment + same alarm, newest first (max 5) |
| `get_maintenance_history` | recent maintenance for one equipment (max 5) |
| `get_sensor_readings` | sensor time series for one incident |
| `get_sop` | troubleshooting steps for an alarm code |
| `check_escalation` | deterministic rule engine → full verdict |

Three designs carry most of the weight:

**The equipment lookup includes the open incident.** `get_equipment_details`
joins the open incident into its result, so one call establishes every fact
the investigation depends on: the real incident id, timestamp, downtime, and
affected lot. The model never assembles these from separate lookups, and the
orchestrator reads the verdict inputs from this same record.

**Alarm lookup has a precise mode and an explore mode.** Passing a code or an
exact description returns one alarm; passing a tool type lists that type's
alarms so the model can match vague wording ("pressure alarm") against real
candidates instead of guessing a code ("slurry warning" in TC002).

**The rule engine trusts nothing it can recompute.** `check_escalation`
recomputes recurrence counts directly from `incident_history` rather than
accepting counts from the caller, resolves equipment and alarm names to ids
before matching so a name/id mismatch cannot silently produce zero matches,
and returns every rule check — triggered or not — with the observed facts it
was judged on.

At the loop boundary, a missing record becomes `{"found": false, ...}` and a
malformed call becomes an error payload the model can react to. A bad tool
call never crashes the loop.

## 4. Prompting strategy

The system prompt has three parts: a numbered procedure, an exact report
layout, and grounding rules.

- **The prompt is a procedure.** It spends its budget on ordered steps
  and extraction targets, not on role descriptions. Each step names the tool
  to use and what to carry forward.
- **The output format is exact.** The escalation list format is specified
  down to the line: role, name, engineer id, email copied verbatim from the
  tool result. If no rule triggered, the model must write exactly `None` and
  is forbidden from discussing untriggered rules. Constraining the shape also
  removes the degrees of freedom in which fabrication happens — a model that
  may only echo tool data or write `None` has nowhere to invent a contact.
- **When the user and the records disagree, the records win.** If the user's
  account conflicts with the data (a different time, a non-existent alarm
  code, or "twice last week" against three recorded occurrences), the prompt
  requires an explicit correction using the records.
- **The counts say what they include.** The rule engine's recurrence counts
  are self-labeling — its output strings say "including the current
  incident" — so any count the model quotes carries its own frame of
  reference. This removed the "3 vs 4" wording drift without adding a single
  check.
- **The error message contains the fix.** When the cross-check flags a
  missing escalation line, the issue text includes the exact corrective line.
  The reflection pass then performs a mechanical substitution instead of a
  new investigation — in testing this took the repair rate from partial to
  100% (section 6).

## 5. Key implementation decisions and assumptions

**A. The escalation verdict is computed by code from the locked incident
record.** Escalation is a policy decision over facts held in the system of
record; a probabilistic component adds risk and no value on that path.
Stress testing made the risk concrete: under a deliberately weak model
(`gemini-3.1-flash-lite`), the model's own `check_escalation` call omitted
the `affected_lot` parameter in roughly half of all runs — which, if trusted,
silently drops a notification rule. With the verdict computed from the
record, the same fault is caught by the cross-check and repaired.

**B. The cross-check tests only determinable faults.** Five checks, each with
a ground truth: (1) every id cited in the report exists in the dataset; the
prefix pattern is derived from the dataset's own ids rather than hand-listed,
so a new prefix appearing in the data is covered without a code change;
(2) every triggered rule appears in the report; (3) each cited rule carries
the correct contact email; (4) every prior incident behind the 30-day
recurrence count is cited, so the reader can trace the count (the rule
engine returns these ids with the verdict); (5) the incident's own id, alarm
code, and lot appear. Prose wording is deliberately out of scope (see
Limitations).

**C. Reflection is bounded and verified.** One pass that fixes only what was
flagged, adopted only if the issue count strictly decreases. This keeps the
worst-case cost at two model conversations and makes failure honest: a report
that could not be repaired ships with its issues visible rather than being
retried indefinitely.

**D. Correctness does not depend on the model tier.** The
default is `gemini-3-flash-preview` (thinking level `low`). The same code was
stress-tested on the weaker `gemini-3.1-flash-lite` with zero silent errors
(section 6); switching models is a two-line change in `config.py`. For
production, this means the model tier can be chosen on cost without risking
correctness.

**E. Follow-up memory reuses the investigation's own conversation.** Rather
than a separate memory subsystem, the tool loop simply keeps its message
history when handed a list, and `follow_up()` continues it. One design rule
protects the deliverable: the report and verdict are final — follow-ups may
query and explain, and the prompt instructs the model to decline requests to
revise the verdict, pointing to the rule engine. Answers pass the same
fabricated-id scan as reports.

**Enhancements considered and declined.** Multi-agent decomposition,
streaming, and vector search were all considered. On this task, each costs
more than it returns.

- *Multi-agent decomposition* splits the investigation across several agents.
  Every step here depends on the previous one, so there is little parallelism
  to win. The split would only add handoffs and more prompts to maintain.
- *Streaming* sends text to the engineer while it is being generated. Here
  the report must first pass the cross-check and, when needed, the reflection
  repair. Streaming would show a draft before verification, and a correction
  would arrive after the engineer had already read the wrong version.
- *Vector search* replaces exact lookups with similarity search. On thirteen
  small, fully structured sheets the exact lookups are already complete and
  correct, so an embedding index adds a dependency and swaps exact matching
  for approximation. The roadmap below says when that changes.

**Production roadmap.** When an investigation is resolved, its confirmed
root cause and corrective action should flow back into `incident_history` —
drafted by the agent, committed only after an engineer signs off. The write
path would mirror the system's core rule (the model drafts, deterministic
gates guard, a human approves) so the knowledge base cannot be polluted by an
unreviewed model output. Once that loop accumulates history at scale, two
deferred items become worth building: semantic search over past
investigations (engineers asking "how was that vibration issue fixed" in
natural language), and an externalized session store with expiry.

**Assumptions**

- `current_incidents` is the system of record. User-supplied values that
  conflict with it are corrected in the report, not adopted.
- `lot_wip` is not read by any tool: the incident record is the
  authoritative source for lot impact.
- The prompt anchors the investigation at the date of the newest open
  incident (2026-09-15 in this dataset). The date is read from the data,
  not hard-coded, and is not treated as a hard clock.
- In the dataset, background history rows are older than 2026-08-10, so only
  the hand-written rows fall inside any 30-day recurrence window. This keeps
  every expected verdict traceable to a few named rows.

**Limitations**

- The cross-check guards identifiers, escalation facts, and the verdict. It
  does not parse prose semantics: in batch logs the model occasionally
  attaches a wrong time window to a list of (real) incident ids (e.g.
  counting a 7-week-old incident inside "the last 30 days"), slips a year in
  a date (2024 for 2026), or over-reads in-range sensor noise as a signal.
  Observed in well under 10% of runs, never affecting the verdict or the
  recommended actions; prose-level semantic checks were judged not worth the
  complexity.
- The fabricated-id scan only recognizes id prefixes that exist in the
  dataset; an invented id with a novel prefix passes the scan (it is still
  caught by the contact-email check when it appears in an escalation line).
  Symmetrically, a user-supplied wrong code that reuses a known prefix (say
  RFP999) would be flagged by the scan even when the report cites it only to
  correct it — a visible false alarm, never a silent one.
- One investigation covers one incident. Given a description that names
  several equipments, the model may well write a report section for each,
  but the deterministic layer anchors to the first incident it retrieved:
  the authoritative verdict, the incident-fact checks, and the reflection
  gate cover that incident only, and the API's `escalation` field
  describes it alone. Any further sections are model prose guarded only
  by the fabricated-id scan. The supported path is one call per incident.

## 6. Testing and reliability evidence

**Offline tests** (`pytest -q`, no API key, ~5 s): fifteen tests. They cover
the five test cases in the dataset (verdict rule sets, escalation semantics,
a clean cross-check), the extra scenarios (unknown alarm, minimal input, no
open incident, no rule triggered, severity alone), a follow-up answer scan,
and guardrail tests for the safety net itself: a report that misses a
triggered rule, cites a fabricated engineer id, or leaves out a prior
incident from the 30-day count must be flagged with the exact corrective
line, and the reflection pass must repair it and write the corrected report
back into the session. The same tests run on GitHub Actions on every push.

**Live evaluation** (`python eval.py --runs 5`): all nine cases were run five
times against each model tier with the same code, prompts and deterministic
scoring. The runs were made on GitHub Actions (`live-eval` workflow); both
matrices are committed (`eval_results.md`, `eval_results_flashlite.md`).

| | `gemini-3.1-flash-lite` (stress) | `gemini-3-flash-preview` (default) |
|---|---|---|
| runs | 45 (9 cases × 5) | 45 (9 cases × 5) |
| passed | 43/45 | 45/45 |
| escalation verdict correct (report runs) | 35/35 | 35/35 |
| fabricated ids shipped | 0 | 0 |
| issues shipped in a report | 0 | 0 |
| repaired by the reflection pass | 4 runs | 0 |
| failures (all visible in the matrix) | 2 × CUST-A report did not name the user's wrong alarm code | — |

Every failure was a citation in the prose, found by the scorer, and none
touched the deterministic layer: the verdict, the escalation contacts and
every cited id were correct in all 90 runs. The CUST-A gap (stating the
correction explicitly) is a prompt-level behaviour and shows the expected
difference between tiers: 5/5 on the default model, 3/5 on the weak one.

**What the synthetic dataset found.** In the first run on this dataset, the
default model passed 41/45. All four failures were in TC001: the report
cited the two repeats from last week but left out a third, 18 days earlier.
That third incident is what lifts the 30-day count to four and triggers
R004, so a reader could not check the escalation against the report. The
original dataset never showed this, because all of its repeats fell within
one week. The fix followed the design principle: the rule engine now returns
the ids behind the 30-day count, the cross-check requires each of them, and
the prompt asks for them. After the fix, TC001 passed 5/5 on both tiers; on
the weak tier three of those runs were repaired by the reflection pass after
the cross-check flagged them. Before the fix, the weak tier passed TC001
only 1/5.

Earlier development-time batches (30+ runs on the weakest case) showed the
weak tier leaving out a required verdict parameter in about half of all
runs; that observation led to the verdict-by-construction design in
decision A.
