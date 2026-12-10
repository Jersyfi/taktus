# ADR-0340 — Lookups before a tenant is known

**Status:** accepted · beside ADR-0020 §4 · amends ADR-0320 §3 (the directory's memory of where a digest was found) and ADR-0119 §6 (what is kept of a session) · stage 0 of the web-app concept (rows 0.12 and 0.8)

## Context

ADR-0020 isolates every tenant's rows: a transaction names its tenant, and row-level security
admits that tenant's rows alone. A person who presents an account key, an agent key or a browser
session's token names no tenant. The identity directory therefore looked for the key in every
tenant the instance serves: it read every identity of every tenant, compared each digest, and
stopped at the first that matched. A wrong key read them all (security review R3, finding P8).
Every unauthenticated request to `POST /session`, a route that takes the key or `/mcp` cost a
read of every identity of the instance. A flood of guesses was a cheap way to stop the instance
for every tenant, which contradicts CLAUDE.md §2 A.

ADR-0320 §3 softened it: the directory remembered in which tenant a digest was last found, and
looked there first. A wrong key was still never found, so it still read every tenant.

A sign-out marked the session ended and kept its row (ADR-0119 §6). Every sign-in and sign-out of
a person stayed in the table, a record of when the person used the web app.

## Decision

### 1. One table names the tenant of a credential

`credential_index` (migration 0114) holds one row per credential: its digest, its kind (`key`,
`agent_key` or `session`), its tenant, its identity, when it expires and when it was ended. The
credential itself is kept nowhere, as before. The digest is indexed, so a lookup is one indexed
read.

### 2. The table belongs to the instance, with `worker_relay`'s policy

A lookup reads every tenant's rows in a transaction of its own that sets `taktus.credentials` to
`on`, as the relay's store sets `taktus.relay` (migration 0087). Two policies admit only such a
transaction: `credential_lookup` for reading, `credential_sweep` for removing. No tenant's
transaction sets the setting. A tenant's own transaction reads and writes its own rows only,
under the policy `tenant_isolation` that every tenant's table has.

### 3. A row changes with its credential

A row is written, ended or removed in the transaction of the tenant that changes the credential:
a new identity's key, a new key or agent key, a sign-in, a sign-out. The index and the tenant's
record therefore commit together or not at all. A new key ends the row of the key before it at
once. A sign-out removes the session's row and the session itself.

### 4. The index says where to look, the tenant's record decides

`authenticate`, `authenticate_agent` and `session` ask the index first. A digest the index does
not hold, or holds only ended, reads no tenant and no identity: the answer is none at once. A
digest it holds names a tenant and an identity; the directory reads that one identity, or that
one session, in that tenant, and compares the digest there in constant time. A row that outlived
its credential proves nothing. The directory's memory of ADR-0320 §3 is gone: the index
replaces it.

### 5. What expired or ended is swept

The elected scheduler removes, at every look, every row that expired or was ended. A session row
expires at the session's own time.

### 6. A restore indexes the keys again

A tenant's export leaves the index out, as it leaves out the sessions (ADR-0221). A restore
writes the rows of the restored identities' keys and agent keys from the identities themselves,
in the restore's transaction.

### 7. The previous release leaves readiness

The previous release would hand out keys and sessions the index does not hold, and nobody could
use them. Migration 0114 therefore names itself as the oldest build its schema serves
(ADR-0093 §1). The previous release leaves readiness when it runs, and no replica of it serves
beside a new one. Migration 0114 fills the index once from every tenant's keys, agent keys and
sessions that have not ended or expired.

## Alternatives

- **A limit on attempts per source.** It bounds how often a guess is tried, not what one guess
  costs. It follows in a later stage, beside the index, and counts against the same instance.
- **A tenant named in the key.** A key would say which tenant it belongs to, and the lookup
  would read that tenant alone. Every key handed out so far would have to be replaced, and a
  wrong key would still read one whole tenant.
- **A cache in each replica.** What ADR-0320 §3 did. A wrong key is never in a cache, and the
  replicas do not share one.
- **Keeping ended sessions.** The table would keep growing, and would keep when every person
  signed in and out (principle 14).

## Consequences

- The ports gain `CredentialIndex` (`ports/credentials.py`), with an adapter in memory and one
  in PostgreSQL; `Removable`, a repository whose items a sign-out removes, answered for the
  sessions alone. The application role may delete a session.
- `IdentityDirectory` takes the index, and its `sweep_credentials` runs in the scheduler's look.
- A key lookup costs one indexed read and, for a key the index holds, one read of one identity.
- An upgrade to this release has a window in which no replica is ready: from migration 0114 to
  the first replica of this release ready (`make verify-upgrade` measures it).

## Where this promise ends

Only the tables named here are looked up before a tenant is known: `credential_index`, for the
account key, the agent key and the browser session. A link code written in a chat by an unknown
sender is still looked for in every tenant, and so is an account linked to a channel. A row of
the index is a hint, not a proof: the tenant's own record decides, so a row that outlived its
credential admits nobody. A digest the index lost is a key that no longer works,
until an administrator issues a new one. The sweep removes rows at the scheduler's look, so an
ended row may stay until the next look; it is never found meanwhile. The index does not limit
how often anyone guesses.
