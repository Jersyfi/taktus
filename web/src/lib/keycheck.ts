// The account key asked for again before one act (ADR-0342 §2): carrying out a data-protection
// request, and commissioning a plan that carries an administrative act. The act's first call is
// answered `428` with a check that reads the act back; the page asks for the key in a sheet and
// calls the act again with the check and the key. One key entry settles one act, for five minutes.

import type { Problem } from './types';

/** A key check as the surface answers it with `428`. */
export interface KeyCheck {
	id: string;
	operation: string;
	readback: string;
	expires_at: string;
	says: string;
}

/** The check a refusal asks for, or null where the refusal is no key check. */
export function keyCheckOf(problem: Problem): KeyCheck | null {
	const check = (problem as Problem & { check?: KeyCheck }).check;
	return problem.status === 428 && check ? check : null;
}

/** Whether a refusal is a wrong key: the sheet stays open, with the field emptied. */
export function wrongKey(problem: Problem): boolean {
	return problem.status === 403 && (problem as Problem & { reason?: string }).reason === 'wrong_key';
}
