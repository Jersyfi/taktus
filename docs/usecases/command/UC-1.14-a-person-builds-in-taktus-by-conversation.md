---
id: UC-1.14
title: A person builds in Taktus by conversation
component: command
epic: E1
serves: [P2, P7, P9, P10, P14]
state: building
version: 1.0.0
tests: [tests/composition/test_conversation.py::test_a_turn_runs_as_a_budgeted_process_and_its_act_waits_for_the_yes, tests/composition/test_conversation.py::test_an_act_off_the_list_a_wrong_form_and_a_no_change_nothing, tests/composition/test_conversation.py::test_the_model_produces_no_exact_value, tests/composition/test_conversation.py::test_in_a_chat_a_rule_or_a_trigger_comes_first_and_a_yes_there_does_the_act, tests/composition/test_conversation.py::test_every_rule_of_the_owners_conversation_reads_before_the_conversation, tests/composition/test_conversation.py::test_the_conversation_proposes_from_the_list_the_agent_is_offered_as_tools, tests/adapters/rest/test_conversation.py::test_without_a_conversation_process_a_turn_is_refused_and_a_key_is_needed, tests/adapters/rest/test_conversation.py::test_an_act_read_back_is_done_only_on_its_persons_yes_and_once, tests/composition/test_conversation.py::test_a_turn_is_read_by_its_person_and_by_nobody_else, tests/adapters/rest/test_turns_are_their_persons.py::test_every_read_of_a_turn_answers_its_starter_and_404_to_an_administrator, tests/adapters/rest/test_turns_are_their_persons.py::test_the_streams_snapshot_shows_a_turn_to_its_starter_alone, tests/adapters/rest/test_turns_are_their_persons.py::test_no_count_shows_a_turn_and_a_failed_turn_waits_for_its_starter_only, tests/composition/test_escalations.py::test_a_turn_s_escalation_waits_for_its_person_and_reaches_no_role, tests/composition/test_conversation.py::test_on_a_tenant_with_s09_version_1_only_a_new_turn_is_its_persons_alone, tests/adapters/rest/test_turns_are_their_persons.py::test_the_list_and_the_wrong_result_leave_out_another_persons_turn, tests/adapters/persistence/test_migrations_expand.py::test_0114_indexes_every_key_and_live_session_and_makes_every_turn_its_persons, tests/composition/test_acting.py::test_a_run_that_is_one_persons_alone_is_no_variant_and_no_wrong_result, tests/composition/test_conversation.py::test_the_ledger_export_shows_that_a_turn_ran_and_nothing_that_was_said, tests/composition/test_conversation.py::test_no_step_of_a_turn_waits_for_the_role_its_fallback_names, tests/composition/test_conversation.py::test_every_run_engine_is_told_the_conversation_processes, tests/adapters/rest/test_streams.py::test_a_run_that_is_one_persons_alone_is_in_no_stream_figure, tests/integration/test_conversation_wiring.py::test_stored_unmarked_turns_are_their_starters_alone_once_the_daemon_starts, tests/integration/test_conversation_wiring.py::test_the_daemon_holds_the_named_conversation_process_s_runs_to_their_starter]
adrs: {ADR-0008: e6a4e033abd4, ADR-0324: 543aa33782ff, ADR-0325: 978aeac4763b, ADR-0326: 2f46e33ad8f4, ADR-0339: 6ffb523f7eeb}
supersedes: null
---

# UC-1.14 — A person builds in Taktus by conversation

## 1. What must be achieved

A person talks to Taktus as they would to a chat assistant, in the web app and in a chat, and gets
short answers. Through the conversation they find out what happened and why, answer what waits for
them, contain what goes wrong, and build: they plan a process, ask for a change or a description of
one, have a proposal rehearsed, or start one; commissioning and rolling back are prepared there and
done in the web app. Taktus leads the conversation itself, over its own model port; a vendor's agent
program never leads it (DEC-0239, `docs/vision/non-goals.md`). Nothing Taktus proposes in a
conversation is done until the person says yes.

## 2. How it is verified

- A person writes to Taktus in the web app and in a chat, and Taktus answers in words in the
  same place.
- A message the phrase rules answer is answered before any run starts; a turn that asks a model runs
  as a process of its own, acting as the person, under a budget, with its steps in the ledger.
- Taktus reads and proposes only operations of the one registry, with the person's rights. An act
  the person may not do is not kept, and the answer names what it needs and who holds it.
- Every figure, date, amount, count, identifier and state in an answer is inserted by a rule from a
  record read in that turn and marked with its source; an answer that states one without a record is
  refused.
- A proposed act is checked by a rule, read back to the person, and done only once the person
  says yes. A no does nothing. An answer that cannot be read is said to be one, and proposes
  nothing.
- No value a language model produces in a conversation is of the class `exact`.
- A conversation belongs to no project, and is the same one whether the person writes from the
  web app or a chat.
- On every channel, the phrase rules read a message first, and a process whose trigger matches the
  message keeps starting; the conversation takes only what is left.
- Nobody reads another person's conversation, and nobody settles another person's act.
- Where free questions are not turned on for the tenant, the phrase rules still answer, the input
  stays open, and the person is told who turns free questions on.

## 3. Where the boundary lies

**Not an agent that acts alone.** Taktus proposes one act per answer and does it only on the
person's yes; it does not chain acts. **Not knowledge beyond the person's sight.** The conversation
reads what the person may see through the registry's reads, a bounded number per turn, and only what
the tenant's residency rule admits for its model. **Not a session in a project.** A session with a
project's knowledge, each statement sourced, is UC-1.8. **Not acting alone.** Pausing, cancelling
and resuming a run and stopping a process, a connection or the organisation may be proposed and are
done only on the person's yes; a stop is lifted in the web app; the global stop stays on the
instance.

## 4. What it rests on

Commands from any channel, the conversation Taktus's own (UC-1.1); a person's own agent and its
tools (UC-1.11, ADR-0324); the decision request's reading confirmed before it counts (ADR-0008);
a turn as a run of S-09 (ADR-0325); the chat's rules first (ADR-0326). The owner asked for it in
DEC-0239 ("Beides, Taktus führt"); it is numbered in NUMBERING.md by NTC-0291. The version is
`1.0.0`, the milestone package F lands in.

## 5. What is proven so far

A turn runs as S-09 as the person, under its budget, its entries in the ledger; the model is
told the message, the list of acts and the processes the person may see; the act it proposes
is read back and done only on the yes, a no and an act off the list and an answer not in the
agreed form change nothing; S-09's model step is `free`; in a chat a process triggered by the
message keeps it, the answer is said in the thread and a yes there does the act; every rule of
the owner's conversation reads first; the list is the agent's tools; nobody settles another
person's act, and without a conversation process a turn is refused naming the setting; a turn
is its person's alone — another person, an administrator holding the owner role too, gets 404 on
every read of it, sees it neither in the stream nor in a count, and its failure reaches no role
(ADR-0339) — by the named tests, with a scripted model. Not proven: a turn answered by a real model on the live
instance, and the page "Ask Taktus" used by a person; both need the instance with the setting
`TAKTUS_CONVERSATION_PROCESS` and S-09 registered.

The sentences of sections 1 to 3 that DEC-0252, DEC-0257 and DEC-0262 changed on 2026-12-10 are not
built yet; they are built in the web-app rework, before `1.0.0` (DEC-0260). The tests that change
with them are `test_without_a_conversation_process_a_turn_is_refused_and_a_key_is_needed` and
`test_a_turn_runs_as_a_budgeted_process_and_its_act_waits_for_the_yes`.
