#!/bin/sh
# Nightly backup of Belgian Law Diff to storage outside the server, with restic (encrypted before anything is sent).
#
# What one run does, in this order:
#   1. a dump of the database, streamed from the database container straight into the repository (tag "db");
#   2. the files of the source archive (tag "archive"), read after the dump: the archive only ever gains files, so
#      this copy holds every file the dump names;
#   3. the .env file of the deployment (tag "settings");
#   4. removes the copies that are neither the newest of one of the last 30 days nor of one of the last 12 months;
#   5. verifies the repository.
# It deletes nothing on the server and writes no file there. It ends with an error, and says in which step, when
# anything fails; with BACKUP_CHECKIN_URL set it tells that address about the start, the success or the failure.
#
# NOT RUN ON A SERVER YET. Run on the authoring machine with restic 0.18.0 against a repository in a folder, a
# scratch PostgreSQL 16 and stand-ins for docker (README, "Verified", work item 21).
#
# Settings: /etc/parliamentgit/backup.env (docs/deploy/backup.env.example). Run as root: the archive volume lies
# under Docker's own folder. Started every night by parliamentgit-backup.timer; by hand:
#   sudo systemctl start parliamentgit-backup.service      or      sudo docs/deploy/backup.sh
set -eu

KEEP_DAILY=30
KEEP_MONTHLY=12
ARCHIVE_VOLUME=parliamentgit_archive
DB_USER=parliament
DB_NAME=parliament

die() {
    echo "backup.sh: $*" >&2
    exit 1
}

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
# shellcheck source-path=SCRIPTDIR source=backup-settings.sh
. "$here/backup-settings.sh"

load_backup_settings
[ -f "$COMPOSE_DIR/.env" ] || die "COMPOSE_DIR names $COMPOSE_DIR, which holds no .env: not the folder of the deployment"
require_restic

# checkin SUFFIX: "/start", "" (success) or "/fail". A check-in that fails is said and changes nothing else.
checkin() {
    [ -n "${BACKUP_CHECKIN_URL-}" ] || return 0
    curl --silent --show-error --max-time 10 --retry 2 --output /dev/null "$BACKUP_CHECKIN_URL$1" \
        || echo "backup.sh: the check-in at the monitor failed; the backup itself is not affected" >&2
}

step="starting"
finish() {
    code=$?
    if [ "$code" -ne 0 ]; then
        echo "backup.sh: FAILED while $step (exit status $code). Nothing on the server was changed." >&2
        checkin /fail
    fi
}
trap finish EXIT

checkin /start
cd "$COMPOSE_DIR"

step="dumping the database into the repository"
# Custom format without compression: restic then finds the tables that did not change since last night and stores
# them once, and compresses what it stores. When pg_dump fails, restic stores nothing and ends with an error.
restic backup --host "$BACKUP_HOST" --tag db --stdin-filename parliament.pgdump --stdin-from-command -- \
    docker compose exec -T db pg_dump --username "$DB_USER" --format=custom --compress=0 "$DB_NAME"

step="finding the archive volume"
archive=$(docker volume inspect --format '{{ .Mountpoint }}' "$ARCHIVE_VOLUME")
[ -n "$archive" ] || die "Docker names no folder for the volume $ARCHIVE_VOLUME"
[ -d "$archive" ] || die "the folder of the volume $ARCHIVE_VOLUME, $archive, does not exist (run as root)"
[ -n "$(find "$archive" -type f | head -n 1)" ] || die "the archive in $archive holds no file: a backup of it would look like a copy and be empty"

step="copying the archive into the repository"
# From inside the folder, so that the copy holds the files under the names the archive gives them (ab/<digest>).
# A file is written under a name starting with "tmp" and renamed when complete: an unfinished one is left out.
(cd "$archive" && restic backup --host "$BACKUP_HOST" --tag archive --exclude 'tmp*' .)

step="copying the settings into the repository"
restic backup --host "$BACKUP_HOST" --tag settings .env

step="removing the copies the retention rule no longer keeps"
restic forget --host "$BACKUP_HOST" --group-by host,tags --keep-daily "$KEEP_DAILY" --keep-monthly "$KEEP_MONTHLY" --prune

step="verifying the repository"
restic check

step="reporting"
checkin ""
echo "backup.sh: done. The newest copy of each kind:"
restic snapshots --host "$BACKUP_HOST" --group-by host,tags --latest 1
