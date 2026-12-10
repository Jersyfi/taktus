# NTC-0303 — A smoke lane crawls every route of the web app

**Mode entry:** M2.2
**Kind:** test-strategy
**Decided:** 2026-12-10
**Raised in:** the stage-0 pull request of the web-app concept of 2026-12-09 (row 0.11)

## 1. What was decided

A new lane of CI, `web-smoke`, opens every route of the web app in a real browser against a real
instance. The tests live under `tests/web/smoke/`; `make web-smoke` runs them.

The lane builds the image from the checkout and starts it with its database under a compose
project of its own. It seeds the instance as a person installs one: `taktusctl first start`, the
administrator's role granted `tenant.administer` on the command line, a second identity that
holds a role and no right, one process taken from the gallery, and one rehearsed run. It then
opens all 49 routes as both identities, at 1440 and at 390 pixels wide, with the content
security policy of ADR-0341 reporting. A route fails on an answer of 5xx to any request it
makes, an uncaught script error, a report of the policy, or a page that shows nothing. The lane
also clicks the account menu's pointer acts on the desktop and checks that the Ask page's form
lies above the phone's bottom bar.

The lane runs on a pull request that touches `web/`, `src/taktus/adapters/driving/rest/` or
`tests/web/`, on every push to `main`, and every night. `make test` leaves `tests/web/` out, as
it leaves the other gate directories out.

## 2. The evidence

- Until now no test opened the web app in a browser. The app's own tests (`web/src/**/*.test.ts`)
  render components in Node; the browser worker's tests drive a page of their own.
- The live walk of 2026-12-09 found, by hand, defects that a crawl catches: the account menu's
  buttons could not be clicked with a mouse (09a D1); on a phone the bottom bar covered the Ask
  page's text box and Send (09c D2). No gate had seen either.
- The lane needs no new dependency. The pinned browser driver of the `browser` extra
  (`playwright==1.65.1`, in `pyproject.toml`) and the Chromium `make browser` installs are the
  ones the browser worker's tests use already.
- The first full run on 2026-12-10 is in the pull request description, with its numbers: routes
  times identities times widths, the failures and the duration.

## 3. What was considered

- **A crawl in Node, with the browser test library of the web app's ecosystem.** Not taken: it
  adds a dependency to `web/package.json` (a decision of M1.3), and the Python driver and its
  Chromium are pinned and installed already.
- **The crawl inside `make gate-web`.** Not taken: that gate needs Node only and runs in about a
  minute; the crawl needs Docker and takes about twelve minutes. A lane of its own runs it where
  it is needed and keeps `make check` fast.
- **A crawl against an instance started in the test process, without the image.** Not taken: the
  image is what is shipped. It builds the web app and serves it with the policy as an operator's
  instance does, and a defect between the two is found only there.

## 4. Which entry permits it

M2.2: "A change of test strategy and what the tests now cover." This is a new lane of tests and
what it covers; it weakens no gate, adds no dependency and changes nothing the software does.
