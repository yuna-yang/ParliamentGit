# Running the site: the owner's page

For the person who answers for the site once it is up. It assumes the site was set up as `docs/DEPLOYMENT.md`,
"First deployment on a server" describes, and that you can log in to the server. Commands are typed in the folder
of the deployment (`cd /opt/parliamentgit`). `wetten.example` stands for the site's name.

**Written before a server existed (26 December 2026).** The commands of the site itself were run on a laptop; the
commands of the server (`systemctl`, `journalctl`, `docker`) are written from their documentation and were not.
Correct this page the first time something here turns out different.

## What runs by itself

| When | What | Tells you when it fails |
|---|---|---|
| every night, between 02:30 and 03:15 | the refresh: asks the Chamber's site what changed and stores it (about an hour, at most 600 requests) | the check-in monitor, the review desk, `/changes/latest/` |
| every night, 04:15 | reply addresses of readers' reports older than 90 days are erased; settled reports older than 730 days are deleted | `systemctl --failed` |
| every night, about 05:00 | the backup: database, archive and settings, encrypted, to the storage outside the server | the check-in monitor |
| always | the proxy renews the certificate; the journal deletes log lines older than 14 days; containers that stop are started again | (nothing) |

Nothing watches whether the site answers readers unless you pointed an outside uptime check at
`https://wetten.example/healthz`.

## The weekly look (five minutes)

1. Open `https://wetten.example/changes/latest/`. It names the last refresh and says so if it did not finish. The
   date should be last night's.
2. Open the monitor: both checks (refresh, backup) should be green.
3. On the server:

   ```
   docker compose ps                                  # db, web and proxy: running (healthy)
   systemctl list-timers 'parliamentgit-*'            # three timers, each with a next start
   systemctl --failed                                 # no parliamentgit unit in the list
   df -h /                                            # "Use%" under 80%
   docker compose run --rm import deploy_check        # ends with a line that starts with "Ready:"
   ```

4. Open the review desk (`/review/`): readers' reports waiting, and open review items. An item of the kinds
   `refresh-page`, `refresh-fetch`, `refresh-text` or `refresh-summary` is a step of the refresh that failed; a
   later night closes it when the step succeeds. One that stays open for a week needs a look
   (`docs/DEPLOYMENT.md`, "Reading a run that failed").

Once a month: the server's own updates (`sudo apt update && sudo apt upgrade`; restart when it asks to), and the
restore drill (`sudo docs/deploy/restore.sh drill`, see "Getting the data back"). The decision in the plan is one
drill before the site is announced and two a year at the least; a month is the better habit. Once a month too:
`sudo docs/deploy/restore.sh verify-archive`, which reads every file of the archive and compares it with the digest
it is named after (the weekly `deploy_check` makes sure that every file is there, and reads ten of them). Optional,
when the refresh has stored new texts: `docker compose run --rm import cross_check 56`, which makes no request and
computes the cross-check of the extraction for what is new (until then the dossier page says of a new version
"not cross-checked since this version was last stored"; the command has not run on a server or in a container).
Optional too, after the Chamber has sat in plenary: `docker compose run --rm import import_votes 56`, because the
nightly refresh does not read votes. It asks the Chamber for its list of sittings and for each report that is not
stored yet, one request per 5 seconds, so not while the refresh runs; `--dry-run` first prints how many requests
that is and asks nothing. It ends with an error for as long as a vote it could not read is stored, which is the
case for sitting 81 of legislature 56 (`docs/DEPLOYMENT.md`, "Reading the votes of the plenary"; the command has
not run on a server or in a container).

## When an alarm comes

**The monitor says the refresh failed, or did not report.**

```
systemctl status parliamentgit-refresh.service
journalctl -u parliamentgit-refresh.service -n 60
```

The last lines are the run's own summary. "another refresh run is open" means a run was killed and left its lock:
`docs/DEPLOYMENT.md`, "Clearing a lock that a killed run left". "stopped: … failed requests in a row" means the
Chamber's site was down or refuses the requests: do nothing the first night; if it repeats, look at the site in a
browser and stop the refresh (below) until you know why. One failed night loses nothing: the next run goes on
where it stopped.

**The monitor says the backup failed, or did not report.**

```
journalctl -u parliamentgit-backup.service -n 60
```

The line `backup.sh: FAILED while …` names the step. Most often the storage refused the key or was unreachable;
run `sudo systemctl start parliamentgit-backup.service` again when it is back. Nothing on the server is changed by
a failed backup. Two failed nights in a row deserve the same day.

**The site does not answer.**

```
docker compose ps
docker compose logs --since 30m web | tail -n 50
docker compose logs --since 30m proxy | tail -n 50
sh docs/deploy/smoke-test.sh https://wetten.example
```

A page that answers 500 leaves its cause in the lines of `web`: the path and the traceback.

A service that is not `running (healthy)` is started with `docker compose up -d --wait`. If the server itself was
restarted, everything comes back without you: wait two minutes first. The smoke test says which pages fail; `no
answer` on every line means that nothing answers at that address at all (the proxy is down, or the name or the
certificate is wrong).

**The disk is filling (`df -h /` above 80%).**

```
sudo du -sh /var/lib/docker/volumes/parliamentgit_*      # what the site keeps
docker system df                                         # what Docker keeps beside it
ls /var/lib/parliamentgit-restore                        # a restore drill that failed leaves its folder here
```

Old images from earlier updates are the usual cause: `docker image prune` removes the ones no container uses. A
left-over drill folder is removed with `sudo docs/deploy/restore.sh clean /var/lib/parliamentgit-restore/<name>`
(if `RESTORE_ROOT` in `/etc/parliamentgit/backup.env` names another folder, the drill writes there and `clean`
accepts folders below that one).
The archive and the database only grow (see "Disk"): when they are what fills the disk, the disk has to grow.

**`deploy_check` no longer says "Ready".** It prints one line per reason and, under it, what to do. The reasons:

| Code | It means |
|---|---|
| E001, E010 | public mode is off, or the site's name is not among the allowed hosts: `.env` was changed |
| E002, E003 | the database is not PostgreSQL, or a migration is not applied: run `docker compose run --rm import migrate`, then the check again. While E003 shows, the data, the search index, the counts and the refresh were not looked at |
| E004, E005 | no dossier is stored, or a stored copy has no file in the archive (the line says how many), or one of the ten files whose content the check reads (the five oldest and the five newest) was altered: the data is damaged, see "Getting the data back". A file altered elsewhere in the archive is not noticed by this check: `sudo docs/deploy/restore.sh verify-archive` reads them all |
| E006, E007 | texts are not in the search index, or counts are waiting: run the command the line names; it makes no request |
| E008 | no refresh completed in the last two days: see the refresh alarm above |
| E009 | no check-in address is set: a failure would tell nobody |
| I001, I002, I003 | notes, not errors: no contact address is sent to the Chamber; the report form is closed; search engines are kept out |
| `security.W…` and other codes that do not start with `readiness` | a warning of Django's own deployment checks about a setting in `.env`; it refuses too, and its line says which setting |

## Stopping the refresh

When the Chamber's site is in trouble, when its operators ask, or before you work on the data:

```
sudo systemctl disable --now parliamentgit-refresh.timer     # no further nights
sudo systemctl stop parliamentgit-refresh.service            # ends a run that is going on now
docker ps --filter name=import                               # must list nothing
```

A run that is stopped this way closes its own record and says it was interrupted; what it stored stays. If the
last command still lists a container, `docker stop <its name>`. The site keeps serving what it has, and
`/changes/latest/` shows readers the date of the last run. To start again:

```
sudo systemctl enable --now parliamentgit-refresh.timer
```

Tell the monitor that the check is paused, or it will raise the alarm every day.

## Getting the data back

All of it is in `docs/DEPLOYMENT.md`, "Backups and restore". In short:

- **To prove the backup works** (before the site is announced, then monthly; the site stays up, it took between
  two and four minutes on a laptop): `sudo docs/deploy/restore.sh drill`. It must end with `the drill passed`. Write the
  date here: last drill on the server ____ (none yet: there is no server).
- **The server is gone:** a new server, the steps of "Restoring for real". You need two things that are not on
  the server: the keys of the storage and the password of the backups.
- **The data is wrong but the server is fine** (a bad update, a mistake at the review desk): stop the refresh,
  then the same two commands, `restore.sh fetch` and `restore.sh database … --replace-live-database`. The backup
  is loaded beside the live database while the site stays up, and only a complete load takes its place; the
  database as it was is kept under another name until you remove it.
- **The `database` command ended with `FAILED`:** the live database is as it was. Read its last lines. They say
  whether the site kept running (the load failed: most often the disk is full, see "The disk is filling"), was
  started again, or is stopped; in that last case they give the command to start it.

What a restore cannot bring back: releases published after the last backup. Everything else that is newer than
the backup is fetched again by the next refresh.

## Updating the site, and going back

Before: look at what the update holds, and make a backup of this moment.

```
git fetch origin
git log --oneline HEAD..origin/main                          # what is new
git diff --stat HEAD..origin/main -- '*/migrations/*'        # any line here: the update changes the database
git rev-parse --short HEAD                                   # write this down: the version to go back to
sudo systemctl start parliamentgit-backup.service            # a backup of now
```

The update (the site is away for under a minute while the web service restarts; the proxy holds requests for 15
seconds and then answers "try again in a minute"). `up -d --build` builds the one image, `parliamentgit-app`, that
the site, the migrations and the tool container (`docker compose run --rm import …`, which the nightly refresh and
`deploy_check` use) all run, so after it they are all on the new version. Always update with these commands, in
this order:

```
git merge --ff-only origin/main
docker compose up -d --build --wait
sh docs/deploy/smoke-test.sh https://wetten.example --legislature 56
docker compose run --rm import deploy_check
```

Going back, when the smoke test or the check fails:

```
git checkout <the version you wrote down>
docker compose up -d --build --wait
sh docs/deploy/smoke-test.sh https://wetten.example --legislature 56
```

- If the update did **not** change the database (the `git diff` above printed nothing), that is all.
- If it did, the older code may not work with the changed database. Restore the database from the backup you made
  before the update: `sudo docs/deploy/restore.sh fetch <folder>` and `sudo docs/deploy/restore.sh database
  <folder> --replace-live-database` (see "Restoring for real"), then start the stack again.
- Afterwards return to the main line when the fault is repaired: `git checkout main`.

Not tried on a server. The automatic checks on GitHub make one update on every change: they add a file, update, and
ask the tool container for it.

Do not update while the refresh runs (between 02:30 and about 04:15).

## Disk: how much now, how much a year

Measured on 25 and 26 December 2026 on the authoring machine, with the data of that day (legislature 56: 1,963
dossiers, 5,304 documents listed, 1,270 texts):

| What | Size |
|---|---|
| Archive | 5,582 files, 1.21 GiB (1,301 MB) on 26 December; 5,434 files and 1.19 GiB the evening before: the folder was being filled while this was measured. The copy of the database used here names 3,240 of the files: 1,275 PDFs of 651 MB together (510 kB each on average), 1,963 dossier pages of 23 MB (12 kB each) and 2 plenary reports of 2.6 MB |
| Database in PostgreSQL 16 | 567 MB after loading, 841 MB with the search index (820 MB after a restore from its dump). The same data as a SQLite file on the laptop: 941 MB. On 1 January 2027, with all main documents, adopted texts, amendment sheets and reports of legislature 56 (4,113 texts): 1,171 MB after loading, 1,733 MB with the search index; the archive then held 6,277 files of 1.70 GB |
| Backup repository | 1,130 MB after the first backup; 1,205 MB after a second one the next day (148 new archive files, and a database that had been restored in between) |
| A restore drill, while it runs | about 3.2 GB (a copy of the archive, the dump of 980 MiB and one more database), given back when it ends |
| Logs in the journal | at most 500 MB (the limit in `docs/deploy/journald-parliamentgit.conf`) |
| Docker images, the system | not measured: no image was built on the authoring machine |

Growth per year, from the same data and not from a running server:

- By the filing date the Chamber's pages print, 2,500 documents were filed in 2026 with a printed size of 2.14 GB
  together, and 720 dossiers were submitted (1,935 documents of 1.60 GB and 631 dossiers in 2025). That is the
  ceiling for the archive: the site does not store every document, only main documents, adopted texts and
  amendment sheets.
- What the site stores today comes to 0.33 MB of PDFs per dossier (651 MB for 1,963 dossiers). At 720 new dossiers
  a year that is about 240 MB a year. The amendment sheets are mostly not read yet (20 of 807): reading them all
  adds an amount that was not measured.
- A dossier page that changed is stored again (12 kB). How often pages change over a year has not been measured:
  no refresh has run for longer than a trial.
- The database holds 0.66 MB per stored text with its paragraphs and index (841 MB for 1,270 texts). At the same
  share of dossiers with a text, a year adds roughly 300 MB.

So plan for **between 0.6 and 2.5 GB a year** on the server, and about as much again in the backup storage, whose
30 daily and 12 monthly copies share everything that did not change. A disk of 40 GB holds the system, the images,
today's data, a restore drill and several years of growth. Measure again after the first month on a real server
(`sudo du -sh /var/lib/docker/volumes/parliamentgit_*`) and replace these figures.
