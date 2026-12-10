"""The account key asked for again before one act, and a document fetched once, wired
(ADR-0342 §2, `adapters/driving/rest/checks.py`).

A check and a download are acts waiting for a person (`PendingAct`, kinds `key_check` and
`download`), each under an identifier of its own; its state moves on, and the scheduler's
sweep removes one that ended (`sweep`).
The key is compared by the identity component, as a sign-in compares it, and never kept: the
check holds only the digest of the act's arguments. Every check that settles an act, every
wrong key and every check a third wrong key closed is a ledger entry `key.rechecked` naming the
person and the operation, with the arguments' digest, and never the key.

This is wiring: the store of the reporting component holds what the identity component proves.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime, timedelta
from typing import Any, Protocol

import structlog

from taktus.adapters.driving.rest.checks import AskedCheck, CheckRefused, Download
from taktus.components.reporting.domain.model import PendingAct
from taktus.composition.tenancy import this_round
from taktus.ports.clock import Clock, Identifiers
from taktus.ports.identity import Resolution, ServedTenants
from taktus.ports.ledger import Fact, Ledger
from taktus.ports.persistence import Claims, Removable, UnitOfWork
from taktus.shared.v1 import LedgerRefs

RECHECKED = "key.rechecked"
CHECK_VALID = timedelta(minutes=5)
DOWNLOAD_VALID = timedelta(minutes=15)
TRIES = 3
"""Wrong keys a check takes; the last of them closes it."""
SWEEP_SECONDS = 600
"""How often the scheduler sweeps ended key checks and downloads."""

log = structlog.get_logger("taktusd")


class KeyProof(Protocol):
    """The identity an account key proves, or None: the identity component's sign-in compare."""

    async def authenticate(self, key: str) -> Resolution | None: ...


def digest_of(arguments: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(arguments), ensure_ascii=False, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class PendingKeyChecks:
    def __init__(
        self,
        pending: Removable[PendingAct],
        keys: KeyProof,
        ledger: Ledger,
        work: UnitOfWork,
        clock: Clock,
        ids: Identifiers,
        claims: Claims,
    ) -> None:
        self._claims = claims
        self._pending = pending
        self._keys = keys
        self._ledger = ledger
        self._work = work
        self._clock = clock
        self._ids = ids

    async def ask(
        self, who: Resolution, operation: str, arguments: Mapping[str, Any], readback: str
    ) -> AskedCheck:
        now = self._clock.now()
        check = PendingAct(
            id=self._ids.new("chk"),
            tenant=who.tenant,
            kind="key_check",
            by=who.identity,
            asked_at=now,
            operation=operation,
            digest=digest_of(arguments),
        )
        async with self._work.transaction(who.tenant):
            await self._pending.put(who.tenant, check)
        return AskedCheck(
            id=check.id, operation=operation, readback=readback, expires_at=now + CHECK_VALID
        )

    async def settle(
        self,
        who: Resolution,
        check: str,
        key: str,
        operation: str,
        arguments: Mapping[str, Any],
    ) -> None:
        wanted = digest_of(arguments)
        # The key is compared first, outside the act's transaction: the identity component reads
        # in transactions of its own. What it proves is used only under the claim below.
        proved = await self._keys.authenticate(key)
        mine = proved is not None and (proved.tenant, proved.identity) == (who.tenant, who.identity)
        refused: CheckRefused | None = None
        async with self._work.transaction(who.tenant):
            # One settlement at a time per check: a second one waits, then reads what the first
            # wrote (ADR-0298). Two right keys settle one act once; twenty wrong keys count to
            # three and no further.
            await self._claims.hold(who.tenant, f"pending_act/{check}")
            now = self._clock.now()
            found = await self._pending.get(who.tenant, check)
            if (
                found is None
                or found.kind != "key_check"
                or found.by != who.identity
                or found.operation != operation
                or found.digest is None
                or not hmac.compare_digest(found.digest, wanted)
            ):
                refused = CheckRefused("unknown", f"no key check {check!r} of yours for this act")
            elif found.state != "awaiting":
                refused = CheckRefused(
                    "ended", "this check was used or closed; start the act again"
                )
            elif now - found.asked_at > CHECK_VALID:
                await self._moved(who, found, "dropped", "ended")
                refused = CheckRefused(
                    "ended", "this check ended after five minutes; start the act again"
                )
            elif not mine:
                tries = found.attempts + 1
                closed = tries >= TRIES
                await self._moved(
                    who,
                    found.model_copy(update={"attempts": tries}),
                    "dropped" if closed else "awaiting",
                    "closed" if closed else "wrong_key",
                )
                refused = (
                    CheckRefused("closed", "a third wrong key closed this check; nothing was done")
                    if closed
                    else CheckRefused("wrong_key", "This key is not yours. Nothing was done.")
                )
            else:
                await self._moved(who, found, "done", "confirmed")
        if refused is not None:
            raise refused

    async def sweep(self, tenant: str) -> int:
        """Remove the tenant's key checks and downloads that were used, closed or dropped, or
        whose time ran out; how many. A commissioning or rollback read back in a conversation
        (ADR-0091 §6) is not this sweep's and stays. Each is removed under its own claim, so
        that a settlement in flight finishes first, and the ledger keeps its entries."""
        now = self._clock.now()
        async with self._work.transaction(tenant):
            found = await self._pending.list(tenant)
        valid = {"key_check": CHECK_VALID, "download": DOWNLOAD_VALID}
        ended = [
            act.id
            for act in found
            if act.kind in valid
            and (act.state != "awaiting" or now - act.asked_at > valid[act.kind])
        ]
        for act_id in ended:
            async with self._work.transaction(tenant):
                await self._claims.hold(tenant, f"pending_act/{act_id}")
                await self._pending.remove(tenant, act_id)
        return len(ended)

    async def offer(
        self, who: Resolution, operation: str, target: str, digest: str, made_at: datetime
    ) -> Download:
        offered = PendingAct(
            id=self._ids.new("dl"),
            tenant=who.tenant,
            kind="download",
            by=who.identity,
            asked_at=made_at,
            operation=operation,
            target=target,
            digest=digest,
        )
        async with self._work.transaction(who.tenant):
            await self._pending.put(who.tenant, offered)
        return _download(offered)

    async def take(self, who: Resolution, download: str, operation: str, target: str) -> Download:
        refused: CheckRefused | None = None
        async with self._work.transaction(who.tenant):
            # One fetch at a time per download: a second waits, then finds it fetched.
            await self._claims.hold(who.tenant, f"pending_act/{download}")
            now = self._clock.now()
            found = await self._pending.get(who.tenant, download)
            if (
                found is None
                or found.kind != "download"
                or found.by != who.identity
                or found.operation != operation
                or found.target != target
            ):
                refused = CheckRefused("unknown", f"no download {download!r} of yours")
            elif found.state != "awaiting" or now - found.asked_at > DOWNLOAD_VALID:
                refused = CheckRefused(
                    "ended", "this download was fetched or ended after fifteen minutes"
                )
            else:
                await self._pending.put(who.tenant, found.model_copy(update={"state": "done"}))
        if refused is not None or found is None:
            raise refused or CheckRefused("unknown", f"no download {download!r} of yours")
        return _download(found)

    async def _moved(self, who: Resolution, check: PendingAct, state: str, outcome: str) -> None:
        """Inside the open transaction: the act's new state and its ledger entry, together."""
        await self._pending.put(who.tenant, check.model_copy(update={"state": state}))
        await self._ledger.record(
            who.tenant,
            Fact(
                kind=RECHECKED,
                refs=LedgerRefs(tenant=who.tenant, actor=who.identity, action=check.operation),
                outcome=outcome,
                content_digest=check.digest,
            ),
        )


def sweep_tick(
    checks: PendingKeyChecks,
    tenants: ServedTenants,
    clock: Clock,
    *,
    interval_seconds: int = SWEEP_SECONDS,
) -> Callable[[], Awaitable[None]]:
    """The scheduler's sweep of ended key checks and downloads, every tenant this instance
    serves, at most once per interval. A failure is logged and tried again; it never takes the
    scheduler down."""
    last: list[datetime] = []

    async def tick() -> None:
        now = clock.now()
        if last and now - last[0] < timedelta(seconds=interval_seconds):
            return
        last[:] = [now]
        for tenant in await this_round(tenants, "scheduler"):
            try:
                await checks.sweep(tenant)
            except Exception as error:  # sweeping never takes the scheduler down
                log.error(
                    "key checks not swept; the next look tries again",
                    tenant=tenant,
                    error=type(error).__name__,
                )

    return tick


def _download(act: PendingAct) -> Download:
    if act.target is None or act.digest is None:  # a download's validator holds both
        raise CheckRefused("unknown", f"{act.id} is no download")
    return Download(
        id=act.id,
        target=act.target,
        digest=act.digest,
        made_at=act.asked_at,
        expires_at=act.asked_at + DOWNLOAD_VALID,
    )
