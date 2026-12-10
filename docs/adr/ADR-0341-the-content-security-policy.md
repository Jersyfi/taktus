# ADR-0341 — The content security policy

**Status:** accepted · stage 0 of the web-app concept of 2026-12-09 · UC-13.7, principle 12

## Context

The web app is a static build that the `api` role serves at `{prefix}/app/` (ADR-0063). Until
now its page carried no content security policy. A content security policy is a header that
tells the browser which sources a page may load scripts, styles, frames and form targets from.
Without one, a script that reaches the page by any path runs with the reader's session.

The page holds one inline script: SvelteKit's bootstrap, which starts the app. `web/scripts/
relative.js` rewrites the addresses inside it after the build (ADR-0063), so a hash of the
script taken before that step does not match the page that is served.

The concept of 2026-12-09 plans to enforce a policy from its stage 1b, once the new frame is in
place. Before that, it asked how Svelte 5 applies the components' computed style attributes —
`Graph.svelte`, `StreamsView.svelte`, `Glyph.svelte` and six more — under `style-src 'self'`,
because a policy that would refuse them cannot be enforced without rewriting those components.

## Decision

### 1. The page carries a policy in report-only mode

Every file of the build is served with `Content-Security-Policy-Report-Only`:

```
default-src 'self'; script-src 'self' '<bootstrap hash>'; style-src 'self';
style-src-attr 'unsafe-hashes' '<hash>' …; form-action 'self'; object-src 'none';
base-uri 'none'; frame-ancestors 'none'; report-uri {prefix}/csp-report
```

and with `Referrer-Policy: no-referrer`. In report-only mode the browser refuses nothing. It
sends a report of what an enforced policy would have refused. Nothing a person sees changes.

### 2. The hashes are computed after the page is final, and checked at the start

`web/scripts/csp.js` runs after `relative.js`. It hashes the text of every inline script of the
page, and the value of every style attribute the build writes whole — into the page, or into a
template of the build's scripts. It writes them to `build/csp.json`. The build fails where the
page holds no inline script, so that a change in how SvelteKit starts the app is noticed.

When the instance mounts the web app, it computes the same hashes from the build's files with
the same expressions (`rest/csp.py`). Where `csp.json` disagrees, the instance refuses to start
and says to build the web app again. Where the file is absent, the instance uses its own.

### 3. The reports are counted by kind

`POST {prefix}/csp-report` accepts both report formats browsers send. It counts each report by
its directive and by where the refused resource came from — `inline`, a scheme, or a scheme and
host, never a path. It logs a kind the first time it is met. It keeps no page address, no
report text and nothing of the reader. It needs no session, because a browser sends a report
without one.

### 4. What was measured: how Svelte 5 applies style attributes

Measured on 2026-12-10 with the Chromium of the pinned browser driver (Playwright 1.65.1),
Svelte 5.57.2 and SvelteKit 3.0.1, first against the static build and then by the smoke crawl
(NTC-0303) against an instance built from the checkout, with `style-src 'self'` and no
`style-src-attr`:

- **A computed style attribute is not reported.** Svelte compiles `style="width: {w}px"` and
  `style:width={w}` into a call that assigns the element's style object (`element.style.cssText`
  in the runtime's `set_style`, or `setProperty`). A policy checks style attributes only where
  the HTML parser or `setAttribute` writes them, not the style object. On a run's page the crawl
  found six elements with a computed style — `Graph`'s `div.flow` and two `div.step`, and three
  of `Glyph`'s `g.body` — and on the run's step and origin pages six and five; `StructureView`'s
  `--depth` on the structure page and `Skeleton`'s widths while a page reads. With the two
  hashes of the next point removed from the policy, every one of the 49 routes reported exactly
  those two and nothing else. `StreamsView` drew nothing, because the seed holds no value
  stream; its attributes are compiled the same way.
- **A style attribute written whole is reported, twice on every page.** The page's own
  `<div style="display: contents">` from `app.html`, parsed by the HTML parser; and the style of
  SvelteKit's route announcer, written whole into a template that Svelte parses through
  `innerHTML` when the root component is first drawn. Both are reported as `style-src-attr`.

So the policy allows exactly those values by their hashes with `'unsafe-hashes'`, a keyword that
lets a hash allow an attribute. Every other style attribute written whole would be reported.
The computed attributes need no change before the policy is enforced.

### 5. Enforcement follows

The policy is enforced from stage 1b of the concept, in its own decision, when the smoke lane
has shown no report on any route for the new frame. An act of the class `person` — one a person
confirms with their own key or passkey — then needs the app on an origin of its own (the concept,
part 05).

## Alternatives

- **Enforce the policy now.** It would refuse nothing that was measured, but an unmeasured path
  — a page not crawled, a browser of another engine — would break for a person. Report-only
  first, then enforced, is the order the concept set.
- **A hash taken by SvelteKit's own policy support.** SvelteKit can write the policy into a
  `<meta>` tag with the bootstrap's hash. That hash is taken before `relative.js`, so it would
  not match the page served, and a `<meta>` policy cannot be report-only.
- **Move the page's style attribute into the style sheet.** It would remove one of the two
  hashes. The announcer's would remain, since its template is SvelteKit's. One mechanism for
  both keeps the build unchanged in what it shows.
- **`'unsafe-inline'` for style attributes.** It allows any style attribute, including one an
  injection writes. A hash allows only the value the build wrote.

## Consequences

- The smoke crawl fails on any report of the policy (NTC-0303), so a change that writes a new
  style attribute whole, or a second inline script, is seen before it merges.
- A build and its policy cannot drift apart: the instance refuses a build whose recorded hashes
  disagree with its files.
- An operator sees a kind of report in the log once, and its count in the instance's memory.

## Where this promise ends

Report-only mode protects nothing: it reports. Until the policy is enforced a script that
reaches the page still runs. Browsers ignore `frame-ancestors` in a report-only policy, so
framing is neither refused nor reported until enforcement. The measurement covers the routes the
smoke crawl opens with the data its seed creates; a component that only draws with other data,
such as `StreamsView`, is covered once a crawl draws it. The style object a script assigns is outside any content
security policy, by the standard, and stays so when enforced. The counts live in one process's
memory and are lost when it restarts; they are a signal for the operator, not a record. A
shared-origin deployment — the app on the same origin as another application — is not made safe
by this policy, and acts of the class `person` need an origin of their own.
