# shellcheck shell=sh
# Read by backup.sh and restore.sh (not run by itself): loads the settings of the backups and refuses to go on
# when one is missing or empty. The file is /etc/parliamentgit/backup.env unless BACKUP_ENV_FILE names another;
# docs/deploy/backup.env.example explains each line.
# No function here is to be called inside $( ... ): there a refusal ends only the substitution, and bash started
# under its own name goes on after it. Called plainly, "die" ends the script in every shell.

# read_backup_settings: the lines of the settings file become variables of the script that called.
read_backup_settings() {
    env_file=${BACKUP_ENV_FILE:-/etc/parliamentgit/backup.env}
    [ -f "$env_file" ] || die "the settings file $env_file does not exist (copy docs/deploy/backup.env.example there, readable by root only)"
    [ -r "$env_file" ] || die "the settings file $env_file cannot be read (run as root)"
    # shellcheck disable=SC1090  # the file is named at run time
    . "$env_file"
}

# load_backup_settings: the same, handed on to the programs the script starts (restic reads its settings from the
# environment), and nothing goes on while a required one is missing or empty.
load_backup_settings() {
    set -a
    read_backup_settings
    set +a
    for name in RESTIC_REPOSITORY RESTIC_PASSWORD_FILE AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY BACKUP_HOST COMPOSE_DIR; do
        eval "value=\${$name-}"
        [ -n "$value" ] || die "$name is not set in $env_file"
    done
    [ -f "$RESTIC_PASSWORD_FILE" ] || die "RESTIC_PASSWORD_FILE names $RESTIC_PASSWORD_FILE, which does not exist"
    [ -d "$COMPOSE_DIR" ] || die "COMPOSE_DIR names $COMPOSE_DIR, which is not a folder"
    case ${BACKUP_CHECKIN_URL-} in
        "" | https://?*) ;;
        *) die "BACKUP_CHECKIN_URL must be an https:// address or empty" ;;
    esac
}

# restic 0.17 brought --stdin-from-command (a failed dump cancels the copy instead of storing half of one) and the
# exit status that tells a missing repository from another error.
require_restic() {
    command -v restic >/dev/null 2>&1 || die "restic is not installed"
    version=$(restic version | awk 'NR == 1 { print $2 }')
    major=${version%%.*}
    rest=${version#*.}
    minor=${rest%%.*}
    case "$major$minor" in
        "" | *[!0-9]*) die "cannot read the version of restic from: $(restic version | head -n 1)" ;;
    esac
    if [ "$major" -eq 0 ] && [ "$minor" -lt 17 ]; then
        die "restic $version is too old: 0.17 or later is needed (docs/DEPLOYMENT.md, \"Backups\")"
    fi
}
