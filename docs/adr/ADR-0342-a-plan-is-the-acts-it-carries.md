# ADR-0342 — A plan is the acts it carries

**Status:** accepted · amends ADR-0296 §3 (commissioning a plan that carries an administrative
act) and ADR-0176 §5 and the bound "The identifier stays" · extends ADR-0119 (the session) ·
UC-10.2, UC-11.2, UC-7.3

## Context

Three findings against the running instance share one cause: an act that cannot be undone was
guarded by less than the act needs.

- **The plan path.** A plan draft may carry an administrative act: setting a person's roles,
  granting or withdrawing a right, revoking a channel link (ADR-0296). Commissioning the draft
  checked `tenant.administer` and carried the act out. The same commissioning was offered to a
  person's own assistant on the MCP surface and in Taktus's conversation, where a yes in a
  thread settles it. Whoever controls an administrator's assistant or chat account could give
  any role at once (review R10, finding 1). UC-10.2 §2 says such an act "needs the same right as
  the same act done by hand (UC-7.3), and never a wider one". A surface that by hand offers no
  role change at all must not offer it through a plan.
- **Data protection.** Any person of a tenant could prepare a request for any subject, read
  every request, carry out an erasure and receive an access export with the full content of
  runs they may not see (paper 12, P1 and P2). The only guard was the caller's own statement
  `identity_checked: true`. The identifier of a subject who asked to be erased stayed readable by
  everyone in the request.
- **The session.** Both acts were settled by the browser session alone. A session proves less
  than the account key: it is a cookie on one device, and it lasts hours (ADR-0119).

Passkeys and a registry of rights per operation come later. This decision closes the three
findings with the rights that exist today (`tenant.administer`) and the account key.

## Decision

### 1. A plan is the acts it carries

Commissioning a plan draft that carries an administrative act is guarded as the act it carries:

- It needs the right the act needs by hand. For every act a plan carries today that is
  `tenant.administer`. Nothing wider is asked, and nothing narrower is accepted.
- It needs the person's account key entered again for that one commissioning (§2).
- It is never prepared by an assistant on the MCP surface and never settled in a chat. The
  conversation's acts (`composition/building.py`) refuse to read back a commissioning of such a
  draft, and refuse to carry one out if it was read back before. Both answer that it is
  commissioned in the web app with the account key.
- The command line acts by holding the instance's state, which is the operator's. It passes
  the recheck. Its `taktusctl update commission` is unchanged.

A draft that carries no administrative act is commissioned as before, without the key.

### 2. The account key again, for one act

An act that changes who may do what, or that cannot be undone and leaves Taktus with a person's
data, asks a signed-in person for their account key again. Two acts ask it today: commissioning
a plan that carries an administrative act (`proposal.commission-plan`), and carrying out a
data-protection request (`subject.carry-out`). This is an interim check until a tenant turns on
passkeys, and the web app says so beside the field.

1. The act's first call answers `428` with a **check**: an identifier, the operation, one
   sentence that reads the act back, and when the check ends. Nothing is done.
2. The check is an act waiting for a person (`pending_act`, kind `key_check`). It holds the
   identity that asked, the operation, the digest of the act's arguments and when it was asked.
   It never holds the key.
3. The person calls the act again with the check and the key. The act runs only where the key
   proves the same identity as the caller, the check was asked by that identity for the same
   operation with the same arguments, it is unused, and it is at most five minutes old. The
   check is then used up. A second act asks again.
4. A key that proves no identity, or another one, is refused with `403`: "This key is not
   yours. Nothing was done." The third wrong key closes the check; the person starts again.
5. Every settled check, every wrong key and every closed check is a ledger entry
   `key.rechecked` with the person, the operation and the digest of the arguments. The key is
   never recorded.

For a plan, the arguments are the draft, its version and the act with its arguments. A draft
changed after the check was asked no longer matches it.

### 3. A data-protection request is an administrator's

- Every route of a data-protection request — list, read, prepare, carry out, withdraw, fetch
  the export — needs a role holding `tenant.administer`. Without it the answer is `403` and
  nothing is read or changed. The processing evidence names no subject and stays open to every
  person (ADR-0176 §8).
- Carrying a request out asks for the key again (§2). The carrier's statement that they checked
  who asked is recorded as an entry of its own, `subject.identity_checked`, beside the entry of
  what was done.
- **The export is a download, fetched once.** The answer of an access or portability request no
  longer carries the export. It names a download (`pending_act`, kind `download`) that only the
  person who carried the request out may fetch, once, within fifteen minutes. The download holds
  the digest of the export and when it was made, never the export. Fetching it generates the
  document again from the request's holdings and that moment, and hands it out only where its
  digest is the one `subject.exported` recorded. Where what it reads changed since, the fetch is
  refused, and a new request is prepared. ADR-0176 §5 holds: Taktus stores no copy.
- **An erased subject is kept as a digest only.** Carrying out an erasure replaces the request's
  subject by its digest: `sha256:` and the SHA-256 of the identifier's UTF-8 bytes. Migration
  `0115` does the same for every erasure carried out before. It cannot be reversed, and the
  upgrading guide says so.

## Alternatives

- **Refuse administrative plans altogether.** UC-10.2 grants them. Refusing removes a use case.
- **Ask the key again on every act of the web app.** It slows every act and teaches people to
  type their key without reading. Two acts that cannot be undone are asked; the rest waits for
  the registry of operations and its flags.
- **Bind the check to the session instead of a stored check.** A check kept in one process's
  memory is lost on a restart and unknown to another instance (ADR-0013 A). The stored check
  works on every instance.
- **Keep the export for fifteen minutes.** A stored copy is one more holding of the subject, in
  the database and in every backup taken meanwhile. Generating it again costs a second read and
  keeps nothing.
- **Encrypt the erased subject instead of digesting it.** Whoever holds the key can read it
  back, which is what the erasure asked to prevent.

## Consequences

- An administrator's assistant and chat no longer commission a plan that changes roles or
  rights. Such a plan is commissioned in the web app, with a fresh proof of the account key.
- A person without `tenant.administer` sees no data-protection request. Who handles them is set
  by granting that right to a role.
- The web app's pages for plans and data protection show a sheet for the key. Its look is that
  of the pages around it.
- No old and new code serve side by side: migration 0114 takes every replica of the previous
  release out of readiness, and nothing answers until the first replica of this release is
  ready (ADR-0339, the upgrading guide). No old instance hands out an export in an act's
  answer after the upgrade began.

## Where this promise ends

- **The check binds two acts to a fresh proof of the key, and nothing more.** Commissioning
  a plan that carries an administrative act and carrying out a data-protection request each
  need the account key entered again. A session alone does not settle them. The check does not
  bound what a person holding an administrator's session may do through the other
  administrative acts of the web app, which are settled by the session as before; decisions of the
  next stage settle those. Nor does it tell the person from whoever
  else holds their key: whoever holds the key passes. Passkeys close that later.
- **A key issued after a session began does not settle a check asked in it.** A new key for an
  identity ends every session exchanged for the one before (ADR-0119), so the session that
  asked the check no longer proves anyone.
- **Wrong keys are counted per check.** Three wrong keys close one check; a person may ask a new
  one. A limit per source across checks comes with the credential index's attempt limiter.
- **A plan's carried act is read from the draft as registered.** An act the inventory adds later
  is guarded by this rule only once it is in the inventory's list of acts a plan carries.
- **Only the two named acts ask the key.** Every other act of the web app is settled by the
  session, as before.
- **The digest of a subject can be recomputed by whoever knows the identifier.** It hides who
  asked from a reader of the request, not from someone who already suspects whom. The case
  scopes of the provenance records keep the identifier, as ADR-0176 bounds it; they name what a
  run served, not who asked to be erased.
- **A backup taken before the upgrade or before an erasure still holds the identifier** until
  the backup is gone (ADR-0087).
- **The export is the document the ledger recorded, or none.** A request whose holdings changed
  between carrying out and fetching is refused at the fetch; its content is not delivered.
