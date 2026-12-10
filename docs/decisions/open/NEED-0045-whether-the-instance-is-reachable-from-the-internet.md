# NEED-0045 — Whether the instance is reachable from the internet

**Kind:** information
**Raised in:** [#718](https://github.com/Jersyfi/taktus/pull/718), which records the owner's answers of 2026-12-10 on the web-app concept
**Issue:** [#717](https://github.com/Jersyfi/taktus/issues/717)
**Needed by:** 2027-01-15
**Foreseeable since:** DEC-0253, where the owner chose OAuth for hosted assistants, and the web-app study of 2026-12-09 (DEC-0250)

## 1. What is needed

Information only the owner has: whether the web app of the installed instance answers from the
internet over HTTPS. If it does, also a staging instance: a second installation, separate from
the one Taktus runs on, with its own HTTPS address, on which the sign-in of a hosted assistant
can be proven.

## 2. Why

Three things of the reworked web app work only if the instance answers from the internet:

- a hosted assistant signing in by OAuth (DEC-0253, stage 5): the assistant's provider calls the
  instance's sign-in from outside;
- web push to a phone (stage 2): the browser's push service delivers to the phone, and the link
  in it opens the web app;
- the phone opening the web app outside the organisation's network.

The OAuth sign-in is proven against a real provider only on an instance that is not the one
Taktus runs on, so that a failed proof never touches the operating instance.

## 3. By when

**2027-01-15**, before stage 2 starts. Without an answer, stage 2 builds web push but offers it
nowhere, stage 5 builds OAuth and proves it against a local stand-in only, and the web app
says that a hosted assistant cannot connect.

## 4. How to provide it

**Step 1 — reachable or not.** Check whether the installed instance's web app opens from a
device outside your network, such as a phone with Wi-Fi switched off, over HTTPS. Write in the
issue: **"NEED-0045: reachable"** or **"NEED-0045: not reachable"**. Do not write the address.

**Step 2 — only if reachable: the staging instance.** Write in the issue: **"NEED-0045: staging
may be installed"**. The session then writes in the issue the steps that install a second,
separate instance with its own HTTPS address on your platform, for you to run. Its address goes
into the private deployment note, not into the issue.

## 5. What it must never be

- **Never the address or a host name** in an issue, a chat or this repository: they name your
  platform and stay in the private deployment note.
- **Never the operating instance** as the staging instance.
- **Never a credential** in the issue; the staging instance's secrets are created on the
  platform as the install steps say.

## 6. What happens next

The next session records the answer. If reachable, web push and OAuth are offered from their
stages, and the OAuth proof runs on the staging instance. If not reachable, both stay off and the
web app says why.

## 7. How to confirm

For step 1, the web app's sign-in page opened from outside the network. For step 2, the staging
instance's sign-in page opens over HTTPS at its own address, and the operating instance is
unchanged.
