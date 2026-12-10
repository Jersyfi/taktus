# NEED-0044 — The chat app shown online, and able to write to a person directly

**Kind:** action
**Raised in:** [#718](https://github.com/Jersyfi/taktus/pull/718), which records the owner's answers of 2026-12-10 on the web-app concept
**Issue:** [#716](https://github.com/Jersyfi/taktus/issues/716)
**Needed by:** 2026-12-31
**Foreseeable since:** DEC-0258, where the owner decided that a request reaches each holder of its role, and the web-app study of 2026-12-09 (DEC-0250), which found why the app shows as offline

## 1. What is needed

Two changes to the Taktus app in the owner's chat workspace, which only the owner can make:

1. the app is shown as online at all times;
2. the app may open a direct message with a person, through the bot scope `im:write`.

## 2. Why

1. The chat service shows an app as active only while it holds a live connection, or when the
   app asks to be shown online. Taktus receives events over signed HTTP requests and holds no
   connection, and the manifest of NEED-0018 set `always_online: false`. So the app appears
   offline although it answers. The change is cosmetic: it changes no scope, no token and no
   code.
2. DEC-0258: a request reaches every person who holds its deciding role and linked the chat,
   one delivery each. A delivery to a person who is not in a shared channel is a direct
   message, which the app must open first. The app already reads direct messages (`im:history`)
   and posts (`chat:write`); opening one needs `im:write` [general knowledge of the service, to
   be proven when stage 7 is built].

## 3. By when

**2026-12-31.** Until then the app keeps appearing offline, which the owner noticed. The
deliveries per holder are built in stage 7 of the rework; without the scope they are proven only
against the connector's fake, and a person outside a shared channel is reached by the web app
alone.

## 4. How to provide it

**Step 1 — always online.** At the chat service's page for developers, open the Taktus app.
Under *App Home*, switch on *Always Show My Bot as Online* and save. In the manifest the same
setting reads:

```yaml
features:
  bot_user:
    always_online: true
```

**Step 2 — the scope.** Under *OAuth & Permissions*, *Bot Token Scopes*, add `im:write`. Add no
other scope.

**Step 3 — reinstall if asked.** If the page asks you to reinstall the app, do so. If it then
shows a new bot token, the token goes into the same file and the same environment secret as
NEED-0018 steps 4 and 5 describe, and nowhere else.

**Step 4 — the answer.** Write in the issue: **"NEED-0044 is provided."**

## 5. What it must never be

- **Never a token or the signing secret** in an issue, a chat, a session or this repository.
- **Never more scopes than `im:write`.** A scope added "just in case" lets Taktus see what no
  process needs.
- **Never Socket Mode.** It would replace the signed intake the connector and its conformance
  suite are built on.

## 6. What happens next

The next session records the need as provided. Step 1 shows at once. Step 2 is used when stage 7
builds one delivery per holder.

## 7. How to confirm

The app shows as active in the workspace's member list. On the app's page, *OAuth & Permissions*
lists `im:write` under *Bot Token Scopes*. Neither check shows a value.
