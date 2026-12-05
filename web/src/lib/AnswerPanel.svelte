<!--
	The steps of a run that wait for the reader, each with the answers it takes (ADR-0039 as amended,
	DEC-0245). The surface names them: a control is shown only for a step it says this reader may
	answer, and only for the answers it says the step takes. A rejection halts the run, so it is
	read back before it is sent (ADR-0008). The answer is said at the control; a failure is said as
	one, with a retry. No person is named here (principle 14).
-->
<script lang="ts">
	import { asked, rejectionReadBack, type Said, type StepAnswer, type WaitingStep } from './answering';

	let {
		steps,
		said = {},
		busy = null,
		onAnswer
	}: {
		/** The steps the surface says wait for this reader. */
		steps: WaitingStep[];
		/** What the surface answered, by step. */
		said?: Record<string, Said>;
		/** The step whose answer is under way, if any. */
		busy?: string | null;
		onAnswer: (step: string, answer: StepAnswer) => void;
	} = $props();

	let rejecting: string | null = $state(null);
	const answered = $derived(Object.keys(said).filter((id) => !steps.some((s) => s.step_id === id)));
</script>

{#if steps.length || answered.length}
	<section class="answers" aria-labelledby="answers-title">
		<h2 id="answers-title">Waits for you</h2>
		<ul>
			{#each steps as step (step.step_id)}
				{@const result = said[step.step_id]}
				<li class="card" data-waiting={step.step_id}>
					<p class="eyebrow">{step.step_id} · {step.method}</p>
					<p>{asked(step)}</p>
					{#if step.reason}<p class="muted">{step.reason}</p>{/if}
					{#if rejecting === step.step_id}
						<div class="confirm">
							<p>{rejectionReadBack(step.step_id)}</p>
							<div class="row">
								<button
									type="button"
									class="primary"
									data-act="step.reject"
									disabled={busy !== null}
									onclick={() => {
										rejecting = null;
										onAnswer(step.step_id, 'reject');
									}}>Reject {step.step_id}</button
								>
								<button type="button" disabled={busy !== null} onclick={() => (rejecting = null)}>Not now</button>
							</div>
						</div>
					{:else}
						<div class="row">
							{#if step.answers.includes('confirm')}
								<button type="button" class="primary" data-act="step.confirm" disabled={busy !== null} onclick={() => onAnswer(step.step_id, 'confirm')}
									>Confirm</button
								>
							{/if}
							{#if step.answers.includes('performed')}
								<button type="button" class="primary" data-act="step.performed" disabled={busy !== null} onclick={() => onAnswer(step.step_id, 'performed')}
									>I did it</button
								>
							{/if}
							{#if step.answers.includes('reject')}
								<button type="button" disabled={busy !== null} onclick={() => (rejecting = step.step_id)}>Reject…</button>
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
							<button type="button" disabled={busy !== null} onclick={() => onAnswer(step.step_id, result.answer)}>Try again</button>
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
