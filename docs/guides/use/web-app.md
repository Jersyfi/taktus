The web app is where you see what Taktus does and act on it in a browser.

## Signing in

The people who administer Taktus give you two things: the web app's address and your **account
key**. An account key is a secret that begins with `tka_`. Keep it like a password. Open the
address, paste the key and choose *Sign in*. The sign-in lasts twelve hours in every tab, or
until you choose *Sign out*.

## The pages

The menu lists every page in four groups. Every reader sees every page. Each page says what you
may read on it.

| Group | Page | What it shows |
|---|---|---|
| Now | *Today* | what waits for you, what runs, and what keeps the operation running; from here you open each process and each run |
| | *Decisions* | the decision requests addressed to you, and your answers |
| | *Needs* | what is needed from the owner of the organisation; for the owner and the people the owner named |
| | *Yours* | your own page: what Taktus took off you, and how long you take to decide |
| | *Coach* | hints about requests you make again and again |
| | *Proposed* | processes Taktus proposes to you, to accept or decline |
| Start work | *Ask for* | what you may ask Taktus for, and a button that starts it |
| | *Plan* | a plan worked out with Taktus before anything runs |
| | *Gallery* | ready-made first processes |
| | *Streams* | the organisation seen as value streams |
| | *Discoveries* | processes nobody has written down yet |
| Steer | *Figures* | the figures you may read |
| | *Value* | proposals, what depends on Taktus, and what could still be handed to it |
| | *Reports* | the reports for your role |
| | *Levels* | how much each process may do on its own, and how often its work was corrected |
| | *Introduction* | the stages in which Taktus is introduced, each opened by a person |
| | *Findings* | what Taktus lacked while it worked |
| | *Trials* | language models tried on the same cases |
| | *What acts* | everything that acts for the organisation, with a stop for each |
| | *Dependencies* | where data goes |
| | *Data protection* | requests of people whose data Taktus processed |
| | *Structure* | the organisation's units, your projects and their sessions |
| Keep running | *Incidents* | runs that failed or did not happen |
| | *Alerts* | what needs a person's action; for the owner and the people the owner named |
| | *Backup* | whether the backups ran; for the owner and the people the owner named |
| | *Signals* | measured values against their expected range |
| | *Administration* | identities, rights and units; for the people who administer Taktus |
| | *Tenants* | the organisations on this installation; for its administrator |

## A step that waits for you

At autonomy level 2 a run waits for a person to confirm each step before it starts. At level 1
Taktus does not execute an act; a person performs it and reports it performed. A step that waits
for you is listed on *Today* under *Waits for you*. *Waits* says how many steps wait for you and
links the list of every run that waits for a person. A step's link opens the run's page, where
the step stands under *Waits for you* with its controls:

- *Confirm* starts the step.
- *I did it* reports that you performed the step by hand.
- *Reject…* asks once more, then stops the step: nothing of it runs, and the whole run halts.
  The web app cannot resume a halted run yet. For now an operator resumes it on the command
  line: `taktusctl run --resume <run>`.

The page says the answer beside the control. If the answer did not reach Taktus, the page says
so and offers *Try again*.

A step waits for one person or one role. A step that names a role waits for the people of that
role. A step that names none waits for the person on whose behalf the run acts. Only they see
the controls. The right to pause and cancel runs does not add them. The command line confirms
the same steps: `taktusctl submit --resume <run> --approve <step>`.
