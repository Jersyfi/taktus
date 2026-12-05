"""`taktusctl` — the command line of Taktus.

The commands, one by one. `conformance run` drives the conformance suite
(src/taktus/conformance) for the worker, the connector or the model contract against an endpoint
the caller names; the suite is not part of the control plane, needs no wiring and records
nothing. `conformance record` has the instance run the suite against the adapter its
configuration resolves for an identifier, and records the outcome in the adapter's maturity and
the ledger (ADR-0044); `conformance list` prints every configured adapter with its maturity,
and says which connectors serve a vendor's MCP server and under which manifest (ADR-0117).
`run` and `submit` drive the control plane: `run` executes a bundle in this process, `submit`
queues it for the daemon. `capacity` reports what the platform has left
and the date a person must act by; `hardware` what the machine is — processors, memory,
accelerators — and whether each local model has what it needs there (ADR-0284). `catalogue`
lists, installs and signs the entries of a catalogue of signed adapters and bundles
(ADR-0175). `cost` recomputes what a run cost from the ledger. `bottlenecks` says what a higher
limit would have bought and how to wait less on people (ADR-0283). `prices import` turns an open
model price list into a new price table version, a file, and lists what it could not map
(#327). `identity`
adds identities, sets their roles, and lists and revokes the links of channel accounts
(ADR-0040). `tenant` creates, renames and lists the instance's tenants; Taktus generates each
identifier (ADR-0104). `first start` creates a new instance's first tenant and its first person,
owner and administrator, once, and `first rehearsal` says when its first rehearsal finished
(ADR-0136). `anchors` configures and shows a tenant's anchors (ADR-0042). `findings`
shows what the instance met that the product lacks, ready to send by hand, and `findings report`
sends a report a person wrote, once it is checked, shown and confirmed (UC-6.12, ADR-0112).
`owner-channel` configures and shows where what is needed from the owner reaches them
(ADR-0045). `interfaces` shows every interface the instance noticed had stopped behaving as its
adapter expects, and whether the owner heard of it (ADR-0047). `alerts` shows what needs a
person's action — a capacity crossing, a lost claim, a failed or missing backup — and whether
the owner heard of it (ADR-0106). `guides` renders the
administration guide and the guide for users from the repository, and puts them into a directory
of files without overwriting a page edited there (UC-13.6, ADR-0065). `exactness` prints the
exactness statement of a bundle: which checks apply, what they cover, what they do not, and what
would slip through (UC-6.9, ADR-0082); like `conformance run` it needs no wiring. `bundle
check` holds bundles to registration's rules with no instance, no database and no login, for a
repository's own CI (ADR-0113). `bpmn` reads a BPMN model into plan drafts, turns a filled draft
into a bundle and writes a bundle as BPMN, with no instance either (ADR-0168). `maturation`
prints every step's measures, records a person's correction of a step's result, and asks for
proposals to move a step to a trained model (ADR-0084, ADR-0086). `ledger verify` verifies a
tenant's chain from its last verified checkpoint, or with `--full` from its first entry
(ADR-0105). `incident` lists and closes what the watch over expected runs raised, and configures
the tenant's watch (ADR-0107). `signal` configures a signal's corridor, as a person, and
lists every signal judged against its corridor now (ADR-0109). `corrections` prints the
correction rate per process and action class, the levels that fell by rule, and configures
the tenant's limits (ADR-0110). `residency` shows and sets where the tenant's data may be
processed, narrowed per data class (ADR-0116). `sources` shows and declares which capabilities
serve data free of personal fields and which serve personal data (ADR-0130). `subject`
prepares a data-protection request — access, rectification, erasure, portability — from what
references its subject, and carries it out for a person who checked the requester's identity;
`evidence` prints what is processed, where, by which adapter and kept how long (ADR-0176).
`messages` shows
and sets the tenant's rules for outward messages, and `case answered` records that a person
answered in a case, which then gets no more messages (ADR-0142). `units` shows and sets the
tenant's quotas per organisational unit (ADR-0166). `deadline` lists
a tenant's open deadlines, ordered by when they fall due, and shows and sets its working time
(ADR-0133). `trace retention` shows and sets how long the tenant keeps the trace inside a step
(ADR-0135). `stop` stops every step an adapter serves and prints the confirmation once it
holds (ADR-0138). `domain` instantiates a tenant's domains with their owners, shows each
owner the duties of their domains and generates the conformity evidence of their catalogue
(ADR-0259, ADR-0280). `stage` declares a tenant's introduction in stages, shows each with its
figures and what is missing, and opens one as a person (ADR-0137). `skill` registers, evaluates,
approves and puts skills into production, and prints the skill part of a process's takeover
instructions (ADR-0162). `scaffold` checks a project against a method scaffold and furnishes
what it is missing (ADR-0308). `process export` writes a process version as one package of plain
files, read without Taktus (ADR-0285). `takeover` shows a process's takeover instructions and
records a trial of them by a person (ADR-0180). `agent` proposes a shared agent's core, sets its
role profiles, calls it and draws it (ADR-0163). `domain` admits a domain blueprint, instantiates
it in dialogue as proposals at level 2 or below, offers a later version, and exports it as plain
files (ADR-0263). `health` shows the instance's release, its state and the tenant's backup,
alerts and incidents; `backup list` lists the newest backups with their age; `update prepare`
and `update commission` prepare an update of Taktus as a plan and commission it, which applies
nothing (ADR-0295, ADR-0296). The others need
services, which the composition root provides as the typer context object (see `wiring`); the
console script `taktusctl` therefore starts in `taktus.composition.taktusctl`, and this module
exposes the application for it.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Annotated

import typer

from taktus.adapters.driving.cli import (
    agent_command,
    alerts_command,
    anchors_command,
    bottlenecks_command,
    bpmn_command,
    budget_command,
    bundle_command,
    capacity_command,
    catalogue_command,
    conformance_command,
    corrections_command,
    cost_command,
    deactivate_command,
    deadline_command,
    defect_command,
    domain_command,
    exactness_command,
    findings_command,
    first_command,
    guides_command,
    hardware_command,
    identity_command,
    incident_command,
    instance_command,
    interfaces_command,
    ledger_command,
    load_command,
    maturation_command,
    messages_command,
    owner_channel_command,
    prices_command,
    process_command,
    residency_command,
    resume_command,
    run_command,
    scaffold_command,
    signal_command,
    skill_command,
    sources_command,
    stage_command,
    stop_command,
    structure_command,
    subject_command,
    submit_command,
    takeover_command,
    tenant_command,
    trace_command,
    units_command,
)
from taktus.conformance import (
    ConnectorSuiteOptions,
    ModelSuiteOptions,
    Report,
    SuiteOptions,
    run_connector_suite,
    run_model_suite,
    run_suite,
)
from taktus.conformance.suite import DEFAULT_CREDENTIAL

app = typer.Typer(
    name="taktusctl",
    help="An operating layer for a business — the command line.",
    no_args_is_help=True,
    add_completion=False,
)
conformance = typer.Typer(help="Check an adapter against its contract.", no_args_is_help=True)
app.add_typer(conformance, name="conformance")
conformance.command("record")(conformance_command.record)
conformance.command("list")(conformance_command.listing)
app.command("run")(run_command.run)
app.command("submit")(submit_command.submit)
app.command("resume")(resume_command.resume)
app.command("deactivate")(deactivate_command.deactivate)
app.command("exactness")(exactness_command.exactness)
app.add_typer(bundle_command.bundle, name="bundle")
app.add_typer(catalogue_command.catalogue, name="catalogue")
app.add_typer(domain_command.domain, name="domain")
app.add_typer(bpmn_command.bpmn, name="bpmn")
app.command("capacity")(capacity_command.capacity)
app.command("hardware")(hardware_command.hardware)
app.command("cost")(cost_command.cost)
app.command("bottlenecks")(bottlenecks_command.bottlenecks)
app.add_typer(prices_command.prices, name="prices")
app.add_typer(findings_command.findings, name="findings")
app.command("interfaces")(interfaces_command.interfaces)
app.command("alerts")(alerts_command.alerts)
app.add_typer(identity_command.identity, name="identity")
app.add_typer(tenant_command.tenant, name="tenant")
app.command("health")(instance_command.health)
app.add_typer(instance_command.backup, name="backup")
app.add_typer(instance_command.update, name="update")
app.add_typer(first_command.first, name="first")
app.add_typer(anchors_command.anchors, name="anchors")
app.add_typer(incident_command.incident, name="incident")
app.add_typer(signal_command.signal, name="signal")
app.add_typer(corrections_command.corrections, name="corrections")
app.add_typer(defect_command.defect, name="defect")
app.add_typer(residency_command.residency, name="residency")
app.add_typer(budget_command.budget, name="budget")
app.add_typer(domain_command.domain, name="domain")
app.add_typer(sources_command.sources, name="sources")
app.add_typer(subject_command.subject, name="subject")
app.command("evidence")(subject_command.evidence)
app.add_typer(messages_command.messages, name="messages")
app.add_typer(messages_command.case, name="case")
app.add_typer(units_command.units, name="units")
app.add_typer(structure_command.structure, name="structure")
app.add_typer(deadline_command.deadline, name="deadline")
app.add_typer(stop_command.stop, name="stop")
app.add_typer(trace_command.trace, name="trace")
app.add_typer(takeover_command.takeover, name="takeover")
app.add_typer(process_command.process, name="process")
app.add_typer(stage_command.stage, name="stage")
app.add_typer(skill_command.skill, name="skill")
app.add_typer(scaffold_command.scaffold, name="scaffold")
app.add_typer(agent_command.agent, name="agent")
app.add_typer(owner_channel_command.owner_channel, name="owner-channel")
app.add_typer(guides_command.guides, name="guides")
app.add_typer(maturation_command.maturation, name="maturation")
app.add_typer(ledger_command.ledger, name="ledger")
app.add_typer(load_command.load, name="load")

CONTRACTS = {"worker/v1", "connector/v1", "model/v1"}

DIALECT_DECLARATION = {
    "contract": "model/v1",
    "input_count": "upper_bound",
    "output_cap": "soft",
    "usage_kinds": ["input", "output"],
    "billing": "per_token",
}
"""What the chat-completions adapter declares when the operator says nothing more: the
dialect's upper-bound count, a soft output limit, billing per token (contracts/model/v1)."""


@conformance.command("run")
def conformance_run(
    contract: Annotated[
        str, typer.Option("--contract", help="The contract to check against, e.g. worker/v1.")
    ],
    endpoint: Annotated[
        str,
        typer.Option(
            "--endpoint",
            help="Where the adapter listens: the base URL of a worker, the MCP URL of a "
            "connector (for example http://localhost:9100/mcp), the base URL that serves "
            "/chat/completions for a model. Not with --listen.",
        ),
    ] = "",
    listen: Annotated[
        str | None,
        typer.Option(
            "--listen",
            help="worker/v1 only, instead of --endpoint: host:port where the suite serves the "
            "outbound binding at /relay and waits for the worker to connect to it "
            "(contracts/worker/v1/README.md §8).",
        ),
    ] = None,
    json_path: Annotated[
        Path | None,
        typer.Option("--json", help="Write the machine-readable report to this file."),
    ] = None,
    task: Annotated[
        Path | None,
        typer.Option(
            "--task",
            help="A JSON file with the task (goal, acceptance, inputs) the assignments carry, "
            "for a worker that needs a real task to do anything.",
        ),
    ] = None,
    hosts: Annotated[
        list[str] | None,
        typer.Option(
            "--hosts",
            help="worker/v1 only: a host the task reaches, which the main run's frame allows "
            "(repeat for several). W-13 withdraws one and expects the worker to refuse it.",
        ),
    ] = None,
    credential: Annotated[
        str,
        typer.Option(
            "--credential",
            help="Name of the credential the assignments reference. For W-08, set the same "
            "random value under this name in the worker's environment and in this one; the "
            "value is read from the environment and never printed.",
        ),
    ] = DEFAULT_CREDENTIAL,
    scenario: Annotated[
        Path | None,
        typer.Option(
            "--scenario",
            help="connector/v1 only, required: a JSON file in the shape of "
            "Connector.json#/$defs/Scenario — which operations to call with which input, and "
            "the recorded payloads for intake (contracts/connector/v1/CONFORMANCE.md).",
        ),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option(
            "--model", help="model/v1 only, required: the model the endpoint is asked for."
        ),
    ] = None,
    declaration: Annotated[
        Path | None,
        typer.Option(
            "--declaration",
            help="model/v1 only: a JSON file in the shape of Model.json#/$defs/Calculability — "
            "what the adapter declares for this endpoint. Without it, the chat-completions "
            "adapter's default: an upper-bound count, a soft output limit, billing per token.",
        ),
    ] = None,
    adapter_log: Annotated[
        Path | None,
        typer.Option(
            "--adapter-log",
            "--worker-log",
            help="The adapter's log file, scanned for a credential value (W-08, C-04) if given.",
        ),
    ] = None,
    timeout: Annotated[
        float, typer.Option("--timeout", help="Seconds one assignment may take, start to finish.")
    ] = 300.0,
    idle_timeout: Annotated[
        float,
        typer.Option(
            "--idle-timeout",
            help="Seconds the suite waits between two events before giving up on a stream.",
        ),
    ] = 60.0,
) -> None:
    """Run the conformance suite against a live adapter.

    Exit code 0: every check passed or is pending.
    Exit code 1: a check failed.
    Exit code 2: nothing failed, but a check could not be proven; the report says what would
    make it conclusive.
    """
    if contract not in CONTRACTS:
        typer.echo(
            f"unknown contract {contract!r}; known: {', '.join(sorted(CONTRACTS))}", err=True
        )
        raise typer.Exit(code=2)
    if listen is not None and (contract != "worker/v1" or endpoint):
        typer.echo(
            "--listen serves the worker/v1 outbound binding, and replaces --endpoint", err=True
        )
        raise typer.Exit(code=2)
    if listen is None and not endpoint:
        typer.echo("--endpoint is needed, or --listen for a worker that connects", err=True)
        raise typer.Exit(code=2)
    report: Report
    if contract == "model/v1":
        if model is None:
            typer.echo("model/v1 needs --model; see contracts/model/v1/README.md", err=True)
            raise typer.Exit(code=2)
        declared = DIALECT_DECLARATION
        if declaration is not None:
            with declaration.open(encoding="utf-8") as handle:
                declared = json.load(handle)
        report = asyncio.run(
            run_model_suite(
                ModelSuiteOptions(
                    endpoint=endpoint,
                    model=model,
                    declaration=declared,
                    credential_value=os.environ.get(credential) or None,
                    timeout=timeout,
                )
            )
        )
    elif contract == "connector/v1":
        if scenario is None:
            typer.echo(
                "connector/v1 needs --scenario; see contracts/connector/v1/CONFORMANCE.md", err=True
            )
            raise typer.Exit(code=2)
        with scenario.open(encoding="utf-8") as handle:
            scenario_body = json.load(handle)
        names = [v for v in scenario_body.get("credentials", {}).values() if isinstance(v, str)]
        values = {name: os.environ[name] for name in names if os.environ.get(name)}
        report = asyncio.run(
            run_connector_suite(
                ConnectorSuiteOptions(
                    endpoint=endpoint,
                    scenario=scenario_body,
                    credential_values=values,
                    adapter_log=adapter_log,
                    timeout=timeout,
                    scenario_dir=scenario.parent,
                )
            )
        )
    else:
        task_body = None
        if task is not None:
            with task.open(encoding="utf-8") as handle:
                task_body = json.load(handle)
        options = SuiteOptions(
            endpoint=endpoint,
            task=task_body,
            hosts=tuple(hosts or ()),
            credential_name=credential,
            credential_value=os.environ.get(credential) or None,
            worker_log=adapter_log,
            timeout=timeout,
            idle_timeout=idle_timeout,
            listen=listen,
        )
        report = asyncio.run(run_suite(options))
    if json_path is not None:
        json_path.write_text(report.to_json(), encoding="utf-8")
    sys.stdout.write(report.render())
    if json_path is not None:
        typer.echo(f"report written to {json_path}")
    raise typer.Exit(code=report.exit_code)


def main() -> None:
    """The adapter on its own: `conformance run` works, `run` needs the composition root."""
    app(obj=None)


if __name__ == "__main__":
    main()
