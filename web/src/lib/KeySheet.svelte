<!--
	The account key asked again for one act (ADR-0342 §2): the act read back, one field for the
	key, Confirm and Cancel, and the line that says this is the interim check. A wrong key keeps
	the sheet open with the field emptied; the key is sent once and kept nowhere.
-->
<script lang="ts">
	import type { KeyCheck } from './keycheck';

	let {
		check,
		busy = false,
		message = null,
		onKey,
		onCancel
	}: {
		check: KeyCheck;
		busy?: boolean;
		message?: string | null;
		onKey: (key: string) => void;
		onCancel: () => void;
	} = $props();

	let key = $state('');
</script>

<section class="keysheet" aria-labelledby="keysheet-title">
<form
	onsubmit={(e) => {
		e.preventDefault();
		const given = key;
		key = '';
		if (given) onKey(given);
	}}
>
	<h2 id="keysheet-title">Confirm with your account key</h2>
	<p class="reading">{check.readback}</p>
	<label>Your account key <input type="password" autocomplete="current-password" bind:value={key} /></label>
	{#if message}<p class="message" role="status">{message}</p>{/if}
	<button type="submit" class="primary" disabled={busy || !key}>Confirm</button>
	<button type="button" disabled={busy} onclick={onCancel}>Cancel</button>
	<p class="muted">{check.says}</p>
</form>
</section>

<style>
	.keysheet {
		margin-top: 1.25rem;
		max-width: 46rem;
		padding: 1rem;
		border: 1px solid var(--border-subtle);
		border-radius: var(--r-lg);
	}
	label {
		display: flex;
		flex-direction: column;
		gap: 0.25rem;
		font-size: var(--fs-100);
		margin: 0.5rem 0;
	}
	input {
		font: inherit;
		padding: 0.4rem 0.6rem;
		border: 1px solid var(--border-subtle);
		border-radius: var(--r-md);
		background: var(--bg-canvas);
		color: var(--text-primary);
	}
	.muted {
		color: var(--text-secondary);
		font-size: var(--fs-100);
	}
</style>
