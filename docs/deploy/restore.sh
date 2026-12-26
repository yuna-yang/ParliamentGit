#!/bin/sh
# Restore of Parliament Git from the backups backup.sh makes, and the drill that proves a backup can be restored.
#
#   restore.sh drill                     Fetch the newest copies into a new scratch folder, load the dump into a
#                                        scratch database, verify every archive file and every stored-copy row,
#                                        print the counts, remove the scratch database and folder. Touches neither
#                                        the live database's tables nor the live archive.
#   restore.sh fetch DIR                 Fetch the newest copies into DIR (DB_SNAPSHOT=<id> picks an older dump).
#   restore.sh database DIR --replace-live-database
#                                        Stop the web service, move the live database aside under a dated name and
#                                        load DIR/parliament.pgdump in its place.
#   restore.sh archive DIR               Copy the files of DIR/archive that the live archive lacks into it.
#                                        Never overwrites and never deletes a file.
#   restore.sh verify-archive [DIR]      Check that every file has the SHA-256 digest it is named after
#                                        (without DIR: the live archive; reads only).
#   restore.sh check-path DIR            Print DIR resolved when it lies strictly below RESTORE_ROOT, refuse otherwise.
#   restore.sh clean DIR                 Delete a scratch folder below RESTORE_ROOT.
#
# Every folder this script writes into or deletes is resolved first (links and ".." included) and accepted only
# when it lies strictly below RESTORE_ROOT (default /var/tmp/parliamentgit-restore, which must exist). The scratch
# database has a fixed name that is not the live one.
#
# NOT RUN ON A SERVER YET. Run on the authoring machine with restic 0.18.0, a scratch PostgreSQL 16 and stand-ins
# for docker (README, "Verified", work item 21). Settings: /etc/parliamentgit/backup.env. Run as root.
set -eu

SCRATCH_DB=parliament_restore_drill
LIVE_DB=parliament
DB_USER=parliament
ARCHIVE_VOLUME=parliamentgit_archive

die() {
    echo "restore.sh: $*" >&2
    exit 1
}

usage() {
    echo "usage: restore.sh drill | fetch DIR | database DIR --replace-live-database | archive DIR | verify-archive [DIR] | check-path DIR | clean DIR" >&2
    exit 2
}

here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
# shellcheck source-path=SCRIPTDIR source=backup-settings.sh
. "$here/backup-settings.sh"

# The allowed root, resolved: set, absolute, existing, and not the top of the file system.
restore_root() {
    root=${RESTORE_ROOT-/var/tmp/parliamentgit-restore}
    [ -n "$root" ] || die "RESTORE_ROOT is empty: name the folder below which scratch copies may be written and deleted"
    case $root in
        /*) ;;
        *) die "RESTORE_ROOT must be an absolute path, got '$root'" ;;
    esac
    [ -d "$root" ] || die "RESTORE_ROOT names $root, which is not an existing folder (create it: mkdir -m 700 $root)"
    resolved_root=$(realpath -e -- "$root") || die "RESTORE_ROOT names $root, which cannot be resolved"
    [ "$resolved_root" != "/" ] || die "RESTORE_ROOT must not be the top of the file system"
    printf '%s\n' "$resolved_root"
}

# below_root PATH: print PATH resolved when it lies strictly below the allowed root; otherwise stop.
below_root() {
    allowed=$(restore_root)
    [ -n "${1-}" ] || die "refused: no folder was named (an empty path is never written to or deleted)"
    case $1 in
        /*) ;;
        *) die "refused: '$1' is not an absolute path" ;;
    esac
    resolved=$(realpath -m -- "$1") || die "refused: '$1' cannot be resolved"
    case $resolved in
        "$allowed"/?*) printf '%s\n' "$resolved" ;;
        *) die "refused: '$1' resolves to $resolved, which is not strictly below $allowed" ;;
    esac
}

live_archive() {
    found=$(docker volume inspect --format '{{ .Mountpoint }}' "$ARCHIVE_VOLUME")
    [ -n "$found" ] || die "Docker names no folder for the volume $ARCHIVE_VOLUME"
    [ -d "$found" ] || die "the folder of the volume $ARCHIVE_VOLUME, $found, does not exist (run as root)"
    printf '%s\n' "$found"
}

# verify_archive DIR: every file is named after the SHA-256 digest of its content, as sources/archive.py stores them.
# A file whose name starts with "tmp" is a write that was cut off before it was renamed: it is not part of the
# archive, is named, and is not an error.
verify_archive() {
    [ -d "$1" ] || die "$1 is not a folder"
    list=$(mktemp)
    (cd "$1" && find . -type f -exec sha256sum {} +) >"$list"
    # A line is "<digest>  ./<two characters>/<name>"; some systems put "*" before the name.
    # shellcheck disable=SC2016  # an awk program, not shell: nothing in it is to expand
    names='{ name = $2; sub(/^\*/, "", name); n = split(name, part, "/"); base = part[n] }'
    total=$(awk "$names"' base !~ /^tmp/ { count++ } END { print count + 0 }' "$list")
    unfinished=$(awk "$names"' base ~ /^tmp/ { print name }' "$list")
    bad=$(awk "$names"' base !~ /^tmp/ && base != $1 { print name }' "$list")
    rm -f "$list"
    if [ -n "$unfinished" ]; then
        echo "restore.sh: in $1 these are writes that were cut off, not part of the archive (not checked):" >&2
        echo "$unfinished" >&2
    fi
    [ "$total" -gt 0 ] || die "$1 holds no files: it is not an archive"
    if [ -n "$bad" ]; then
        echo "restore.sh: in $1 these files do not have the digest they are named after:" >&2
        echo "$bad" >&2
        exit 1
    fi
    echo "$total files in $1, each with the SHA-256 digest it is named after"
}

db_admin() {
    docker compose exec -T db psql --username "$DB_USER" --dbname postgres --set ON_ERROR_STOP=1 --quiet "$@"
}

# fetch_into DIR: the dump, the archive and the settings of the newest backup. DIR must be new or empty.
fetch_into() {
    dest=$1
    mkdir -p "$dest"
    [ -z "$(ls -A "$dest")" ] || die "$dest is not empty: name a new folder, so that an older copy is not mixed with this one"
    echo "restore.sh: fetching the database dump (${DB_SNAPSHOT:-latest})"
    restic dump --host "$BACKUP_HOST" --tag db "${DB_SNAPSHOT:-latest}" /parliament.pgdump >"$dest/parliament.pgdump"
    [ -s "$dest/parliament.pgdump" ] || die "the dump fetched into $dest is empty"
    echo "restore.sh: fetching the archive (always the newest copy: the archive only ever gains files)"
    restic restore latest --host "$BACKUP_HOST" --tag archive --target "$dest/archive"
    restic restore latest --host "$BACKUP_HOST" --tag settings --target "$dest/settings"
}

drop_scratch_db() {
    db_admin --command "DROP DATABASE IF EXISTS $SCRATCH_DB"
}

drill() {
    load_backup_settings
    require_restic
    allowed_root=$(restore_root)
    dest=$(below_root "$allowed_root/drill-$(date -u +%Y%m%dT%H%M%SZ)")
    fetch_into "$dest"
    cd "$COMPOSE_DIR"

    echo "restore.sh: loading the dump into the scratch database $SCRATCH_DB"
    drop_scratch_db
    db_admin --command "CREATE DATABASE $SCRATCH_DB"
    trap 'drop_scratch_db' EXIT
    docker compose exec -T db pg_restore --username "$DB_USER" --dbname "$SCRATCH_DB" --no-owner --exit-on-error <"$dest/parliament.pgdump"

    verify_archive "$dest/archive"

    docker compose exec -T db psql --username "$DB_USER" --dbname "$SCRATCH_DB" --set ON_ERROR_STOP=1 --tuples-only --no-align \
        --command "SELECT DISTINCT sha256 FROM sources_sourcesnapshot ORDER BY 1" >"$dest/digests"
    rows=0
    missing=0
    while read -r digest; do
        [ -n "$digest" ] || continue
        rows=$((rows + 1))
        if [ ! -f "$dest/archive/$(printf '%.2s' "$digest")/$digest" ]; then
            missing=$((missing + 1))
            echo "restore.sh: the restored database names the stored copy $digest, which the restored archive does not hold" >&2
        fi
    done <"$dest/digests"
    [ "$rows" -gt 0 ] || die "the restored database holds no stored copy: the dump is empty or is not this site's"
    [ "$missing" -eq 0 ] || die "$missing of $rows stored copies of the restored database have no file in the restored archive (scratch folder kept: $dest)"
    echo "$rows stored copies named by the restored database, each with its file in the restored archive"

    echo "restore.sh: what the restored database holds (rows per table, and the newest stored copy):"
    docker compose exec -T db psql --username "$DB_USER" --dbname "$SCRATCH_DB" --set ON_ERROR_STOP=1 --tuples-only --no-align --field-separator ' ' --command "
        SELECT 'dossiers', count(*)::text FROM sources_dossier
        UNION ALL SELECT 'documents', count(*)::text FROM sources_document
        UNION ALL SELECT 'stored copies', count(*)::text FROM sources_sourcesnapshot
        UNION ALL SELECT 'document texts', count(*)::text FROM legislation_documenttext
        UNION ALL SELECT 'paragraphs', count(*)::text FROM legislation_textblock
        UNION ALL SELECT 'releases', count(*)::text FROM releases_release
        UNION ALL SELECT 'newest stored copy (UTC)', to_char(max(retrieved_at) AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI') FROM sources_sourcesnapshot"

    drop_scratch_db
    trap - EXIT
    scratch=$(below_root "$dest")
    rm -rf -- "$scratch"
    echo "restore.sh: the drill passed; the scratch database and $dest are removed. Note the date in docs/OPERATIONS.md."
}

[ $# -ge 1 ] || usage
action=$1
shift

case $action in
    check-path)
        [ $# -eq 1 ] || usage
        below_root "$1"
        ;;
    clean)
        [ $# -eq 1 ] || usage
        target=$(below_root "$1")
        [ -d "$target" ] || die "$target is not a folder"
        rm -rf -- "$target"
        echo "restore.sh: removed $target"
        ;;
    verify-archive)
        [ $# -le 1 ] || usage
        if [ $# -eq 1 ]; then
            verify_archive "$1"
        else
            live=$(live_archive)
            verify_archive "$live"
        fi
        ;;
    fetch)
        [ $# -eq 1 ] || usage
        target=$(below_root "$1")
        load_backup_settings
        require_restic
        fetch_into "$target"
        echo "restore.sh: fetched into $target (parliament.pgdump, archive/, settings/.env)"
        ;;
    drill)
        [ $# -eq 0 ] || usage
        drill
        ;;
    database)
        [ $# -ge 1 ] || usage
        [ "${2-}" = "--replace-live-database" ] && [ $# -eq 2 ] \
            || die "this step replaces the live database; say so with: restore.sh database DIR --replace-live-database"
        target=$(below_root "$1")
        dump=$target/parliament.pgdump
        [ -s "$dump" ] || die "$dump does not exist or is empty (fetch it first: restore.sh fetch DIR)"
        load_backup_settings
        cd "$COMPOSE_DIR"
        # The dump is read through once before anything live is touched.
        docker compose exec -T db pg_restore --list <"$dump" >/dev/null || die "$dump cannot be read as a database dump; nothing was changed"
        aside=${LIVE_DB}_before_restore_$(date -u +%Y%m%d%H%M%S)
        echo "restore.sh: stopping the web service"
        docker compose stop web
        echo "restore.sh: moving the live database aside as $aside"
        db_admin --command "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$LIVE_DB' AND pid <> pg_backend_pid()" >/dev/null
        db_admin --command "ALTER DATABASE $LIVE_DB RENAME TO $aside"
        db_admin --command "CREATE DATABASE $LIVE_DB OWNER $DB_USER"
        echo "restore.sh: loading $dump"
        docker compose exec -T db pg_restore --username "$DB_USER" --dbname "$LIVE_DB" --no-owner --exit-on-error <"$dump"
        echo "restore.sh: loaded. Next: docker compose up -d --wait, then docker compose run --rm import deploy_check."
        echo "restore.sh: the database as it was is kept as $aside; when the site is checked, remove it with:"
        echo "  docker compose exec -T db psql --username $DB_USER --dbname postgres --command 'DROP DATABASE $aside'"
        ;;
    archive)
        [ $# -eq 1 ] || usage
        target=$(below_root "$1")
        verify_archive "$target/archive"
        live=$(live_archive)
        before=$(find "$live" -type f | wc -l | tr -d ' ')
        # --skip-old-files: a file the live archive already holds is left exactly as it is.
        (cd "$target/archive" && tar -cf - .) | (cd "$live" && tar -xpf - --skip-old-files)
        after=$(find "$live" -type f | wc -l | tr -d ' ')
        echo "restore.sh: the live archive had $before files and has $after"
        verify_archive "$live"
        ;;
    *)
        usage
        ;;
esac
