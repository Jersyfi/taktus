"""The credential index: where a credential is looked up before its tenant is known (ADR-0340).

A person presents an account key, an agent key or a browser session's token, and nothing else
says which tenant they belong to. The index answers that in one read: the digest of the
credential names its tenant and identity. The tenant's own record is then read, and it alone
decides whether the credential still proves the identity. A row of the index proves nothing by
itself; it only says where to look. A digest the index does not hold reads no tenant at all.

A row is written, ended and removed inside the unit of work of its tenant, in the transaction
that changes the credential, so that the index and the tenant's record change together. The
lookup and the sweep belong to the instance and open transactions of their own.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Literal, Protocol

from pydantic import Field

from taktus.ports.persistence import Tenant
from taktus.shared.v1 import Value

type CredentialKind = Literal["key", "agent_key", "session"]
"""An account key (ADR-0040), an agent key (ADR-0131) or a browser session's token (ADR-0119)."""


class IndexedCredential(Value):
    """One credential: the digest it is presented by, where it belongs, until when it holds."""

    id: str = Field(min_length=1)
    """The digest of the credential, as its own record keeps it; the credential is kept nowhere."""
    kind: CredentialKind
    tenant: str = Field(min_length=1)
    identity: str = Field(min_length=1)
    expires_at: datetime | None = None
    """When it stops holding by its time; None for a key, which has none."""
    ended_at: datetime | None = None
    """When it was replaced; None while it was not. An ended row is never found."""


class CredentialIndex(Protocol):
    async def find(self, digest: str, kind: CredentialKind) -> Sequence[IndexedCredential]:
        """The rows of `kind` that hold `digest` and were not ended, in every tenant; none
        when the index holds no such digest. One indexed read, and no tenant's record."""
        ...

    async def put(self, tenant: Tenant, credential: IndexedCredential) -> None:
        """Index a credential of `tenant`, inside the tenant's open unit of work."""
        ...

    async def end(
        self, tenant: Tenant, identity: str, kind: CredentialKind, at: datetime, *, keep: str
    ) -> None:
        """End every row of `kind` of the identity except the one of `keep`, inside the
        tenant's open unit of work: a new key ends the one before (ADR-0119 §4)."""
        ...

    async def remove(self, tenant: Tenant, digest: str) -> None:
        """Remove the row of `digest`, inside the tenant's open unit of work: a sign-out."""
        ...

    async def sweep(self, now: datetime) -> int:
        """Remove every row that expired or was ended before `now`, in every tenant; how
        many."""
        ...
