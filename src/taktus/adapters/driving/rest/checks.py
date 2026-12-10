"""The account key asked for again before one act, and a document fetched once (ADR-0342).

Two acts of the HTTP surface ask a signed-in person for their account key again before they
run: carrying out a data-protection request, and commissioning a plan that carries an
administrative act. A browser session proves who is at the keyboard less well than the key
does, and both acts cannot be undone. Until a tenant turns on a stronger check, this is the
interim check (ADR-0342 §2):

1. The act's first call is answered `428` with a **check**: its identifier, the operation, the
   one sentence that reads the act back, and when the check ends — five minutes after it was
   asked. Nothing was done.
2. The person enters their key, and the act is called again with the check and the key. The
   act runs only where the key proves the same identity as the caller, the check was asked by
   that identity for the same operation with the same arguments, it is unused, and it has not
   ended. One key entry settles one act; the next act asks again.
3. A wrong key is refused with "This key is not yours. Nothing was done." The third wrong key
   closes the check, and the person starts again. Each refusal is recorded without the key.

An access or portability export is then not in the act's answer: the answer names a
**download** the person who carried the request out may fetch once, within fifteen minutes. The
document is generated again when it is fetched, and handed out only where its digest is the
one recorded when the request was carried out; it is stored nowhere (ADR-0176 §5).

This module names what the routes ask; the composition root answers it (`composition/
key_checks.py`), over the store of acts waiting for a person and the identity component.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol

from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from taktus.adapters.driving.rest.problems import problem
from taktus.ports.identity import Resolution

type Refusal = Literal["wrong_key", "closed", "ended", "unknown"]

WRONG_KEY = "This key is not yours. Nothing was done."
INTERIM = "This asks for your account key again until your organisation turns on a stronger check."


class CheckRefused(Exception):
    """A key check or a download that does not let the act run; nothing was done.

    `wrong_key`: the key proves no identity, or another one. `closed`: the third wrong key
    closed the check. `ended`: the check or the download is older than it may be, or used.
    `unknown`: no such check or download of this person for this act."""

    def __init__(self, reason: Refusal, message: str) -> None:
        self.reason: Refusal = reason
        super().__init__(message)


@dataclass(frozen=True)
class AskedCheck:
    """A key check asked for one act, as the person is shown it."""

    id: str
    operation: str
    readback: str
    expires_at: datetime

    def document(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "operation": self.operation,
            "readback": self.readback,
            "expires_at": self.expires_at.isoformat(),
            "says": INTERIM,
        }


@dataclass(frozen=True)
class Download:
    """A document a person may fetch once: what it is of, its digest, and when it was made."""

    id: str
    target: str
    digest: str
    made_at: datetime
    expires_at: datetime


class KeyChecks(Protocol):
    async def ask(
        self, who: Resolution, operation: str, arguments: Mapping[str, Any], readback: str
    ) -> AskedCheck:
        """A key check for one act of `who`, five minutes long."""
        ...

    async def settle(
        self,
        who: Resolution,
        check: str,
        key: str,
        operation: str,
        arguments: Mapping[str, Any],
    ) -> None:
        """Returns where the key settles the check for exactly this act, using it up; raises
        `CheckRefused` otherwise, and the act does not run."""
        ...

    async def offer(
        self, who: Resolution, operation: str, target: str, digest: str, made_at: datetime
    ) -> Download:
        """A document of `target` that `who` may fetch once, fifteen minutes from `made_at`."""
        ...

    async def take(self, who: Resolution, download: str, operation: str, target: str) -> Download:
        """The download, used up; raises `CheckRefused` where it is not `who`'s for this
        target, was taken, or ended."""
        ...


class KeyBody(BaseModel):
    """The account key entered again, with the check it settles."""

    model_config = ConfigDict(extra="forbid")

    check: str = Field(min_length=1, description="The check the act's first call answered.")
    key: str = Field(
        min_length=1,
        description="Your account key. It is compared and forgotten: never stored, never logged.",
    )


def asked(check: AskedCheck) -> JSONResponse:
    """The act's first call: nothing was done, the key is asked for this one act."""
    return problem(
        428,
        f"{check.readback} Enter your account key again to confirm; nothing was done yet.",
        title="Precondition required",
        check=check.document(),
    )


def refused(error: CheckRefused) -> JSONResponse:
    """A key check that did not let the act run."""
    if error.reason == "wrong_key":
        return problem(403, WRONG_KEY, reason=error.reason)
    return problem(409, str(error), reason=error.reason)
