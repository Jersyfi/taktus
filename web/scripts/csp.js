// After the build and after `relative.js`: the hashes the content security policy allows
// (ADR-0341).
//
// SvelteKit writes one inline script into the page, the bootstrap that starts the app.
// `relative.js` rewrites the addresses inside it, so its hash is taken only after that, from
// the page as it is served. A style attribute written whole — into the page, or into a template
// of the build's scripts, which the browser parses as HTML when a component is first drawn — is
// checked by the policy too, and is allowed by the hash of its value. A style a component
// computes is set through the style object, which the policy does not check.
//
// The hashes go to `build/csp.json`; the instance reads the file when it starts, computes the
// hashes from the build's files itself with the same expressions, and refuses a build whose two
// disagree. The build fails where the page holds no inline script at all: a change in how
// SvelteKit starts the app is noticed rather than shipped.
import { createHash } from 'node:crypto';
import { readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const page = 'build/index.html';
const out = 'build/csp.json';
const html = readFileSync(page, 'utf8');
const hash = (text) => `sha256-${createHash('sha256').update(text, 'utf8').digest('base64')}`;

// The same expressions as `src/taktus/adapters/driving/rest/csp.py`.
const inline = /<script(?![^>]*\bsrc\s*=)[^>]*>([\s\S]*?)<\/script\s*>/gi;
const staticStyle = /\bstyle="([^"{}]*)"/g;

const scripts = [...html.matchAll(inline)].map((m) => hash(m[1]));
if (scripts.length === 0) {
	console.error(`${page}: no inline script found; check how the page starts the app`);
	process.exit(1);
}
const built = readdirSync('build/_app', { recursive: true })
	.filter((f) => f.endsWith('.js'))
	.map((f) => readFileSync(join('build/_app', f), 'utf8'));
const styles = [...new Set([html, ...built].flatMap((t) => [...t.matchAll(staticStyle)].map((m) => hash(m[1]))))].sort();
writeFileSync(out, `${JSON.stringify({ 'script-src': scripts, 'style-src-attr': styles }, null, '\t')}\n`);
console.log(`${out}: ${scripts.length} inline script and ${styles.length} style attributes hashed for the content security policy`);
