# DEC-0246 — A process that needs much could not be started from the conversation or an agent

**Category:** DEFECT
**Raised in:** the pull request "a large process starts from the conversation"; found by the
web app concept (DEC-0245)
**Issue:** none; a defect is corrected, not asked (ADR-0017 §2)

## 1. What this is about

ADR-0299 §1 says that a person's agent starts a run that needs much of what remains of a limit
by giving `accept_demand`, and that the conversation states the demand in what it reads back.
The code did neither. The act `start_process` declared no `accept_demand`
(`components/command/domain/model/conversation.py`), so the conversation and a person's agent
could never accept a demand. Taktus answered such a start "ask again with accept_demand true",
and the act refused that argument. Over MCP the refusal was not caught: the call was recorded as
`failed`, not `refused`.

## 2. Why you are being asked

You are not. The code contradicted its ADR: entry M1.4.

## 3. What you must decide

Nothing.

## 4. What you need to know to decide

The fault was found by reading the code. A test reproduced it on both paths before the fix.

## 5. Options

None for the owner.

## 6. What is blocked

Nothing.

## 7. How to answer

Nothing to answer. To object: "Reopen DEC-0246" in an issue.

## Outcome

**Corrected:** 2026-12-05
**What was wrong:** `start_process` took no `accept_demand`, in the conversation and over MCP; over MCP a start that needed much was recorded as failed.
**Why it was wrong:** the demand of ADR-0299 reached the catalogue's HTTP start and the plan dialogue; the act list of ADR-0324 was written after it and declared the argument only for `commission_plan`.
**What it now says:** `start_process` takes `accept_demand`. Without it, a start that needs much is refused with its demand, in the words of the HTTP start: the estimate, its basis, and the share of what remains of which limit. The conversation tells the person to say that they accept it; the MCP tool answers with the demand and the argument, and records the call as refused. With the acceptance, the conversation's read-back states that demand, and the person's yes starts the run.
**What changed in substance:** a large process can be started from the conversation and by a person's own agent; the acceptance is never assumed.
**Recorded in:** the pull request "a large process starts from the conversation"
