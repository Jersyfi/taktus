<!--
	The steps of a run that wait for the reader, each with the answers it takes (ADR-0039 as amended,
	DEC-0245). The surface names them: a control is shown only for a step it says this reader may
	answer, and only for the answers it says the step takes. A rejection halts the run, so it is
	read back before it is sent (ADR-0008). The answer is said at the control; a failure is said as
	one, with a retry. Every control names its step in its accessible name, and "Not now" gives the
	focus back to the control that opened the read-back. Where the last read of what waits failed,
	the controls of the read before stay and the failure is said, with a retry. No person is named
	here (principle 14).
-->
<script lang="ts">
	import { tick } from 'svelte';
	import { asked, rejectionReadBack, WAITS_UNREAD, type Said, type StepAnswer, type WaitingStep } from './answering';

	let {
		steps,
		said = {},
		busy = null,
		unread = false,
		onAnswer,
		onReread = () => {}
	}: {
		/** The steps the surface says wait for this reader. */
		steps: WaitingStep[];
		/** What the surface answered, by step. */
		said?: Record<string, Said>;
		/** The step whose answer is under way, if any. */
		busy?: string | null;
		/** The last read of what waits failed: `steps` is the read before it. */
		unread?: boolean;
		onAnswer: (step: string, answer: StepAnswer) => void;
		onReread?: () => void;
	} = $props();

	let rejecting: string | null = $state(null);
	let section: HTMLElement | undefined = $state();

	async function notNow(step: string) {
		rejecting = null;
		await tick();
		section?.querySelector<HTMLButtonElement>(`[data-opens-reject="${CSS.escape(step)}"]`)?.focus();
	}
	const answered = $derived(Object.keys(said).filter((id) => !steps.some((s) => s.step_id === id)));
</script>

{#if steps.length || answered.length || unread}
	<section class="answers" aria-labelledby="answers-title" bind:this={section}>
		<h2 id="answers-title">Waits for you</h2>
		{#if unread}
			<p class="said refused" role="alert" data-said="unread">{WAITS_UNREAD}</p>
			<button type="button" onclick={onReread}>Try again</button>
		{/if}
		<ul>
			{#each steps as step (step.step_id)}
				{@const result = said[step.step_id]}
				<li class="card" data-waiting={step.step_id}>
					<p class="eyebrow">{step.step_id} · {step.method}</p>
					<p id="asked-{step.step_id}">{asked(step)}</p>
					{#if step.reason}<p class="muted">{step.reason}</p>{/if}
					{#if rejecting === step.step_id}
						<div class="confirm">
							<p id="reject-{step.step_id}">{rejectionReadBack(step.step_id)}</p>
							<div class="row">
								<button
									type="button"
									class="primary"
									data-act="step.reject"
									aria-describedby="reject-{step.step_id}"
									disabled={busy !== null}
									onclick={() => {
										rejecting = null;
										onAnswer(step.step_id, 'reject');
									}}>Reject {step.step_id}</button
								>
								<button type="button" aria-label="Not now: keep {step.step_id} waiting" disabled={busy !== null} onclick={() => void notNow(step.step_id)}
									>Not now</button
								>
							</div>
						</div>
					{:else}
						<div class="row">
							{#if step.answers.includes('confirm')}
								<button type="button" class="primary" data-act="step.confirm" aria-label="Confirm {step.step_id}" aria-describedby="asked-{step.step_id}" disabled={busy !== null} onclick={() => onAnswer(step.step_id, 'confirm')}
									>Confirm</button
								>
							{/if}
							{#if step.answers.includes('performed')}
								<button type="button" class="primary" data-act="step.performed" aria-label="I did {step.step_id}" aria-describedby="asked-{step.step_id}" disabled={busy !== null} onclick={() => onAnswer(step.step_id, 'performed')}
									>I did it</button
								>
							{/if}
							{#if step.answers.includes('reject')}
								<button
									type="button"
									data-opens-reject={step.step_id}
									aria-label="Reject {step.step_id}…"
									aria-describedby="asked-{step.step_id}"
									disabled={busy !== null}
									onclick={() => (rejecting = step.step_id)}>Reject…</button
								>
							{/if}
						</div>
					{/if}
					{#if busy === step.step_id}
						<p class="muted" aria-live="polite">Answering…</p>
					{:else if result}
						<p class="said" class:refused={result.kind !== 'done'} role={result.kind === 'done' ? 'status' : 'alert'} data-said={result.kind}>
							{result.text}
						</p>
						{#if result.kind === 'failed'}
							<button type="button" aria-label="Try again: answer {step.step_id}" disabled={busy !== null} onclick={() => onAnswer(step.step_id, result.answer)}
								>Try again</button
							>
						{/if}
					{/if}
				</li>
			{/each}
			{#each answered as id (id)}
				{@const result = said[id]}
				<li class="card" data-answered={id}>
					<p class="eyebrow">{id}</p>
					<p class="said" role="status" data-said={result?.kind}>{result?.text}</p>
				</li>
			{/each}
		</ul>
	</section>
{/if}

<style>
	.answers {
		margin-top: 2rem;
		max-width: 52rem;
	}
	ul {
		list-style: none;
		padding: 0;
		display: grid;
		gap: 0.5rem;
	}
	.card {
		border: 1px solid var(--border-subtle);
		border-radius: var(--r-lg);
		padding: 0.9rem 1.1rem;
		box-shadow: inset 3px 0 0 var(--family-person);
	}
	.card p {
		margin: 0.25rem 0;
	}
	.muted {
		color: var(--text-secondary);
	}
	.row {
		display: flex;
		gap: 0.5rem;
		flex-wrap: wrap;
		margin-top: 0.5rem;
	}
	.confirm {
		background: var(--bg-surface);
		border-radius: var(--r-lg);
		padding: 0.75rem 0.9rem;
		margin-top: 0.6rem;
	}
	.said {
		background: var(--bg-surface);
		border-radius: var(--r-lg);
		padding: 0.6rem 0.9rem;
		margin-top: 0.6rem;
	}
	.said.refused {
		border-inline-start: var(--bw-thick) solid var(--family-alert);
	}
</style>
