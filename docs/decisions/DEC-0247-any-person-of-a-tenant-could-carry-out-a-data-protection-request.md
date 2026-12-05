# DEC-0247 — Any person of a tenant could carry out a data-protection request

**Category:** DEFECT
**Raised in:** the review of the web app's concept (DEC-0245), item N5, while reading
`src/taktus/adapters/driving/rest/subjects.py`
**Issue:** #708, opened with the pull request that corrects it, never before: the repository is
public

## 1. What this is about

The HTTP surface serves the data-protection requests of UC-11.2: `/subjects/requests` to list
and prepare, one request to show, its confirmation and its withdrawal, and `/evidence`
(ADR-0176). Each route asked only that the caller was signed in. Any person of a tenant could
therefore list every request, read where a subject's data is, carry out an erasure, receive an
export of a subject's data, and withdraw a request. A test reproduced it: a person with no role
confirmed a prepared erasure, and the surface answered `200` with the person as
`carried_out_by`.

ADR-0176 named no right for these acts. UC-11.2 requires that a person confirms a request after
checking the requester's identity; it says nothing about which person. Rights are a role's, and
an act gets the least it needs (UC-7.3, principle 12). Nothing in the vision lets every person of
a tenant erase a subject's data. The repository was silent where it had to speak, and the code
filled the silence with the widest answer. The tests of the routes held only that a key was
needed, so the hole was not seen.

## 2. Why you are being asked

You are not. A fault in what the repository says, and a hole in a gate's coverage, are
documentation defects, corrected and recorded (ADR-0017, CLAUDE.md §11 point 11). Which right
closes it follows from DEC-0245, which you approved: "only an administrator carries out a
data-protection request".

## 3. What you must decide

Nothing.

## 4. What you need to know to decide

- **The correction.** Every route of `/subjects` and `/evidence` needs a role holding
  `tenant.administer`. The surface asks it as the administrative routes do, by the same
  function, with the same `403` and the same sentence. ADR-0176 gains §10 and its bounds.
- **They are administrative acts, recorded as such.** The six acts join the inventory of
  administrative acts (UC-10.2) with their command, operation and page. The three reads — the
  list, one request, the evidence — now leave `administration.read` naming the reader, and for
  one request the request; never the subject. An act that changes something was a ledger entry
  already.
- **No new right.** `tenant.administer` exists. Nothing is granted at start-up.
- **The command line asks no role.** `taktusctl subject` and `taktusctl evidence` act by
  holding the instance's state, as every `taktusctl` command does: they are the instance's
  administrator already. Its reads now take `--identity` and leave the same entry.
- **The MCP surface offers no data-protection tool**, so nothing changes there.
- **The web app** shows the refusal on the page *Data protection* and on the processing
  evidence, under the page's name, as the other administrative pages do.
- **The gate is stricter.** For each of the six routes a test proves: no role is refused, a
  role without the right is refused, a role with it is served, and another tenant's
  administrator sees nothing of this tenant. No check was removed or loosened.
- **Who it affects.** Every instance that serves the web app. A person who prepared or carried
  out a request without the right will be refused from now on. Requests already carried out
  stay as the ledger recorded them, with who acted. On an instance where the people who use
  *Administration* already hold `tenant.administer`, nothing changes for them. An
  administrator whose role lacks the right regains access on the instance's machine:
  `taktusctl identity grant --role <role> --right tenant.administer`.

## 5. Options

None for the owner.

## 6. What is blocked

Nothing.

## 7. How to answer

Nothing to answer. To object: "Reopen DEC-0247" in an issue.

## Outcome

**Corrected:** 2026-12-05
**What was wrong:** the routes of the data-protection requests and the processing evidence let
any signed-in person of a tenant prepare, read, carry out and withdraw a request, and read the
evidence.
**Why it was wrong:** ADR-0176 named no right for them, and the tests of the routes held only
that a key was needed.
**What it now says:** every route needs a role holding `tenant.administer` (ADR-0176 §10), and
each of its acts, reads among them, is an administrative act in the ledger.
**What changed in substance:** who may act on the HTTP surface; nothing of what a request does.
**Recorded in:** the pull request that corrects it
