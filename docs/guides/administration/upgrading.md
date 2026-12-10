# Upgrading

Upgrading takes an instance from its release to the next one. Every run keeps its place: a
finished run stays finished, and a run that waits — for a person, for time to pass, after a halt
or an escalation — continues after the upgrade at the step where it stopped. Each release is
tested for exactly that, from the release before it (section 4).

**Upgrade one release at a time.** The promise covers one step: the previous release to the
next. An upgrade that skips a release may need the instance to stop for longer.

**This release interrupts the instance for a short while.** Its migration `0114` changes how
keys, sessions and conversation turns are found, and the previous release cannot serve beside
it. When the migration runs, every replica of the previous release leaves readiness. From then
until the first replica of this release is ready, the instance answers nothing: the web app,
the HTTP surface and the chat show no answer, and no run moves. Runs keep their place and
continue afterwards (section 4). On the upgrade test (`make verify-upgrade`, one machine, a
small database, the images already present) this took about 10 s (10.0 s and 10.1 s on two runs
of `make verify-upgrade`). It grows with the time
the new image takes to start, with the size of the database the migration reads — every
tenant's keys, sessions, conversations and runs — and on a cluster with the time the new pods
need to be scheduled and to pull the image. Plan it as a short maintenance window: tell the
people who use the instance, pull or build the new image before you start, and take the backup
of section 1 first. Nothing has to be done by hand when the window ends.

## 1. Before every upgrade: a backup

A **backup** is a copy of the instance's data from which it can be brought back. Take one
before every upgrade. It is the way back if the upgrade fails.

**On one machine**, from the directory of the repository, write the database and the stored
files into two files of this directory, readable by you alone:

```bash
umask 077
docker compose -f deploy/docker/compose.yml exec -T postgres pg_dump -U taktus --format=custom taktus > taktus-before-upgrade.dump
docker compose -f deploy/docker/compose.yml exec -T taktus tar -czf - -C /var/lib/taktus . > taktus-before-upgrade-state.tar.gz
```

Check that both hold something: the first lists the dump's contents, the second the stored
files.

```bash
docker compose -f deploy/docker/compose.yml exec -T postgres pg_restore --list < taktus-before-upgrade.dump | head -5
tar -tzf taktus-before-upgrade-state.tar.gz | head -5
```

Move both files off the machine. The page *Restoring* says how they are brought back.

The service `backup` also takes a backup on its own every day, into its own store. To take one
there now, run `docker compose -f deploy/docker/compose.yml run --rm backup backup`. The page
*Restoring* brings either kind back.

**On a cluster**, the chart's scheduled backup writes the database to an object store when
`backup.enabled` is set (`deploy/k8s/README.md`, section 11). Run one now, and wait until it
completed:

```bash
kubectl -n taktus create job --from=cronjob/taktus-backup taktus-backup-before-upgrade
kubectl -n taktus wait --for=condition=complete job/taktus-backup-before-upgrade --timeout=30m
```

Without a scheduled backup, take a copy of the database by hand:

```bash
kubectl -n taktus exec statefulset/taktus-database -- pg_dump -U taktus --format=custom taktus > taktus-before-upgrade.dump
```

**Prepared as a plan.** Taktus prepares the update as a plan of these steps — the backup, the
upgrade, the check — with section 5 as the way back. `taktusctl update prepare --to <version>
--due <date> --level 1 --reason "<why>" --identity <you>` opens it, and `taktusctl update
commission <draft> --identity <you>` commissions it; the web app's page *Health* opens it too,
and *Plan* commissions it. Commissioning needs a role holding `tenant.administer`. It records who
commissioned the update and applies nothing: you, or another instance, carry the steps out. An
instance never updates itself.

`taktusctl health`, and the page *Health*, show the release the instance runs, whether it is
ready, and how the backup, the alerts and the incidents stand.

## 2. On one machine

```bash
git fetch --tags
git tag --sort=-creatordate | head -5
git checkout <the tag you chose>
make up
```

`make up` builds the new image and replaces the Taktus container. With published images, set
`TAKTUS_IMAGE` and `TAKTUS_BACKUP_IMAGE` to the new release's images first; `make up` then pulls
them and builds nothing. Before it stops, the old
container lets each running step reach its boundary, within five minutes at most. The new one
brings the database to the new schema when it starts. The command returns once the new release
answers that it is ready. The tag is chosen as in *Installing from nothing*, section 2.2. Your
files under `deploy/docker/secrets/`, `deploy/docker/.env` and `deploy/docker/taktus.env` stay as
they were, and with them the port.

## 3. On a cluster

Build and push the new release's image as in *Installing from nothing*, section 3.2, with the
new `<version>`. Change `image.tag` in your `taktus-values.yaml` to it, and upgrade:

```bash
git fetch --tags
git checkout <the new tag>
.tools/bin/helm upgrade taktus deploy/k8s/chart --namespace taktus -f ../taktus-values.yaml --wait --timeout 10m
```

Helm first runs the job that brings the database to the new schema, and starts the new release
only when that job succeeded. A failed job leaves the old release running and the upgrade
failed; `kubectl -n taktus logs job/taktus-migrate` says why.

## 4. After the upgrade

Check that the instance is ready and that its runs are where they were. `<tenant>` is the
identifier `taktusctl tenant list` prints, as *Installing from nothing*, section 4, says:

```bash
curl -fsS http://127.0.0.1:8080/ready
docker compose -f deploy/docker/compose.yml exec taktus taktusctl ledger verify --tenant <tenant>
```

On a cluster, the second command is `kubectl -n taktus exec deploy/taktus-all -- taktusctl ledger
verify --tenant <tenant>`. It checks that the tenant's record of everything that happened is
unbroken.

The web app shows every run where it was before. A run that waits for a person still waits for
the same step. A run in a long wait wakes at its time. A run that halted at its money limit
continues when a person raises the limit:

```bash
docker compose -f deploy/docker/compose.yml exec taktus taktusctl resume --run <run> --raise <amount> --reason "<why>" --identity idn_admin --tenant <tenant>
```

A run that escalated, because a step failed, continues from that step once its cause is removed:

```bash
docker compose -f deploy/docker/compose.yml exec taktus taktusctl run --process <bundle> --resume <run> --identity idn_admin --tenant <tenant>
```

`<bundle>` is the path of the process's bundle inside the instance.

**A shipped process with a new version.** An upgrade registers no process bundle by itself
(ADR-0263). Where the instance runs a conversation with Taktus
(`TAKTUS_CONVERSATION_PROCESS`), hand it the shipped conversation bundle S-09 again after the
upgrade, so that version 2 is registered: propose it as a new version of
`s09-conversation-turn` (`POST /processes/s09-conversation-turn/proposals` with the bundle
`blueprints/self-operation/processes/S-09-conversation-turn.yaml`) and commission the proposal
(`POST /processes/s09-conversation-turn/proposals/<proposal>/commission`). Do not `submit` it:
that would also start a turn that belongs to no conversation. Version 2 says that each turn is
read by the person who took it and by nobody else (ADR-0339). The instance holds every turn so
from its first start on this release, also before this step: before it serves, it marks every
stored run of the conversation process it names, whatever the migration knew of that setting.
The step makes the bundle say what the instance does.

Each release carries the test of exactly this: `deploy/docker/upgrade.sh` starts the previous
release, leaves a run finished, one waiting for a person, one in a long wait, one halted at its
money limit and one escalated, upgrades to the new release, and continues each of them to its end.
A step that had completed before the upgrade never runs again.

## 5. If the upgrade fails

Do not remove a volume. Bring the previous release back from the backup of section 1.

**On one machine**, with the two files of section 1 in the repository's directory. These
commands replace the instance's database and stored files by the backup's: whatever happened
after the backup is lost.

```bash
git checkout <the previous tag>
docker compose -f deploy/docker/compose.yml stop taktus
docker compose -f deploy/docker/compose.yml exec -T postgres psql -U taktus -d postgres -v ON_ERROR_STOP=1 -c 'DROP DATABASE taktus' -c 'CREATE DATABASE taktus OWNER taktus'
docker compose -f deploy/docker/compose.yml exec -T postgres pg_restore -U taktus -d taktus --no-owner --exit-on-error --single-transaction < taktus-before-upgrade.dump
docker compose -f deploy/docker/compose.yml run --rm --no-deps -T --entrypoint tar taktus -xzf - -C /var/lib/taktus < taktus-before-upgrade-state.tar.gz
make up
```

**On a cluster**, `.tools/bin/helm rollback taktus --namespace taktus` brings the previous
release's objects back, but not its database's schema. Restore the database from the backup
first, as `deploy/k8s/README.md`, section 11, *The restore, by hand*, describes.

**A change of data that is not undone.** Migration `0115` replaces, in every data-protection
request of kind *erasure* that was carried out, the subject's identifier by its digest
(`sha256:` and 64 hexadecimal digits). A person who asked to be erased is then named nowhere in
Taktus (ADR-0342). Neither the downgrade nor a later release brings the identifiers back. Only
the backup of section 1 still holds them. Restoring that backup brings them back until the
upgrade runs again; keep the backup as long as your retention rules allow, and no longer.

## 6. What a version number promises, and what is going away

A release's number says what an upgrade may change (ADR-0220):

- **A patch release** (`1.0.1`) fixes. It changes no contract, no route, no setting.
- **A minor release** (`1.1.0`) adds. It removes nothing and changes nothing you use in a way
  that breaks it. It may *deprecate* something: mark it as going away in a later release.
- **A major release** (`2.0.0`) removes what an earlier release deprecated, and nothing else.

A deprecated part of the HTTP interface still works. Every answer it gives carries the header
`Deprecation`, with the date it was deprecated, and `Taktus-Removal`, with the major release
that removes it. `api/openapi.yaml` marks it the same way. An old major version of a contract —
`v1` once `v2` exists — is served until the later of the next major release and twelve months
after the release that brought its successor.

Before a major upgrade, look for these headers in your clients' logs. What still calls a
deprecated part must move to its replacement first.

**Deprecated now:** nothing.
