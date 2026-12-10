"""The account key asked for again before one act, and a document fetched once, wired
(ADR-0342 §2, `adapters/driving/rest/checks.py`).

A check and a download are acts waiting for a person (`PendingAct`, kinds `key_check` and
`download`), each under an identifier of its own; a row is never deleted, its state moves on.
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
from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, Protocol

from taktus.adapters.driving.rest.checks import AskedCheck, CheckRefused, Download
from taktus.components.reporting.domain.model import PendingAct
from taktus.ports.clock import Clock, Identifiers
from taktus.ports.identity import Resolution
from taktus.ports.ledger import Fact, Ledger
from taktus.ports.persistence import Repository, UnitOfWork
from taktus.shared.v1 import LedgerRefs

RECHECKED = "key.rechecked"
CHECK_VALID = timedelta(minutes=5)
DOWNLOAD_VALID = timedelta(minutes=15)
TRIES = 3
"""Wrong keys a check takes; the last of them closes it."""


class KeyProof(Protocol):
    """The identity an account key proves, or None: the identity component's sign-in compare."""

    async def authenticate(self, key: str) -> Resolution | None: ...


def digest_of(arguments: Mapping[str, Any]) -> str:
    canonical = json.dumps(dict(arguments), ensure_ascii=False, sort_keys=True, default=str)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class PendingKeyChecks:
    def __init__(
        self,
        pending: Repository[PendingAct],
        keys: KeyProof,
        ledger: Ledger,
        work: UnitOfWork,
        clock: Clock,
        ids: Identifiers,
    ) -> None:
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
        now = self._clock.now()
        async with self._work.transaction(who.tenant):
            found = await self._pending.get(who.tenant, check)
        if (
            found is None
            or found.kind != "key_check"
            or found.by != who.identity
            or found.operation != operation
            or found.digest is None
            or not hmac.compare_digest(found.digest, wanted)
        ):
            raise CheckRefused("unknown", f"no key check {check!r} of yours for this act")
        if found.state != "awaiting":
            raise CheckRefused("ended", "this check was used or closed; start the act again")
        if now - found.asked_at > CHECK_VALID:
            await self._moved(who, found, "dropped", "ended")
            raise CheckRefused("ended", "this check ended after five minutes; start the act again")
        proved = await self._keys.authenticate(key)
        if proved is None or (proved.tenant, proved.identity) != (who.tenant, who.identity):
            tries = found.attempts + 1
            closed = tries >= TRIES
            await self._moved(
                who,
                found.model_copy(update={"attempts": tries}),
                "dropped" if closed else "awaiting",
                "closed" if closed else "wrong_key",
            )
            if closed:
                raise CheckRefused(
                    "closed", "a third wrong key closed this check; nothing was done"
                )
            raise CheckRefused("wrong_key", "This key is not yours. Nothing was done.")
        await self._moved(who, found, "done", "confirmed")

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
        now = self._clock.now()
        async with self._work.transaction(who.tenant):
            found = await self._pending.get(who.tenant, download)
            if (
                found is None
                or found.kind != "download"
                or found.by != who.identity
                or found.operation != operation
                or found.target != target
            ):
                raise CheckRefused("unknown", f"no download {download!r} of yours")
            if found.state != "awaiting" or now - found.asked_at > DOWNLOAD_VALID:
                raise CheckRefused(
                    "ended", "this download was fetched or ended after fifteen minutes"
                )
            await self._pending.put(who.tenant, found.model_copy(update={"state": "done"}))
        return _download(found)

    async def _moved(self, who: Resolution, check: PendingAct, state: str, outcome: str) -> None:
        async with self._work.transaction(who.tenant):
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
