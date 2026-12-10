"""The guards a route asks before it acts on what a path names (UC-6.4, UC-7.3).

- `hidden_process` — one guard for every route that takes a process identifier: a process the
  reader may not see is answered as one that does not exist — `404` in the same words for an
  item or an act, an empty list for a list — so that an answer says nothing about what exists
  (UC-6.4 §2, UC-6.10). The predicate is the reporting
  component's one predicate (`visibility.may_see_process`, ADR-0055 §5), asked through its
  module, so that a narrower predicate there narrows every route here with it.
- `not_approving` — the right that registering a version needs, `process.approve`, asked of an
  act that prepares or tries a change of a process: a model trial, an offer declined, an
  evaluation case confirmed or rejected (UC-7.3 §2). It is asked as registration asks it: once a
  role of the tenant holds one of the three rights of a process (ADR-0257 §2), so that no act
  here needs a wider right than registering the change itself.
"""

from __future__ import annotations

from fastapi.responses import JSONResponse

from taktus.adapters.driving.rest.problems import problem
from taktus.adapters.driving.rest.wiring import RestServices
from taktus.components.identity.domain.model import Right
from taktus.components.reporting.domain.model.live import ProcessRef, Reader
from taktus.components.reporting.domain.service import visibility
from taktus.ports.identity import Resolution

OF_A_PROCESS = frozenset(
    {Right.PROCESS_CREATE.value, Right.PROCESS_APPROVE.value, Right.AUTONOMY_SET.value}
)
"""The rights of a process registration asks once a role of the tenant holds one (ADR-0257)."""
NOT_APPROVING = (
    "this act needs a role holding process.approve, the right that registering a version needs"
)


def reader_of(who: Resolution) -> Reader:
    return Reader(tenant=who.tenant, identity=who.identity, roles=who.roles, unseen=who.unseen)


def sees_process(who: Resolution, process_id: str) -> bool:
    """Whether the reader may see the process, by the one predicate."""
    return visibility.may_see_process(reader_of(who), ProcessRef(id=process_id, tenant=who.tenant))


def hidden_process(who: Resolution, process_id: str) -> JSONResponse | None:
    """`404` for a process the reader may not see, worded as for one that does not exist; None
    where the route goes on."""
    if sees_process(who, process_id):
        return None
    return problem(404, f"no process {process_id!r}")


async def not_approving(services: RestServices, who: Resolution) -> JSONResponse | None:
    """`403` where the tenant asks for the rights of a process and the identity's roles do not
    hold `process.approve`; None where the route goes on."""
    identities = services.identities
    if not await identities.granting(who.tenant, OF_A_PROCESS):
        return None
    if Right.PROCESS_APPROVE in await identities.rights(who):
        return None
    return problem(403, NOT_APPROVING)
