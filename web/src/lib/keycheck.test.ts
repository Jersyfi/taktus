import { describe, expect, it } from 'vitest';
import { keyCheckOf, wrongKey } from './keycheck';

const check = {
	id: 'chk_1',
	operation: 'subject.carry-out',
	readback: 'Carry out erasure request dsr_1: 1 run and 2 objects are erased. This cannot be undone.',
	expires_at: '2026-12-10T10:05:00+00:00',
	says: 'This asks for your account key again until your organisation turns on a stronger check.'
};

describe('the account key asked again', () => {
	it('reads the check from a 428 and from nothing else', () => {
		expect(keyCheckOf({ status: 428, title: 'Precondition required', detail: '', check } as never)).toEqual(check);
		expect(keyCheckOf({ status: 409, title: 'Conflict', detail: '', check } as never)).toBeNull();
		expect(keyCheckOf({ status: 428, title: 'Precondition required', detail: '' })).toBeNull();
	});

	it('tells a wrong key from another refusal', () => {
		expect(wrongKey({ status: 403, title: 'Forbidden', detail: '', reason: 'wrong_key' } as never)).toBe(true);
		expect(wrongKey({ status: 403, title: 'Forbidden', detail: 'needs tenant.administer' })).toBe(false);
		expect(wrongKey({ status: 409, title: 'Conflict', detail: '', reason: 'closed' } as never)).toBe(false);
	});
});
