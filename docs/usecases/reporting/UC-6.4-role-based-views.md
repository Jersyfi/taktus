---
id: UC-6.4
title: Role-based views
component: reporting
epic: E6
serves: [P7, P14]
state: verified
version: 0.5.0
tests: [tests/adapters/rest/test_figures.py::test_a_figure_reaches_only_the_roles_entitled_to_it_and_a_view_never_widens_that, tests/adapters/rest/test_figures.py::test_every_figure_a_view_shows_is_in_the_export_with_the_same_definition_and_value, tests/adapters/rest/test_figures.py::test_a_view_that_groups_by_person_or_names_an_unknown_figure_is_refused, tests/adapters/rest/test_figures.py::test_what_taktus_took_off_a_role_one_person_holds_is_withheld_elsewhere, tests/components/reporting/test_views_and_reports.py::test_the_default_gives_the_owner_every_figure_and_nobody_else_any, tests/components/reporting/test_views_and_reports.py::test_a_view_grouped_by_person_is_refused, tests/adapters/rest/test_process_guard.py::test_a_hidden_process_s_proposals_are_answered_as_a_process_nobody_has, tests/adapters/rest/test_process_guard.py::test_a_hidden_process_s_evaluations_are_answered_as_absent, tests/adapters/rest/test_process_guard.py::test_the_templates_list_only_versions_of_processes_the_reader_sees, tests/adapters/rest/test_process_guard.py::test_a_trial_naming_a_hidden_process_is_answered_as_absent, tests/adapters/rest/test_process_guard.py::test_a_plan_naming_a_hidden_process_opens_as_for_a_new_name_and_is_not_commissioned, tests/adapters/rest/test_process_guard.py::test_a_trial_of_a_hidden_process_is_left_out_and_absent, tests/adapters/rest/test_surface.py::test_another_person_s_event_is_not_completed_and_is_answered_as_absent]
adrs: {ADR-0015: 3a42705e5561, ADR-0029: 37c061ef032a, ADR-0241: 037445171d11}
supersedes: null
---

# UC-6.4 — Role-based views

## 1. What must be achieved

Every position sees what matters to it, from the operational detail to the strategic figure: an
employee what Taktus did today and what waits for them; a team lead throughput, waiting and
escalations; management cost, predictability, quality and risk; the executive the contribution
and the progress of the transformation; an investor the demonstrable value. Complete transparency
does not mean that everyone sees everything. It means that nobody is denied what they are entitled
to see, and nobody sees what they are not.

Which role sees what is configured by the organisation, per role and per person. A person can hold
several views at once — a team lead's and management's, for example — and then sees each of them.
Who sees what follows the organisation's structure.

## 2. How it is verified

- A view is defined for a role. Which roles hold which view is configuration, and follows the
  organisation's structure. A person with two roles sees the union of the two, and nothing more.
- A view can also be given to one person, beyond their roles, by configuration. What that person then
  sees is still bounded by what they are entitled to see; giving a view never widens an entitlement.
- For every figure a view shows, the roles entitled to it are declared. A test fails when a figure
  reaches a role that is not entitled to it, and when a role that is entitled does not find it.
- A figure shown in two views has one definition and one value; it is read from the component that
  owns it (ADR-0029).
- No view has a named person as the subject of a figure: aggregation is by role, team or
  department. A view definition that groups a figure by person is refused. The two exceptions
  belong to the person themselves — their own view of what Taktus took off them (UC-13.5), and a
  decider's own response times (ADR-0015) — and are visible only to that person by default.
- A figure that exists in a view can be exported (UC-5.7).

## 3. Where the boundary lies

**The views of the definition are examples.** Which views ship, and when, is the roadmap's; this
use case requires that a view can be defined per role, not that a given set exists. **Not access
control for the source systems.** What a person may read in a connected system is that system's
rule, which Taktus respects and does not replace. **Not a report.** Delivering a view's content to
a reader on a schedule is UC-6.2.

## 4. What it rests on

The `reporting` component (ADR-0029), which owns views and no figure; the organisation structure
and roles of the identity component (definition `UC-1.4`); the protective rule of ADR-0015 for
response times. Definition `UC-6.4`, whose acceptance asks for views configurable per role and per
person, restored in the migration's fourth step (NTC-0063); the roadmap places role-based views in
`0.5.0`.

## 5. What is proven so far

Built (ADR-0241). By the named tests: a view is defined for roles and given to persons by
configuration; a person with two roles sees the union and nothing more; a view given to a
person shows only what their roles are entitled to; a figure reaches only the roles declared
for it; a view grouped by person is refused; every figure shown is in the export. The shipped
default gives every figure to `owner` and nobody else.
