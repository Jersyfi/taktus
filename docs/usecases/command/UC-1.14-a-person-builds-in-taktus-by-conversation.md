---
id: UC-1.14
title: A person builds in Taktus by conversation
component: command
epic: E1
serves: [P2, P7, P9, P10, P14]
state: building
version: 1.0.0
tests: [tests/composition/test_conversation.py::test_a_turn_runs_as_a_budgeted_process_and_its_act_waits_for_the_yes, tests/composition/test_conversation.py::test_an_act_off_the_list_a_wrong_form_and_a_no_change_nothing, tests/composition/test_conversation.py::test_the_model_produces_no_exact_value, tests/composition/test_conversation.py::test_in_a_chat_a_rule_or_a_trigger_comes_first_and_a_yes_there_does_the_act, tests/composition/test_conversation.py::test_every_rule_of_the_owners_conversation_reads_before_the_conversation, tests/composition/test_conversation.py::test_the_conversation_proposes_from_the_list_the_agent_is_offered_as_tools, tests/adapters/rest/test_conversation.py::test_without_a_conversation_process_a_turn_is_refused_and_a_key_is_needed, tests/adapters/rest/test_conversation.py::test_an_act_read_back_is_done_only_on_its_persons_yes_and_once, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_a_colleague_the_owner_and_an_administrator_find_nothing_of_a_turn, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_the_person_has_the_turn_in_their_conversation_and_not_as_a_run, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_an_ordinary_process_run_is_seen_as_before, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_the_mark_alone_hides_a_turn_whatever_the_process_is_called, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_the_mark_alone_keeps_a_turn_out_of_every_count_and_figure, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_a_colleagues_pages_reveal_nothing_of_a_turn_cursor_included, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_a_request_raised_by_a_turn_is_addressed_to_its_person_alone, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_turns_stored_before_the_mark_are_marked_when_the_instance_starts, tests/governance/test_remediation_derived.py::test_a_remedy_of_a_turn_and_a_run_derived_from_it_keep_the_mark, tests/composition/test_evaluations.py::test_a_corrected_result_of_a_turn_never_becomes_a_case, tests/composition/test_acting.py::test_a_wrong_result_of_a_private_run_is_answered_as_none, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_a_turn_that_cannot_be_answered_reaches_nobody_and_waits_on_nobody, tests/adapters/rest/test_a_conversation_is_its_persons_alone.py::test_the_trace_of_a_private_run_is_read_and_shared_by_nobody, tests/components/reporting/test_visibility.py::test_no_reader_sees_counts_or_traces_a_private_process]
adrs: {ADR-0008: e6a4e033abd4, ADR-0324: 543aa33782ff, ADR-0325: f322b5e4c0fc, ADR-0326: 2f46e33ad8f4}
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
person's act, and without a conversation process a turn is refused naming the setting — by the
named tests, with a scripted model. Not proven: a turn answered by a real model on the live
instance, and the page "Ask Taktus" used by a person; both need the instance with the setting
`TAKTUS_CONVERSATION_PROCESS` and S-09 registered.

The sentences of sections 1 to 3 that DEC-0252, DEC-0257 and DEC-0262 changed on 2026-12-10 are not
built yet; they are built in the web-app rework, before `1.0.0` (DEC-0260). The tests that change
with them are `test_without_a_conversation_process_a_turn_is_refused_and_a_key_is_needed` and
`test_a_turn_runs_as_a_budgeted_process_and_its_act_waits_for_the_yes`.
