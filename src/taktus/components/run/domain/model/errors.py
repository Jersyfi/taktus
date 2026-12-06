"""Typed errors of the run domain."""

from __future__ import annotations

from typing import Any


class RunError(Exception):
    pass


class IllegalTransition(RunError):
    def __init__(self, what: str, from_state: str, to_state: str) -> None:
        super().__init__(f"{what} cannot go from {from_state} to {to_state}")


class UnsupportedWork(RunError):
    """A step this version of the run component cannot execute, or work it cannot read."""

    def __init__(self, step_id: str, message: str) -> None:
        self.step_id = step_id
        super().__init__(f"step {step_id!r}: {message}")


class RuleFailed(RunError):
    """A rule evaluated and found its condition false, or could not evaluate."""


class NoWorker(RunError):
    def __init__(
        self,
        step_id: str,
        required: tuple[str, ...],
        *,
        permitted: str | None = None,
        outside: tuple[str, str] | None = None,
    ) -> None:
        """`outside` is a worker that offers the capabilities and stores where the residency
        rule does not admit, with its location; `permitted` what the rule admits (ADR-0157)."""
        offered = ", ".join(required) or "nothing"
        if outside is None or permitted is None:
            super().__init__(f"step {step_id!r}: no configured worker offers {offered}")
            return
        adapter, location = outside
        super().__init__(
            f"step {step_id!r}: no configured worker that the residency rule admits ({permitted}) "
            f"offers {offered}; {adapter} offers it and stores {location}, so nothing was sent"
        )


class NoConnector(RunError):
    def __init__(self, step_id: str, capability: str) -> None:
        super().__init__(f"step {step_id!r}: no configured connector serves {capability!r}")


class OutsideResidency(RunError):
    def __init__(self, step_id: str, what: str, located: str, permitted: str) -> None:
        """`what` is the connector or the host the step would send to, `located` where it
        processes, `permitted` what the tenant's residency rule admits (ADR-0281)."""
        super().__init__(
            f"step {step_id!r}: the residency rule admits ({permitted}), and {what} is at "
            f"{located}, so nothing was sent"
        )


class UnknownRun(RunError):
    pass


class DemandToAccept(RunError):
    """A person commissions a run that needs much of what remains of a limit, and has not
    accepted its estimated demand yet; nothing was written (ADR-0299 §1). `shown` is the demand
    as `RunEngine.demand` gives it."""

    def __init__(self, shown: dict[str, Any]) -> None:
        super().__init__(
            f"{demand_in_words(shown)}; it starts once the person who commissions it accepts its "
            "estimated demand"
        )
        self.shown = shown


def demand_in_words(shown: dict[str, Any]) -> str:
    """A run's estimated demand, as `RunEngine.demand` gives it, in the words every surface
    shows it in: the estimate, its basis, and the limits it reaches a share of (ADR-0299 §1)."""
    said = f"the run is estimated at {shown['estimate']} ({shown['basis']})"
    reaching = [f"{lim['limit']} ({lim['unit']})" for lim in shown["limits"] if lim["reaches"]]
    if reaching:
        said += f", which reaches {shown['share']:.0%} of what remains of {', '.join(reaching)}"
    return said


class RunExists(RunError):
    """A run was to be created under an identifier a run already has. A trigger's firing
    derives its run's identifier, so this is the answer to the same firing a second time."""

    def __init__(self, run_id: str) -> None:
        super().__init__(f"run {run_id!r} exists already")


class ClaimLost(RunError):
    """A write of a run executed under a runner's claim was refused: another runner has
    claimed the run's job since. Nothing of the write landed, and the runner does nothing
    more for the run (#107)."""


class TakeoverRefused(RunError):
    """A take-over or a hand-back that cannot be done in the state the run is in: the step is
    not a running worker step, no runner holds the run, another take-over is asked or held, or
    the lease of the take-over has lapsed and a runner took the step back (ADR-0128). Nothing
    was written."""


class MessageRefused(RunError):
    """A person's message to a step that cannot be handed to it: the step is not a running
    worker step, no runner holds the run, a person holds it, or its worker declares no steering
    (ADR-0156 §7). The message names which. Nothing was written."""


class NotYoursToAnswer(RunError):
    """A person answered a step whose wait is not addressed to them: it names a role they do
    not hold, or, naming none, the run does not act on their behalf (ADR-0039 as amended).
    Nothing was written."""


class NotAwaiting(RunError):
    """A person answered a step that does not wait for that answer: it waits for nothing, it
    was answered otherwise, or it takes another answer. Nothing was written."""


class UnknownTakeover(RunError):
    """No step of the run is held under the take-over named (ADR-0128)."""
