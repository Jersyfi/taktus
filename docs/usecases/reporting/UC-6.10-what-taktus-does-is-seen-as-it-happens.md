---
id: UC-6.10
title: What Taktus does is seen as it happens
component: reporting
epic: E6
serves: [P2, P7, P9, P14]
state: building
version: 1.0.0
tests: [tests/components/reporting/test_visual_vocabulary.py::test_a_reproducible_kind_is_drawn_apart_from_a_variable_one, tests/components/reporting/test_visual_vocabulary.py::test_a_persons_step_and_a_waiting_step_differ_from_both_and_from_each_other, tests/components/reporting/test_visual_vocabulary.py::test_exact_is_marked_and_no_other_class_carries_its_mark, tests/components/reporting/test_visual_vocabulary.py::test_no_token_is_a_colour, tests/components/reporting/test_visual_vocabulary.py::test_an_idle_system_draws_no_motion, tests/components/reporting/test_visual_vocabulary.py::test_without_motion_nothing_moves_and_nothing_is_lost, tests/components/reporting/test_visual_vocabulary.py::test_every_element_has_a_text_equivalent_with_its_method_class_and_state, tests/components/reporting/test_visual_vocabulary.py::test_a_representation_that_draws_an_llm_step_as_reproducible_fails, tests/integration/test_live_changes.py::test_changes_recorded_through_another_process_arrive_within_5_seconds, tests/integration/test_live_changes.py::test_with_the_notification_dropped_changes_arrive_within_the_same_bound, tests/integration/test_live_changes.py::test_a_reader_that_reconnects_to_another_replica_misses_nothing_and_sees_nothing_twice, tests/components/reporting/test_run_level.py::test_every_element_hands_over_the_vocabularys_glyph_with_motion_and_without, tests/components/reporting/test_run_level.py::test_only_the_running_step_moves_and_without_motion_it_has_its_still_mark, tests/components/reporting/test_run_level.py::test_an_idle_run_draws_no_motion, tests/components/reporting/test_run_level.py::test_the_text_equivalent_carries_the_states_the_wait_and_the_figures, tests/components/reporting/test_run_level.py::test_a_run_the_predicate_withholds_is_absent_whoever_hands_it_over, tests/adapters/rest/test_levels.py::test_a_run_the_reader_may_not_see_is_answered_as_one_that_does_not_exist, tests/integration/test_run_level.py::test_a_registered_process_s_run_is_found_at_the_run_level, tests/components/reporting/test_process_level.py::test_every_element_hands_over_the_vocabularys_glyph_with_motion_and_without, tests/components/reporting/test_process_level.py::test_a_step_moves_only_while_a_run_of_the_version_runs_it, tests/components/reporting/test_process_level.py::test_the_autonomy_statement_is_shown_with_the_process, tests/components/reporting/test_process_level.py::test_each_step_says_how_it_works, tests/components/reporting/test_process_level.py::test_a_run_the_predicate_withholds_is_neither_drawn_nor_counted, tests/adapters/rest/test_process_level.py::test_a_new_version_changes_the_graph_with_nothing_else_edited, tests/adapters/rest/test_process_level.py::test_a_process_the_reader_may_not_see_is_answered_as_one_that_does_not_exist, tests/integration/test_process_level.py::test_a_registered_process_is_found_at_the_process_level_and_moves_with_its_runs, tests/components/reporting/test_overview.py::test_how_busy_a_process_is_counts_its_runs_by_the_run_components_definitions, tests/components/reporting/test_overview.py::test_only_a_step_running_now_moves_and_its_glyph_is_the_vocabularys, tests/components/reporting/test_overview.py::test_an_idle_tenant_draws_no_motion, tests/components/reporting/test_overview.py::test_every_element_has_a_text_with_the_same_figures, tests/components/reporting/test_overview.py::test_no_element_can_hold_a_person, tests/components/reporting/test_overview.py::test_a_process_or_run_the_predicate_withholds_is_absent_and_not_counted, tests/adapters/rest/test_overview.py::test_a_process_is_found_in_its_area_with_how_busy_it_is, tests/integration/test_overview.py::test_a_working_run_is_counted_and_its_end_shows_the_process_idle_within_5_seconds, tests/adapters/connectors/test_owner_channel_chat.py::test_a_run_asked_for_in_the_chat_is_answered_with_its_text_and_a_link_to_it_live, tests/adapters/rest/test_levels_in_a_channel.py::test_the_owner_s_chat_receives_the_run_level_s_text_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_a_process_is_answered_with_its_graph_in_words_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_what_the_asker_may_not_see_is_answered_as_what_does_not_exist, tests/components/reporting/test_levels_in_a_channel.py::test_an_answer_that_would_carry_a_secret_is_not_sent, tests/components/reporting/test_levels_in_a_channel.py::test_a_message_at_another_address_or_from_nobody_placed_is_not_taken, tests/integration/test_every_level.py::test_a_completed_step_is_found_at_all_four_levels, tests/components/reporting/test_origin_level.py::test_the_path_runs_from_the_result_back_through_steps_and_sources, tests/components/reporting/test_origin_level.py::test_every_glyph_is_the_vocabularys_and_nothing_moves, tests/components/reporting/test_origin_level.py::test_a_step_on_the_path_the_reader_may_not_see_is_absent, tests/components/reporting/test_origin_level.py::test_a_result_the_reader_may_not_see_is_absent, tests/components/reporting/test_vocabulary_origin_forms.py::test_every_status_of_a_decision_request_has_its_form_once, tests/components/reporting/test_vocabulary_origin_forms.py::test_a_result_carries_its_class_and_exact_keeps_its_own_mark, tests/components/reporting/test_vocabulary_origin_forms.py::test_a_representation_that_draws_one_another_way_fails, tests/components/reporting/test_run_level.py::test_a_decision_request_a_step_raised_is_drawn_with_its_status, tests/adapters/rest/test_origin_level.py::test_a_result_is_found_with_the_path_back_to_what_produced_it, tests/adapters/connectors/test_owner_channel_chat.py::test_the_overview_asked_for_in_the_chat_is_answered_with_its_text_and_a_link_to_it_live, tests/adapters/rest/test_levels_in_a_channel.py::test_the_owner_s_chat_receives_the_overview_s_text_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_the_overview_is_answered_with_every_elements_text_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_the_overview_is_told_to_nobody_but_the_owner_and_whom_the_owner_named, tests/components/reporting/test_levels_in_a_channel.py::test_an_overview_that_would_carry_a_secret_is_not_sent, tests/adapters/rest/test_figures.py::test_the_overview_s_counts_are_in_the_export_as_the_overview_counts_them, tests/adapters/rest/test_figures.py::test_the_run_and_process_levels_figures_are_in_the_export_as_the_levels_show_them, tests/adapters/rest/test_levels_in_a_channel.py::test_the_owner_s_chat_receives_the_origin_of_a_result_as_its_text_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_the_origin_of_a_result_is_answered_with_its_path_in_words_and_a_link_to_it_live, tests/components/reporting/test_levels_in_a_channel.py::test_an_origin_the_asker_may_not_see_is_answered_as_one_that_does_not_exist]
adrs: {ADR-0015: 3a42705e5561, ADR-0021: dc801ddd1c47, ADR-0026: ccc4bd1f5423, ADR-0029: 37c061ef032a, ADR-0055: 2d3e7c486dff, ADR-0059: c8d9c888629c, ADR-0063: c36342b4637a, ADR-0064: 7f5bcca4e022, ADR-0067: 1a981db2da26, ADR-0068: 30de8fb0594e, ADR-0069: 307215c67956, ADR-0322: 00c1113b42f8, ADR-0323: 39dfcb213057}
supersedes: null
---

# UC-6.10 — What Taktus does is seen as it happens

## 1. What must be achieved

A person who wants to know what Taktus is doing sees it, instead of reading it. Whatever Taktus
runs or manages has a **live representation**: a graph or a flow drawn from the records as they
are now, which moves when the work moves. A person can start from the whole and go down to a
single step, and back, without leaving the representation.

There are four levels, from the whole to the detail:

- **the overview** — the areas a reader may look into, the processes in each, and how busy each
  one is right now;
- **the process** — the steps of a process version as a graph, each step showing how it works;
- **the run** — where one run of that process stands: what is done, what is under way, what waits
  and on whom, and what it has consumed so far;
- **the origin of a result** — the path from a result back through the steps and inputs that
  produced it.

The intended impression is of a system one can watch at work, closer to a mind than to a machine
room. That impression is the design intent, not a claim about how Taktus works. The conditions
below define what it means. One of them matters most: the representation shows which steps are
reproducible and which are not, so that the impression never suggests that everything in Taktus
is a language model.

An **explanation** — why Taktus did something — is not required to be a picture. It is text,
placed at the element of the representation it explains.

## 2. How it is verified

- **Every level exists.** For every process version a reader may see, there is a representation of
  each of the four levels. A test registers a process, starts a run and completes a step with a
  result, and finds the overview, the process graph, the run and the origin of the result.
- **Drawn from the records, never by hand.** Every representation is produced from the records of
  the component that owns them (ADR-0029). No drawing is stored. A test registers a new process
  version and finds its graph changed with nothing else edited.
- **Live.** A change of a run's state — a step started, completed, failed or halted, a decision
  awaited — reaches every open representation of that run within 5 seconds, without the reader
  reloading.
- **Motion means something.** Every moving or pulsing element corresponds to work, or to a check
  Taktus makes, recorded at that moment. A test with no activity in the records finds nothing drawn
  moving but the heart: an idle system looks idle: nothing moves but the heart, which ticks once for
  each check Taktus makes and goes flat when it stops checking.
- **One visual vocabulary.** How a method kind, an exactness class and a state are drawn is defined
  once and used by every representation. A test fails a representation that draws them any other
  way.
- **Reproducible and variable are told apart.** The four reproducible method kinds (`rule`,
  `statistics`, `ml`, `neural`) are drawn differently from the variable ones (`llm`, `worker`). A
  person's step (`human`) and a waiting step (`wait`) each look different from both. A step of
  class `exact` is marked as such. The difference is carried by form and motion, never by colour
  alone.
- **The autonomy statement is shown with the process** (ADR-0026): the level it runs at, and why.
- **Calm on request.** The reader can stop all motion. The system setting for reduced motion is
  respected from the first moment. Without motion, the same information is still shown.
- **Every representation has a text equivalent** carrying the same figures and states. It serves a
  reader who cannot see the representation, and a person taking a process over (UC-6.3).
- **Playful about the work, never about people.** No score, rank, badge or comparison has a named
  person as its subject. The two exceptions of UC-6.4 — a person's own contribution (UC-13.5) and a
  decider's own response times (ADR-0015) — stay visible only to that person by default.
- **Only what the reader is entitled to.** An element the reader may not see (UC-6.4) is absent
  from the representation. It is not greyed out, and it is not counted.
- **The same figures as everywhere.** Every figure in a representation has one definition and one
  value, read from the component that owns it, and is in the export (UC-5.7).
- **Beyond the web app.** A channel that can show a live representation receives it. A channel
  that cannot receives the text equivalent and a link to the live representation.

## 3. Where the boundary lies

**Not a builder.** A representation shows and explains; processes are not assembled by dragging
blocks (non-goals: *not a visual block builder as the primary interface*). Changing a process
stays with the plan and with pair editing. **Not a literal picture of a brain.** The intended
impression is a direction for design, not a motif to be drawn. **No technology, style or palette
is required.** Which library draws, which transport carries the changes and what it looks like are
architecture and design, decided when the web app is built; the transport needs an ADR. **Not
real time** below the 5 seconds of section 2. **Not a replay** of past runs as motion; a past run
is shown in its final state. **Not the role-based views themselves**: who may see which figure is
UC-6.4, and this use case draws within it. **Not a business-intelligence tool**, and nobody is bound
to it (UC-5.7). **Not the inside of a connected system**: a representation ends where Taktus hands
work to a worker or a connector, and shows what came back. For a worker, what came back includes
the events it reports while it works, which UC-6.14 shows.

## 4. What it rests on

The `reporting` component, which owns views and no figure (ADR-0029); role-based views (UC-6.4);
the export and the rule that no figure exists only in a view (UC-5.7); a person's own view
(UC-13.5) and the protective rule for response times (ADR-0015); the activity log (UC-6.1) and the
provenance chain (ADR-0021) as the records the run and the origin are drawn from; the process as a
directed graph of steps with method, reason and exactness class (`docs/architecture/control-plane.md`
§4, `docs/architecture/methods.md`); the autonomy statement (ADR-0026); the takeover test (UC-6.3).
Live changes need a way for the control plane to send state changes to a reader as they happen:
ADR-0055 decides it — Server-Sent Events read from the ledger, resumable by position, visible
only where the reader is entitled — before its code.

The roadmap's `0.3.0`, *visibility*, names a dashboard and a process diagram; blueprint UC-01 asks
for "process diagrams with their data" (`AF-01-dev-orchestration.md` §5). Neither version of the
project definition has this use case. The owner stated it on 2026-10-08 and accepted it as
written the same day (DEC-0055).

## 5. What is proven so far

The visual vocabulary is built, in the `reporting` component (ADR-0059), and so are the web app
and all four levels: the run (ADR-0063, #105), the process (ADR-0064, #190), the overview
(ADR-0067, #191) and the origin of a result (ADR-0068, #192). By the named tests:

- Every step is drawn as a cell. The four reproducible method kinds share a beaded membrane and a
  regular pulse; `llm` and `worker` share a fluid membrane and an irregular shimmer. A person's step
  and a waiting step each have a membrane and a motion of their own. Each method kind has its own
  nucleus.
- `exact` carries rings no other exactness class carries. No token of the vocabulary is a
  colour.
- Only a running step moves; a waiting step and every run never do, so an idle system draws no
  motion.
- Without motion, every motion is replaced by a still mark of its own, and nothing else changes.
- Steps are joined by vessels. A vessel into a running step carries that step's motion and no
  other vessel moves; without motion none does (`web/src/lib/graph.test.ts`).
- Every level opens with a sentence made from its own elements and figures, set as its heading
  and as the first line of its text. The overview draws every process as the cells of its
  active version; a cell moves only while a run of that version runs it.
- Every step and every run has a text that names its method kind, exactness class and state.
- A representation that draws an element another way than the vocabulary fails the check.

The run level:

- A registered process's run, started and completed by a daemon, is read at the run level over
  HTTP: every step with its method kind, exactness class and recorded state, every glyph passing
  the vocabulary's check with motion and without, and the run's figures equal to its own record as
  the read API gives it. A run waiting for a person says on what — account, cause, the role a
  decision is addressed to — and nothing in it moves.
- Only a running step moves; without motion each running step shows its still mark and nothing
  else changes; an idle run draws no motion.
- Every element's text names its method, class and state, what it waits on and what it used.
- A run the reader may not see is answered exactly as one that does not exist, by the one
  predicate the stream asks.
- The web app draws every token it is handed and no other. It reads the level at once and again
  on every change of the frame's one stream of the tenant that concerns the run, without a reload
  (ADR-0323); its tests are under `web/src/` (`make gate-web`).
- The drawing comes first and its text equivalent is on a switch (ADR-0322): in the picture mode
  the text stays in the page, hidden from sight and read by a screen reader; in the text mode it
  replaces the drawing. `web/src/lib/pulse.test.ts` holds both, and that a version's runs are
  listed once in either mode.
- Today draws the last 60 minutes as a Takt strip from recorded changes only. With no change in
  the hour it is flat and still; a past change is never replayed as motion; only a new arrival
  moves, once, and nothing where motion is not allowed (`pulse.test.ts`,
  `test_an_idle_tenant_draws_no_motion`). The history comes from
  `GET /changes/recent`; where that read fails, the strip holds only what arrived since the page
  opened, and says so.

The process level:

- A registered process is read at the process level over HTTP: the steps of its active version
  as a graph, each with how it works — method kind, exactness class, why that method, what was not
  chosen, where it falls back — and every glyph passing the vocabulary's check; with its autonomy
  statement, the level and why, and the runs of the version.
- A new version registered changes the graph with nothing else edited; the earlier version is
  still read by name.
- A run of the version, followed on the process's stream, arrives within 5 seconds, and the level
  read after it lists the run. A step moves only while a run of the version runs it.
- A process the reader may not see is answered exactly as one that does not exist; a run the
  predicate withholds is neither drawn nor counted.

The overview:

- The areas a reader may look into — the tenant, the one area until the organisation's structure
  is recorded — with every process in each, how many of its runs work and how many wait right now,
  and the steps running now. The counts are the run component's own definitions, `WORKING` and
  `WAITING`, and equal what the read API's runs give by them.
- A run of a registered process is counted as working while it runs; its end reaches a reader of
  the tenant's stream within 5 seconds, and the overview read after it shows the process idle.
- Only a step running now moves; a tenant where nothing runs draws no motion.
- A process or a run the reader may not see is absent and not counted; no element can hold a
  person; every element has a text with the same figures.

Beyond the web app (ADR-0069, #193):

- The owner-facing channel's chat cannot draw a level. The owner who asks there for a run —
  through the chat connector and the fake of its service — receives the run level's text
  equivalent, element by element, with the same states and figures as `GET /levels/runs/{id}`
  hands the web app, and the link under which the web app draws that run live.
- A process asked for there is answered the same way, with its steps and its runs.
- The overview asked for there (#204) is answered with every element's text — each area, each
  process and each step running now — line for line as `GET /levels/overview` hands it to the
  web app, with the same counts, and the link to the web app's root route, where it is drawn.
- The origin of a result asked for there, `show origin <run>/<step>`, is answered with its
  summary, the result, each step on its path and each source read, line for line as
  `GET /levels/origins/{run}/{step}` hands them to the web app, and the link under which the
  web app draws it. A result of another tenant, one nobody recorded and one of a step that
  produced none are answered alike, with the one sentence.
- The answer carries nothing its readers may not see: a run of another tenant is answered as
  one that does not exist; so is anyone but the owner or someone the owner named, and an answer
  that would carry a secret value. The overview neither draws nor counts another tenant's run.
  A message at another address of the channel is not taken.

The origin of a result, and every level found:

- A process registered on a daemon, a run started and its steps completed with a result: with
  one account key the reader finds the overview with the process, the process graph, the run,
  and the origin of the result.
- The origin is the path from the result back through the steps and sources that produced it,
  drawn from the provenance records and nothing else, across runs; nothing on it moves. A step
  on it whose run the reader may not see is absent and the path ends there.
- A result, a source a step read and a decision request have forms of their own; a result
  carries its exactness class, `exact` its own mark; every status of a decision request has its
  form; the check fails a representation that draws one another way. The run level draws the
  decision requests a step raised, with their status.

The same figures as everywhere: the overview's counts are in the export of UC-5.7, as the
overview counts them; so are the process level's and the run level's figures — the runs of the
active version as the process level draws them (`process.runs`), what a run has consumed so
far (`run.consumed`) and what each of its steps used (`step.consumed`), one row for each
quantity the run level names, with the level's own name and value, in `GET /figures` and
`GET /figures.csv`. They are read from the levels themselves, through the predicate the read
API asks: a reader of another tenant, or a role the figure is not entitled to, finds none of
them.

The sentences of sections 1 to 3 that DEC-0251 changed on 2026-12-10 are not built yet; they are
built in the web-app rework, before `1.0.0` (DEC-0260). The tests that change with them are
`test_exact_is_marked_and_no_other_class_carries_its_mark`, the test of *exact* keeping its own mark
(the boxed label of NTC-0299) and the idle test.
