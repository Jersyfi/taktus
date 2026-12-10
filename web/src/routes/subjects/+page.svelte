<!--
	Data-protection requests (ADR-0176, UC-11.2): `GET` and `POST /subjects/requests`, one request
	with `GET /subjects/requests/{id}`, and its confirmation and withdrawal. Carrying a request out
	asks for the account key again in a sheet (ADR-0342 §2); an export is fetched once with
	`POST /subjects/requests/{id}/export` right after the request was carried out, and offered as
	a file to save while the page is open (`EXPORT_NOTE`). The page reads the list again
	after every act.
-->
<script lang="ts">
	import KeySheet from '../../lib/KeySheet.svelte';
	import { keyCheckOf, wrongKey, type KeyCheck } from '../../lib/keycheck';
	import Skeleton from '../../lib/Skeleton.svelte';
	import Unavailable from '../../lib/Unavailable.svelte';
	import { read, send, surface, type Answer } from '../../lib/api';
	import SignInForm from '../../lib/SignInForm.svelte';
	import SubjectsView from '../../lib/SubjectsView.svelte';
	import { subjectsPath, type RequestKind, type RequestLine, type SubjectRequest } from '../../lib/subjects';

	let signedIn = $state(true);
	let requests: RequestLine[] | null = $state(null);
	let open: SubjectRequest | null = $state(null);
	let problem: string | null = $state(null);
	let message: string | null = $state(null);
	let busy = $state(false);
	type Carried = SubjectRequest & { download?: { id: string } };
	let asking: { request: string; check: KeyCheck } | null = $state(null);
	let keyMessage: string | null = $state(null);

	async function load() {
		const answer = await read<{ requests: RequestLine[] }>(surface(location.href), subjectsPath);
		if (answer.ok) requests = answer.body.requests;
		else if (answer.problem.status === 401) signedIn = false;
		else problem = answer.problem.detail || answer.problem.title;
	}

	$effect(() => {
		if (signedIn) void load();
	});

	async function act(path: string, body: unknown) {
		busy = true;
		message = null;
		const answer = await send<SubjectRequest>(surface(location.href), path, body);
		busy = false;
		if (answer.ok) open = answer.body;
		else if (answer.problem.status === 401) signedIn = false;
		else message = answer.problem.detail || answer.problem.title;
		await load();
	}

	function confirmPath(id: string): string {
		return `${subjectsPath}/${encodeURIComponent(id)}/confirm`;
	}

	async function carryOut(id: string) {
		busy = true;
		message = null;
		const answer = await send<Carried>(surface(location.href), confirmPath(id), { identity_checked: true });
		busy = false;
		const check = answer.ok ? null : keyCheckOf(answer.problem);
		if (check) {
			asking = { request: id, check };
			keyMessage = null;
		} else await settled(answer);
	}

	async function withKey(key: string) {
		if (!asking) return;
		busy = true;
		const answer = await send<Carried>(
			surface(location.href),
			confirmPath(asking.request),
			{ identity_checked: true, check: asking.check.id, key }
		);
		busy = false;
		if (!answer.ok && wrongKey(answer.problem)) {
			keyMessage = answer.problem.detail;
			return;
		}
		asking = null;
		await settled(answer);
	}

	async function settled(answer: Answer<Carried>) {
		if (!answer.ok) {
			if (answer.problem.status === 401) signedIn = false;
			else message = answer.problem.detail || answer.problem.title;
			return load();
		}
		let done: SubjectRequest = answer.body;
		const download = answer.body.download;
		if (download) {
			// Fetched once, now, and offered as a file; Taktus keeps no copy.
			const path = `${subjectsPath}/${encodeURIComponent(done.id)}/export`;
			const fetched = await send<unknown>(surface(location.href), path, { download: download.id });
			if (fetched.ok) done = { ...done, export: fetched.body };
			else message = fetched.problem.detail || fetched.problem.title;
		}
		open = done;
		await load();
	}

	async function show(id: string) {
		const answer = await read<SubjectRequest>(surface(location.href), `${subjectsPath}/${encodeURIComponent(id)}`);
		if (answer.ok) open = answer.body;
		else message = answer.problem.detail || answer.problem.title;
	}
</script>

{#if !signedIn}
	<SignInForm onSignedIn={() => (signedIn = true)} />
{:else if requests}
	<SubjectsView
		{requests}
		{open}
		{message}
		{busy}
		onPrepare={(kind: RequestKind, subject: string) => act(subjectsPath, { kind, subject })}
		onOpen={show}
		onConfirm={(id: string) => carryOut(id)}
		onWithdraw={(id: string) => act(`${subjectsPath}/${encodeURIComponent(id)}/withdraw`, {})}
	/>
	{#if asking}
		<KeySheet
			check={asking.check}
			{busy}
			message={keyMessage}
			onKey={(key: string) => void withKey(key)}
			onCancel={() => (asking = null)}
		/>
	{/if}
{:else if problem}
	<Unavailable eyebrow="Data protection" {problem} />
{:else}
	<Skeleton label="Reading the data-protection requests…" />
{/if}

