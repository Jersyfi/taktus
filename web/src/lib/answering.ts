// A step a run waits for, answered from the run's page (ADR-0039 as amended, DEC-0245). The page
// decides nothing: `GET /runs/{id}/waits` names the steps that wait for this reader and the
// answers each takes, and the page offers a control for those alone. Whether the reader may answer
// is the surface's rule — the role the wait names, or the run's own person where it names none —
// and never the page's. The answer is said where it was given; a failure is said as one, with a
// retry, and a refusal with its reason.

import { failed, read, send, type Answer } from './api';
import type { Problem } from './types';

/** An answer a waiting step takes. */
export type StepAnswer = 'confirm' | 'performed' | 'reject';

/** One step that waits for the reader, as the surface lists it. */
export interface WaitingStep {
	step_id: string;
	method: string;
	/** The engine's cause token: `awaiting_confirmation`, `awaiting_performance`, … */
	cause: string | null;
	/** The role the wait names; null: the person on whose behalf the run acts. */
	role: string | null;
	since: string | null;
	answers: StepAnswer[];
	/** The engine's words for what the step waits for. */
	reason: string | null;
}

export interface Waits {
	run_id: string;
	steps: WaitingStep[];
}

/** What the surface answered to an answer. */
export interface Answered {
	run_id: string;
	step_id: string;
	answer: StepAnswer;
	/** The step had this answer already; nothing more was recorded. */
	already: boolean;
	run_state: string;
	step_state: string;
	text: string;
}

const runPath = (run: string) => `runs/${encodeURIComponent(run)}`;

/** The steps of the run that wait for the reader: `GET /runs/{id}/waits`. */
export function readWaits(base: URL, run: string, fetcher: typeof fetch = fetch): Promise<Answer<Waits>> {
	return read<Waits>(base, `${runPath(run)}/waits`, fetcher);
}

/** Answers one step: `POST /runs/{id}/steps/{step}/{confirm|performed|reject}`. */
export function answerStep(base: URL, run: string, step: string, answer: StepAnswer, fetcher: typeof fetch = fetch) {
	return send<Answered>(base, `${runPath(run)}/steps/${encodeURIComponent(step)}/${answer}`, {}, fetcher);
}

/** The words on each control. */
export const LABEL: Record<StepAnswer, string> = {
	confirm: 'Confirm',
	performed: 'I did it',
	reject: 'Reject'
};

/** The act each control is marked with; `tests/adapters/rest/test_answering.py` finds each
 * beside its command-line flag and its operation. */
export const ACT: Record<StepAnswer, string> = {
	confirm: 'step.confirm',
	performed: 'step.performed',
	reject: 'step.reject'
};

/** What the step asks of the reader, in one sentence. */
export function asked(step: WaitingStep): string {
	const whom = step.role ? `It waits for a person of the role ${step.role}.` : 'It waits for you: the run acts on your behalf.';
	if (step.answers.includes('confirm')) return `${step.step_id} starts only once you confirm it. ${whom}`;
	return `Taktus does not execute ${step.step_id}: you perform it and say so here. ${whom}`;
}

/** What a rejection does, read back before it is sent (ADR-0008). The web app cannot resume a
 * halted run yet; the read-back says so before the person rejects (ADR-0039 as amended). */
export function rejectionReadBack(step: string): string {
	return (
		`Nothing of ${step} runs, and the whole run halts. The web app cannot resume a halted run yet: ` +
		`resuming it needs the command line for now (taktusctl run --resume <run>), and proposes ${step} again.`
	);
}

/** What the page says when the list of what waits for the reader could not be read. */
export const WAITS_UNREAD = 'What waits for you on this run could not be read. The controls shown are from the last read.';

/** Where an answer stands at its control. */
export type Said =
	| { kind: 'done'; text: string }
	| { kind: 'refused'; text: string }
	| { kind: 'failed'; text: string; answer: StepAnswer };

/** What the page says at the control once the surface answered. A failure of the surface or the
 * way to it is a failure, with a retry; a refusal is said with the surface's reason. */
export function saidOf(answer: StepAnswer, result: { ok: true; body: Answered } | { ok: false; problem: Problem }): Said {
	if (result.ok) return { kind: 'done', text: result.body.text };
	const reason = result.problem.detail || result.problem.title;
	if (failed(result.problem)) return { kind: 'failed', text: `Not answered: ${reason}`, answer };
	return { kind: 'refused', text: `Not answered: ${reason}` };
}
