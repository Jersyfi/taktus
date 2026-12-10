// A step that waits for the reader, answered from the run's page (ADR-0039 as amended, DEC-0245):
// a control only for the answers the surface says the step takes, the answer said at the control,
// a failure said as one with a retry, a refusal with its reason, and a rejection read back first.

import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import AnswerPanel from './AnswerPanel.svelte';
import { answerStep, asked, readWaits, rejectionReadBack, saidOf, type Answered, type WaitingStep } from './answering';
import { fromSurface, KIND_WORD, stepsLine } from './todayData';
import type { OverviewLevel } from './types';

const CONFIRM: WaitingStep = {
	step_id: 'check',
	method: 'rule',
	cause: 'awaiting_confirmation',
	role: null,
	since: '2026-12-05T10:00:00Z',
	answers: ['confirm', 'reject'],
	reason: 'waits for a person to confirm it before it starts (level 2)'
};
const PERFORM: WaitingStep = {
	...CONFIRM,
	step_id: 'approve',
	method: 'human',
	cause: 'awaiting_role',
	role: 'finance-lead',
	answers: ['performed', 'reject']
};
const ANSWERED: Answered = {
	run_id: 'run_1',
	step_id: 'check',
	answer: 'confirm',
	already: false,
	run_state: 'waiting_human',
	step_state: 'planned',
	text: 'Confirmed. A runner starts the step.'
};
const nothing = () => {};

describe('a control only where the surface says the reader may answer', () => {
	it('draws no section when no step waits for the reader', () => {
		expect(render(AnswerPanel, { props: { steps: [], onAnswer: nothing } }).body).not.toContain('Waits for you');
	});

	it('offers Confirm and Reject for a step at level 2, and no report of a performed act', () => {
		const html = render(AnswerPanel, { props: { steps: [CONFIRM], onAnswer: nothing } }).body;
		expect(html).toContain('data-waiting="check"');
		expect(html).toContain('data-act="step.confirm"');
		expect(html).not.toContain('data-act="step.performed"');
		expect(html).toContain('Reject…');
		// A rejection is read back before it is sent: its own control appears only then.
		expect(html).not.toContain('data-act="step.reject"');
	});

	it('offers "I did it" for a step a person of a role performs, and names the role, never a person', () => {
		const html = render(AnswerPanel, { props: { steps: [PERFORM], onAnswer: nothing } }).body;
		expect(html).toContain('data-act="step.performed"');
		expect(html).not.toContain('data-act="step.confirm"');
		expect(asked(PERFORM)).toContain('the role finance-lead');
		expect(asked(CONFIRM)).toContain('starts only once you confirm it');
	});
});

describe('the answer is said at its control', () => {
	it('says what the surface answered', () => {
		const said = saidOf('confirm', { ok: true, body: ANSWERED });
		expect(said).toEqual({ kind: 'done', text: 'Confirmed. A runner starts the step.' });
		const html = render(AnswerPanel, { props: { steps: [], said: { check: said }, onAnswer: nothing } }).body;
		expect(html).toContain('data-answered="check"');
		expect(html).toContain('Confirmed. A runner starts the step.');
	});

	it('says a refusal with the surface’s reason, and offers no retry for it', () => {
		const said = saidOf('confirm', { ok: false, problem: { status: 403, title: 'Forbidden', detail: 'step check waits for a person of the role finance-lead' } });
		expect(said.kind).toBe('refused');
		const html = render(AnswerPanel, { props: { steps: [CONFIRM], said: { check: said }, onAnswer: nothing } }).body;
		expect(html).toContain('the role finance-lead');
		expect(html).not.toContain('Try again');
	});

	it('says a failure as a failure, with a retry', () => {
		const said = saidOf('confirm', { ok: false, problem: { status: 0, title: 'Not reached', detail: 'The surface could not be reached.' } });
		expect(said).toEqual({ kind: 'failed', text: 'Not answered: The surface could not be reached.', answer: 'confirm' });
		const html = render(AnswerPanel, { props: { steps: [CONFIRM], said: { check: said }, onAnswer: nothing } }).body;
		expect(html).toContain('data-said="failed"');
		expect(html).toContain('Try again');
	});

	it('reads the waits and sends each answer to the step’s own address', async () => {
		const seen: { url: string; method: string }[] = [];
		const fetcher = (async (url: URL, init?: RequestInit) => {
			seen.push({ url: String(url), method: init?.method ?? 'GET' });
			return new Response(JSON.stringify({ run_id: 'run 1', steps: [] }), { status: 200 });
		}) as unknown as typeof fetch;
		const base = new URL('https://taktus.test/p/');
		await readWaits(base, 'run 1', fetcher);
		await answerStep(base, 'run 1', 'check', 'confirm', fetcher);
		await answerStep(base, 'run 1', 'check', 'performed', fetcher);
		await answerStep(base, 'run 1', 'check', 'reject', fetcher);
		expect(seen).toEqual([
			{ url: 'https://taktus.test/p/runs/run%201/waits', method: 'GET' },
			{ url: 'https://taktus.test/p/runs/run%201/steps/check/confirm', method: 'POST' },
			{ url: 'https://taktus.test/p/runs/run%201/steps/check/performed', method: 'POST' },
			{ url: 'https://taktus.test/p/runs/run%201/steps/check/reject', method: 'POST' }
		]);
	});
});

describe('a step that waits for the reader is listed among what waits', () => {
	it('keeps the step a wait of its own kind, linked to its run', () => {
		const today = fromSurface({
			overview: {} as OverviewLevel,
			counts: { waiting_for_you: 1 },
			waits: [{ kind: 'step', title: 'Confirm step check of run run_1 (p@1)', link: '#/runs/run_1/steps/check', since: '2026-12-05T10:00:00Z', urgent: false }]
		});
		expect(today.counts.waiting_for_you).toBe(1);
		expect(today.waits).toEqual([
			{ kind: 'step', title: 'Confirm step check of run run_1 (p@1)', link: '#/runs/run_1/steps/check', since: '2026-12-05T10:00:00Z', urgent: false }
		]);
		expect(KIND_WORD.step).toBe('Step to answer');
	});
});

describe('a rejection says the run halts, and the controls name their step', () => {
	it('reads back that the run halts and that resuming it needs the command line for now', () => {
		const said = rejectionReadBack('check');
		expect(said).toContain('the whole run halts');
		expect(said).toContain('command line');
	});

	it('names the step in every control’s accessible name', () => {
		const html = render(AnswerPanel, { props: { steps: [CONFIRM, PERFORM], onAnswer: nothing } }).body;
		expect(html).toContain('aria-label="Confirm check"');
		expect(html).toContain('aria-label="I did approve"');
		expect(html).toContain('aria-label="Reject check…"');
		expect(html).toContain('aria-describedby="asked-check"');
	});

	it('keeps the last controls when the read of what waits failed, and says so with a retry', () => {
		const html = render(AnswerPanel, { props: { steps: [CONFIRM], unread: true, onAnswer: nothing } }).body;
		expect(html).toContain('data-said="unread"');
		expect(html).toContain('data-act="step.confirm"');
		expect(html).toContain('Try again');
	});

	it('gives Waits a line for the steps with their count and a way to every waiting run', () => {
		expect(stepsLine({ waiting: 2, more: false })).toMatchObject({ href: '#/runs?state=waiting_human' });
		expect(stepsLine({ waiting: 2, more: false })?.text).toContain('2 wait for you');
		expect(stepsLine({ waiting: 25, more: true })?.text).toContain('at least 25');
		expect(stepsLine(undefined)).toBeNull();
	});
});
