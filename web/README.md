# The web app

What a person sees of Taktus at work: the live representations of UC-6.10, drawn from the
records as they are now and moving when the work moves (ADR-0063).

## What it draws today

- **Today** — where the web app starts (ADR-0322 §4): the pulse card, with how many items wait
  for the reader first, the overview's sentence, the live state and the Takt of the last 60
  minutes drawn from recorded changes; a glance strip of counts; the waits, at most five, all of
  them on `#/waits`; what runs now; the last ten changes; and the processes drawn as one body.
- **The frame** (ADR-0321, ADR-0323) — five bands with a fold each, tabs for the pages of one
  question, a trail of links to where the reader stands, a bottom bar on a phone and an account
  menu with the theme, *Reduce motion*, *Picture or text* and *Sign out*. It holds one stream of
  the tenant's changes: the mark beats on it on every page, and every live page reads its level
  at once and again when a change concerns it.
- **Picture first, text on a switch** (ADR-0322) — every drawing's text equivalent stays in the
  page for a screen reader and replaces the drawing on the switch.
- **The overview** — `#/processes`: the areas the reader may look into (today the tenant), the
  processes in each, how many of their runs work and wait right now, and the steps running now,
  each leading down to its process or run (ADR-0067). `#/runs` lists the runs, newest first, a
  page at a time, narrowed by state and process.
- **The process level** — the steps of a process version as a graph, each with how it works and
  the runs it is running in right now, with the autonomy statement: the level the process runs
  at, and why. It lists the version's runs and every registered version (ADR-0064).
- **The run level** — where one run stands: each step with its method kind, exactness class and
  state, what a waiting step waits on, what each step used and what the run consumed so far,
  and all of it as text on a switch. It reads the level again on every change of the run, without
  a reload.

- **The origin of a result** — the path from a step's result back through the steps and sources
  that produced it, from the provenance records, across runs; read once, since a record never
  changes (ADR-0068).

The run level also draws the decision requests a step raised, and links each result to its
origin.

- **A running step taken over** (UC-4.19, ADR-0128) — on the run level, a running worker step
  offers "take over", read back before it is asked. Once the runner served it, the page shows
  the state the step reached — goal, acceptance criteria, inputs, the worker's checkpoint and
  what it produced — and the lease's end, with how much of it has passed. The result is read
  back, as JSON or as the text written, before it is handed back. A take-over that lapsed, or an
  ask the runner refused because the step ended first, is said as such. No person is named.

- **What governs the work** (ADR-0122, DEC-0218) — the needs among the reports to the owner;
  each process's level, why it is there, and its correction rates per process and action; the
  instance's findings with their classification and their review, read back before it acts; and
  the tenants, for the holder of the administration key. What waits for the reader of it is among
  Today's waits; the lines that wait for nothing stand at the foot of Today.
- **What acts, what depends on it, and how a process really runs** (ADR-0147) — every
  adapter that acts for the tenant, those that need attention first, with a stop the person
  confirms once and the AI inventory as a file marked not legally reviewed; what breaks and
  what degrades if one goes, where a wrong result went, and where data goes; and a process's
  variants against its designed path, its waiting by cause and the proposals a person decides.
  A human step shows the role that performs it (ADR-0146).
- **A report to the owner** — the page every link a channel carries to a report opens: what is
  needed, the steps, what stands still, by when, and how to answer. The reader answers there as
  in the channel; the reading comes back, and nothing is filed before the reader confirms it.
  Today lists the open reports among its waits, each leading to its page (DEC-0218, ADR-0120).
- **What keeps the operation running** — the incidents, the alerts, the backup and the signals
  with the newest daily report, each a tab of *Operation*; Today counts the open incidents and the
  alerts in effect and says the operation's own sentence (ADR-0121, ADR-0322). Each page is read
  once on opening.

- **Where a process spends** (#449, ADR-0148) — a run step by step: money at its own price
  table and tokens split by price kind, each charted on one axis from zero, with turns, what a
  compression saved and Takte; another run of the same task beside it, on one shared axis, with
  whether each step produced the same result; a process over 7, 30 or 90 days. The run and the
  process pages link there. What could not be priced is said, never drawn as nothing.
- **Model trials** (#448, ADR-0149) — the trials offered now, each startable with the
  candidates it names, a trial started by hand, and each trial's report: per candidate the
  cases passed, money, tokens and wall time charted, and each case's results side by side. The
  report is read again while its runs have not settled. Starting a trial binds no model. An
  offer is declined in place, and a trial started by hand takes cases a person names, each a
  process and the inputs of one run.
- **The introduction in stages** (ADR-0137, ADR-0191) — `#/introduction`, for the plan's
  responsible role: each stage with its condition, the figures the rule read, its processes with
  their versions, levels, runs, missed runs and incidents, what its opening lacks, and the open
  action where nothing is lacking, asked back before it is sent.

- **Planning, the coach, the structure and the administration** (ADR-0279) — `#/plans`, the
  guided start and the plan dialogue: it asks what the person wants to automate, one question at
  a time with its term explained, or every field at once in the expert mode, shows every setting
  with its value and why, and commissions a version as an act of its own; the mode is chosen for
  the visit and stored nowhere. `#/coach`, the reader's own hints and settings. `#/structure`, the tree in the
  organisation's levels with what each unit holds, the reader's projects and their session in
  one, every statement with its source. `#/administration`, every administrative act of the
  tenant, each form marked with the act's name the inventory gives it.

## How it is built

- SvelteKit and TypeScript, built to static files (`npm run build` writes `build/`).
- The route is read from the address after `#`, and every reference in the build is relative, so
  that one build works under whatever path prefix an instance is served under.
  `scripts/relative.js` makes the page's own references relative after the build and fails the
  build if it finds none to rewrite.
- `scripts/csp.js` runs after it: it hashes the page's inline script, the bootstrap, and every
  style attribute the build writes whole, into `build/csp.json`. The instance serves the page with
  a content security policy in report-only mode built from those hashes, and refuses at its start
  a build whose file and files disagree (ADR-0341). A style a component computes is set through
  the style object, which the policy does not check; a style attribute written whole is allowed
  by its hash only.
- The image builds it in a stage of its own and carries only `build/`. The `api` role serves it at
  `{prefix}/app/`; the surface it reads is the directory above.
- It draws what a level hands it: every glyph comes from `reporting` with motion and without, and
  the app picks one by the reader's setting — the button *Stop motion*, or the system's reduced
  motion from the first moment. It chooses no glyph token of its own (ADR-0059). Every
  distinction is carried by form; a family's hue only repeats it (M1.20, DEC-0185).
- **The design system** (ADR-0177) is the owner's, shared with his other applications:
  `design/tokens.json` is its foundations, copied unchanged from a named commit, and
  `design/taktus.tokens.json` is Taktus's own layer — the families of methods and the chart
  series — every value a reference to a primitive. `scripts/tokens.js` writes
  `src/lib/generated/tokens.css` before every `npm` script; it is never stored. Pages bind to the
  semantic tokens only (`--bg-canvas`, `--text-primary`, `--family-reproducible`, …); a colour
  literal in a page's style fails `design.test.ts`, which also measures every text and mark for
  contrast in both modes. The reader picks *System*, *Light* or *Dark* in the bar; the choice is
  the device's.
- **The frame** (ADR-0178, ADR-0321): a skip link, the bar, and one list of destinations in five
  bands — *For you*, *Work*, *Steer*, *Depends on*, *Keep running* — pinned from 905 px, a drawer
  below it and a sheet behind a bottom bar below 600 px. A destination whose page holds something
  waiting for the reader carries a mark, read from the surface's own lines. Today puts what waits
  for the reader before what runs (NTC-0290).
- **Loading, empty and failed** (ADR-0322 §5): `Skeleton`, `EmptyState` and `ErrorState`. A
  failed read is said as a failure with *Read again*, never as empty.
- The reader signs in with an account key once per browser (ADR-0119). The app sends it in
  `Authorization: Bearer` to `POST {prefix}/session`, once, and forgets it. The instance answers
  with a session cookie the page cannot read, which the browser sends with every request, in
  every tab, until it expires or the reader signs out. The key is never stored and never put in
  an address.

| Path | What it is |
|---|---|
| `design/`, `scripts/tokens.js`, `src/app.css` | the design system's tokens, the stylesheet written from them, and what every page shares (ADR-0177) |
| `src/lib/navigation.ts`, `frame.svelte.ts`, `pulse.ts`, `theme.svelte.ts`, `Icon.svelte`, `Mark.svelte` | the one list of destinations, its folds, tabs, trail and bottom bar, and its marks; the frame's one stream of the tenant; the theme the device keeps; the frame's icons and the mark (ADR-0178, ADR-0321, ADR-0323) |
| `src/lib/today.ts`, `todayData.ts`, `shared.ts` | Today's words and tiles; what Today and the frame read in one request, `GET /levels/today` (ADR-0318); a read the frame and a page share |
| `src/lib/takt.ts`, `TaktStrip.svelte`, `changes.ts` | the last 60 minutes from recorded changes, one mark per minute, and a change as one line |
| `src/lib/display.svelte.ts`, `DisplaySwitch.svelte`, `TextEquivalent.svelte` | picture or text: the default the device keeps, the switch per page, and the text equivalent that stays in the page (ADR-0322) |
| `src/lib/Skeleton.svelte`, `EmptyState.svelte`, `ErrorState.svelte` | a read under way, a read that found nothing, a read that failed |
| `src/lib/runs.ts`, `#/runs`, `#/processes`, `#/waits` | the list of runs, a page at a time; every process; everything that waits for the reader |
| `src/lib/types.ts` | the shapes the surface answers: a run level, a snapshot, a change |
| `src/lib/api.ts` | the surface's address, and a read or a write as the signed-in reader |
| `src/lib/stream.ts` | the stream of changes, read with `fetch`, resumed from its last position |
| `src/lib/live.ts` | a level read at once, and again when a change on the frame's stream concerns it |
| `src/lib/cells.ts`, `Glyph.svelte` | a glyph's tokens turned into a cell — membrane, nucleus, rings, cytoplasm, badge — each token kept on it as an attribute; a family's hue on top (M1.20) |
| `src/lib/Graph.svelte` | steps as a graph, placed by their dependencies |
| `src/lib/RunView.svelte` | the run level, and its text equivalent |
| `src/lib/takeover.ts`, `TakeoverPanel.svelte` | a running step taken over: the steps that offer it, where an ask stands, the state, the lease, the result read back before it is handed back (ADR-0128); the reader's own ask is held while the page is open, and stored nowhere |
| `src/lib/introduction.ts`, `IntroductionView.svelte` | a tenant's introduction in stages: their shapes, the open action's rule, the lines in words |
| `static/fonts/` | IBM Plex Sans, Sans Condensed and Mono in Latin subsets and `plex.css`, served with the app; licence `OFL.txt` (ADR-0177) |
| `src/lib/StagesPage.svelte` | the stages of a run for a participant, `#/stages/<run>`: done, current, ahead, the role a stage waits for, live from the run's stream, with a link to the run level (UC-6.15) |
| `src/lib/OverviewView.svelte` | the overview, and its text equivalent |
| `src/lib/OriginView.svelte` | the origin of a result, and its text equivalent |
| `src/lib/ProcessView.svelte` | the process level, its autonomy statement, its runs and versions, and its text equivalent |
| `src/lib/links.ts` | where each level lives in the web app |
| `src/lib/spend.ts`, `StepBars.svelte` | the spend per step and the model trials: their shapes, links, sentences and the bars of their charts — one measure per axis from zero, a legend for two series and for the price kinds |
| `src/lib/SpendView.svelte`, `ComparisonView.svelte`, `ProcessSpendView.svelte` | a run's spend, two runs side by side, a process over a window |
| `src/lib/TrialsView.svelte`, `TrialView.svelte` | the trials and the offers, and one trial's report |
| `src/lib/motion.svelte.ts` | whether motion is allowed |
| `src/lib/session.ts`, `SignInForm.svelte` | signing in with the key, once, and signing out |
| `src/lib/generated/fixtures.json` | written by `make generate`, never by hand: what the tests draw |
| `src/routes/` | the pages: the overview at `#/`, `#/runs/<id>`, `#/processes/<id>` with an optional `/<version>`, `#/origins/<run>/<step>`, and `#/requests` with an optional `/<id>`: the decision requests addressed to the reader, answered and confirmed there (ADR-0063 §4), and `#/changes/<process>`, where a process is changed in dialogue and rolled back (ADR-0091 §6) |
| `src/lib/RequestView.svelte` | one decision request: what happened, the options with the recommended one, what is blocked, by when; an answer by option or in the reader's words, and the reading confirmed before anything takes effect |
| `src/lib/ChangeView.svelte` | a process changed in dialogue: the request in words, each open proposal as its difference in words, its rehearsal with the result read from the rehearsal's run (offered when there is none, shown as a rehearsal in which nothing left the system), commissioning offered once that run has finished, and discarding, and a rollback for every earlier version |
| `src/lib/governance.ts`, `GovernanceLines.svelte` | the shapes of what governs the work, its reads and answers, Today's line per kind, and the administration key for the tab's session (ADR-0122) |
| `src/lib/NeedsView.svelte`, `#/needs` | the needs among `GET /owner/reports`: what is needed, the steps, what stands still, by when, the state and the answer filed; each need leads to its report's page, where it is answered (ADR-0120) |
| `src/lib/AutonomyView.svelte`, `#/autonomy` | `GET /autonomy`: each process's level in force, the stated one and why, the incident that lowered it, and each unit's rates over 7 and 28 days against the tenant's limit |
| `src/lib/FindingsView.svelte`, `#/findings` | `GET /findings`: each lack with its classification and the text it would leave in; at the level `review`, send, not now or local for us, read back and confirmed |
| `src/lib/acting.ts`, `Reading.svelte` | the shapes `GET /register`, `/register/inventory`, `/dependencies/…` and `/processes/{id}/variants` answer, the stop sent as the reader, the words the pages say, and one read drawn when it answers (ADR-0147) |
| `src/lib/RegisterView.svelte`, `#/register` | every adapter as a card: a ladder of the levels it acts at, its exactness, its removal verdict, where it processes, what it used, why it needs attention, and its stop, asked and confirmed once |
| `src/lib/DependenciesView.svelte`, `#/dependencies`, `#/dependencies/remove/<adapter>`, `#/dependencies/wrong/<run>/<step>` | what breaks and what only degrades without an adapter, where a wrong result went with what left the system, and where data goes against the residency rule |
| `src/lib/VariantsView.svelte`, `#/variants/<process>` | a process's variants as bars of their share with their deviations marked, the waiting by step and cause, a role's waiting where two hold it, and the proposals |
| `src/lib/TenantsView.svelte`, `#/tenants` | the tenants under the administration key: listed, created and renamed, each said back first |
| `src/lib/reports.ts`, `ReportPage.svelte`, `#/reports/<id>` | a report to the owner: its view as `GET /owner/reports/{id}` sends it, the answers it offers, an answer sent to `POST …/answer` and the reading confirmed at `…/confirm` (ADR-0120) |
| `src/lib/YoursView.svelte`, `#/me` | the reader's own page: how long runs waited on their own decisions, each with its time, their median, and beside it their role and department only aggregated — `GET /decisions/response-times`, computed for its reader alone (ADR-0015) |
| `src/lib/operation.ts`, `OperationPage.svelte` | what keeps the operation running (ADR-0121): the shapes `GET /operation`, `/incidents`, `/alerts`, `/backup`, `/signals` and `/signals/daily-report` answer, where each page lives, the sentence each opens with, and their common frame |
| `src/lib/IncidentsView.svelte`, `#/incidents` | the incidents, open ones first: what was expected, what happened since, the process version and every run each names (ADR-0107) |
| `src/lib/AlertsView.svelte`, `#/alerts` | the alerts in effect first, what became of each report, and the runs, steps and process versions each is about (ADR-0106) |
| `src/lib/BackupView.svelte`, `#/backup` | the backup's last success, its newest failure and by when the next success is due (ADR-0106) |
| `src/lib/SignalsView.svelte`, `#/signals` | every signal judged against its corridor, red first, each with the run that measured it and its case, and the newest daily report (ADR-0109) |

## Working on it

```sh
make gate-web          # packages from the lock file, types, tests, build — what CI runs
cd web && npm run dev  # a development server; point it at a running instance's surface
```

The tests are `src/**/*.test.ts`. They render the drawing and read back every token it drew
against the glyphs `reporting` drew (`tests/README.md`).
