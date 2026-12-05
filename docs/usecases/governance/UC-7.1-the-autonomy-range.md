---
id: UC-7.1
title: The autonomy range, per process, action and risk class
component: governance
epic: E7
serves: [P10, P11, P12]
state: verified
version: 0.6.0
tests: [tests/components/process/test_bundle_parsing.py::test_autonomy_without_its_reason_is_refused, tests/governance/test_anchors.py::test_no_autonomy_level_overrides_an_anchor, tests/governance/test_autonomy.py::test_an_action_at_level_two_waits_while_the_rest_of_a_level_three_run_continues, tests/governance/test_autonomy.py::test_at_level_two_no_step_starts_before_a_person_confirmed_it, tests/governance/test_answering.py::test_a_wait_naming_no_role_is_answered_by_the_runs_person_and_handed_to_a_runner, tests/governance/test_autonomy.py::test_at_level_one_taktus_proposes_and_executes_no_act, tests/governance/test_autonomy.py::test_at_level_three_the_run_proceeds_without_confirmations, tests/governance/test_autonomy.py::test_a_level_three_step_is_not_run_on_an_adapter_below_verified, tests/governance/test_autonomy.py::test_an_action_at_level_two_waits_while_the_rest_of_a_level_four_run_continues, tests/governance/test_autonomy.py::test_at_level_four_a_known_failure_inside_the_frame_is_healed_and_reported, tests/governance/test_autonomy.py::test_at_level_four_a_failure_past_the_frame_escalates_with_what_was_tried, tests/governance/test_autonomy.py::test_below_level_four_a_failure_reaches_a_person_without_a_heal, tests/governance/test_anchors.py::test_a_level_four_run_halts_at_each_anchor_with_a_decision_request, tests/governance/test_autonomy.py::test_no_level_switches_off_the_stop_the_reports_or_the_escalation, tests/governance/test_autonomy.py::test_no_field_of_the_statement_reaches_the_stop_the_reports_or_the_escalation, tests/governance/test_autonomy.py::test_a_tenant_of_one_person_sets_any_of_the_four_levels, tests/governance/test_raise.py::test_a_raise_without_a_persons_approval_is_refused_and_recorded, tests/governance/test_raise.py::test_a_raise_without_the_history_is_refused_even_with_the_approval, tests/governance/test_raise.py::test_a_proposal_carries_the_evidence_and_never_applies_itself, tests/governance/test_raise.py::test_a_raise_to_level_four_needs_a_persons_approval_and_the_history, tests/governance/test_raise.py::test_no_code_path_stores_a_version_but_the_one_that_asks_for_the_approval, tests/governance/test_anchors.py::test_a_step_using_an_action_of_a_risk_class_runs_at_most_at_its_level, tests/governance/test_anchors.py::test_a_ceiling_never_raises_a_level_and_a_rehearsal_takes_on_none, tests/governance/test_anchors.py::test_a_level_for_a_risk_class_the_configuration_does_not_define_is_refused, tests/components/process/test_quality.py::test_a_result_defect_raised_after_a_clean_run_ended_ends_the_clean_row, tests/composition/test_defect_watch.py::test_the_raised_defect_ends_the_clean_row_of_the_quality_history, tests/governance/test_classes.py::test_a_released_class_sends_at_its_level_while_every_other_class_waits, tests/governance/test_classes.py::test_a_class_raised_by_a_new_version_needs_a_persons_approval, tests/governance/test_classes.py::test_no_class_runs_above_the_process_and_the_limits_are_the_statements]
adrs: {ADR-0008: e6a4e033abd4, ADR-0022: 69572977f46b, ADR-0023: 949c6f4e13af, ADR-0026: ccc4bd1f5423, ADR-0039: 1b53ae89609b, ADR-0042: bfc76a4a3797, ADR-0160: 34e64cb9d5ce, ADR-0170: b347d7cd9203, ADR-0184: 7ee40ae77087, ADR-0215: 47fa2de9af15}
supersedes: null
---

# UC-7.1 — The autonomy range, per process, action and risk class

## 1. What must be achieved

How much Taktus does without a person is chosen, not fixed. Four levels are named by the role a
person plays in the decision loop:

| Level | Name | The person |
|---|---|---|
| 1 | Observe and propose (AI in the loop) | decides and executes; Taktus supplies analyses, proposals and estimates of effort |
| 2 | Execute after approval (human in the loop) | confirms every step before it runs |
| 3 | Autonomous under supervision (human on the loop) | watches through reports and samples, and can step in at any time |
| 4 | Virtual agent business (human out of the loop) | sets frame and goals, and is drawn in only when the frame is exceeded |

At level 4 whole chains of processes run unattended as closed loops (UC-4.6). A private person automates small daily jobs with a
check at level 2 or 3; a corporation runs whole chains at level 4; both with the same system.

## 2. How it is verified

- A level can be set per process, per tool action and per risk class. Where more than one applies to
  an action, the lowest of them holds. A test sets a process to level 4 and one of its actions to
  level 2, and finds that action waiting for approval while the rest runs.
- Every process carries its level with the reason for it and with what is missing to go one level
  higher, or what forbids it (ADR-0026). A process with a bare level does not register.
- Raising a level needs an explicit approval by a person and a demonstrated quality history — a
  number of runs without a failure or a result defect, configurable per process. Taktus may
  propose a raise with the evidence; it never applies one (ADR-0026). A raise without both is
  refused and recorded.
- At every level, including 4, the emergency stop (UC-7.2), the reports (UC-6.2) and the duty to
  escalate (UC-4.5) apply without exception. No configuration switches any of them off for a
  level.
- At every level, an act under an anchor stays with a person: a legal or strategic anchor
  (ADR-0008, UC-15.5) and the correction of a result that has left the system (ADR-0022). A test
  runs a level-4 process into each and finds it halted at the step boundary with a decision request.
- No level is reserved for a size or kind of organisation: a tenant of one person can set level 4.
- A process at level 3 or above uses only adapters — workers, connectors, models — whose maturity
  is *verified* or above: the conformance suite and the removal test both passed. A step of such a
  process that only an adapter below *verified* could serve is not run on it, and the finding
  names the step and the adapter.

## 3. Where the boundary lies

**Not a promise that level 4 fits every process.** The direction is always towards level 4 and never
forced; a process whose requirements do not allow it stays where it is, and its statement says why
(principle 10). **Not the definition of the risk classes.** Which classes a tenant has is the
tenant's configuration. **Not the anchors themselves.** Which acts are anchored is the tenant's set
(UC-15.5, ADR-0008); this use case says only that no level overrides one.

## 4. What it rests on

The autonomy statement (ADR-0026, `contracts/shared/v1/Autonomy.json`), built and checked at
registration; anchors (ADR-0008) and the correction anchor (ADR-0022); the emergency stop and its
rule (UC-7.2, ADR-0023); `docs/architecture/governance.md` §1; maturity and its threshold from level 3
(`docs/architecture/contracts.md` §3, definition chapter 5.3; NTC-0051). Levels 1 to 3 per process and per
action class are on the roadmap's `0.2.0`, level 4 on `0.6.0`, which is this use case's version.
How levels 1 to 3 are enforced at the step boundary, and where a level rises, is ADR-0039; how
the threshold from level 3 reads for a rehearsal and for Taktus reached by Taktus is NTC-0079.
Definition `UC-7.1`.

**What the accepted decisions supersede in the definition's text.** The definition describes level
4 as running fully on its own — execute, measure, correct itself. Correcting a result that has left
the system is anchored to a person at every level (ADR-0022), and so are legal and strategic acts
(ADR-0008). Level 4 is therefore *unattended in execution, anchored in direction and in outward
correction*; the definition's unqualified "corrects itself" does not hold for what has left.

## 5. What is proven so far

A process with a bare level does not register. Levels 1 to 3 are built and proven by the named
tests (ADR-0039): a level per process and per tool action, the lowest holding — an action at level
2 of a level-3 process waits for approval while the rest of the run continues; at level 2 no step
starts before a person confirmed it; at level 1 Taktus proposes and executes no act; at level 3 the
run proceeds without confirmations, and only on adapters at *verified*, a step on any other being
refused with a finding that names the step and the adapter. A raise needs a person's approval and
the quality history the replaced version names; a refusal is a ledger entry, and no code path but
registration stores a version. No level switches off the stop, the reports or the escalation, and a
tenant of one person sets any of the four. A waiting step is confirmed in the web app and over HTTP
as on the command line, by the person its wait is addressed to (ADR-0039 as amended, DEC-0245).

Level 4 is built (ADR-0160): an action at level 2 of a level-4 process waits while the rest runs;
a failure an adapter classified as repeatable is healed by Taktus within the frame — at most twice
per step and run, never for an operation that cannot recognise a repeat — and reported as
`step.healed`; past the frame, or for a failure of no known kind, the run escalates and says why;
below level 4 nothing heals. A raise to level 4 needs the approval and the history like any raise,
and is proposed, never applied. A legal, a strategic and a correction anchor each halt a level-4
run at the step boundary with a decision request of their class.

Levels per risk class are built (ADR-0170): a tenant's risk class may carry a level, a ceiling
for every step of every process that uses one of its actions; a process at level 4 whose read
falls under a class at level 2 finds that step waiting while the rest runs. A ceiling above a
run's own level holds nothing, a rehearsal takes on none, and a level for an undefined class is
refused. The invoice-to-payment blueprint is the first process in production use with a level
per action (UC-04).

Result defects count in the quality history (ADR-0184): a run a result defect was raised
against counts as failed, whenever it was raised, and a correction is raised as a result defect
by the scheduler on its own, so that a raise to level 4 rests on a history that knows when the
process produced a wrong result.

Levels per class of request are built (ADR-0215): a statement may name the classes one step's
result names, each with its level; a step that depends on that step runs at no higher a level
than its class, so that a level-3 process sends one released class on its own while every other
class waits for a person. No class is above the process, and a class rises only by a version a
person approves with the history. The software business's B-3.02 classifies every message
(UC-03 B-3.03).
