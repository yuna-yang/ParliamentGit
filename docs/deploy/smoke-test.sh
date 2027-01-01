#!/bin/sh
# Smoke test of a running site: asks for a list of pages and endpoints and checks the status and a text each must
# contain, one static file named by the start page, and (on https) the security headers. GET requests only, to the
# address given and nowhere else. Needs sh and curl.
#
#   docs/deploy/smoke-test.sh https://your.host
#   docs/deploy/smoke-test.sh https://localhost:8443 --insecure          # a certificate Caddy issued itself
#   docs/deploy/smoke-test.sh https://your.host --dossier 56K0714 --legislature 56   # also pages that need data
#   docs/deploy/smoke-test.sh https://your.host --listed                 # once search engines are let in
#
# Without --listed it checks that search engines are kept out (SEARCH_ENGINES=0), on pages and on a download.
#
# Ends with status 0 when every check passed, 1 when one failed (each is named), 2 when it was called wrongly.
# Runs in CI against both compose stacks and, in the test suite, against Django's live test server.
set -eu

usage() {
    echo "usage: smoke-test.sh BASE_URL [--insecure] [--dossier CODE] [--legislature NUMBER] [--listed]" >&2
    exit 2
}

[ $# -ge 1 ] || usage
base=${1%/}
shift
case $base in
    http://?* | https://?*) ;;
    *) echo "smoke-test.sh: the address must start with http:// or https://, got '$base'" >&2; usage ;;
esac

insecure=""
dossier=""
legislature=""
listed=""
while [ $# -gt 0 ]; do
    case $1 in
        --insecure) insecure="--insecure" ;;
        --listed) listed=1 ;;
        --dossier) [ $# -ge 2 ] || usage; dossier=$2; shift ;;
        --legislature) [ $# -ge 2 ] || usage; legislature=$2; shift ;;
        *) echo "smoke-test.sh: unknown argument '$1'" >&2; usage ;;
    esac
    shift
done

command -v curl >/dev/null 2>&1 || { echo "smoke-test.sh: curl is not installed" >&2; exit 2; }

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
body=$work/body
headers=$work/headers
checks=0
failed=0

# fetch PATH: the status into $status ("000" when no complete answer came), the body and the headers into their
# files, which are emptied first: what is read after a failed request is never the answer to an earlier one.
fetch() {
    : >"$body"
    : >"$headers"
    # shellcheck disable=SC2086  # $insecure is one flag or nothing
    status=$(curl --silent --max-time 60 $insecure --output "$body" --dump-header "$headers" --write-out '%{http_code}' "$base$1") || status=000
}

pass() { checks=$((checks + 1)); echo "ok   $1"; }
fail() { checks=$((checks + 1)); failed=$((failed + 1)); echo "FAIL $1  $2"; }

# page PATH STATUS [TEXT]: the answer has that status and, when a text is given, contains it.
page() {
    fetch "$1"
    if [ "$status" = 000 ]; then
        fail "$1" "no answer (no connection, a certificate that is not accepted, or nothing complete within 60 s)"
    elif [ "$status" != "$2" ]; then
        fail "$1" "status $status (expected $2)"
    elif [ -n "${3-}" ] && ! grep -q -F -- "$3" "$body"; then
        fail "$1" "the answer does not contain \"$3\""
    else
        pass "$1"
    fi
}

page /healthz 200 "ok"
page / 200 "<h1>See how a Belgian bill changed</h1>"

# One static file, by the name the start page gives it (in public mode that name carries a digest).
sheet=$(grep -o '/static/[^"]*\.css' "$body" | head -n 1 || true)
if [ -n "$sheet" ]; then
    page "$sheet" 200
elif [ "$status" = 000 ]; then
    fail "/static/" "no answer from the start page, which names the style sheet"
else
    fail "/static/" "the start page names no style sheet"
fi

page /search/ 200 "Search titles and texts"
page /topics/ 200 "<h1>Topics</h1>"
page /members/ 200 "<h1>Members</h1>"
page /changes/ 200 "Recent changes"
page /changes/latest/ 200
page /downloads/ 200 "Data and downloads"
page /downloads/dossiers.csv 200 "legislature"
page /corrections/ 200 "<h1>Corrections</h1>"
page /about/ 200 "<h1>About</h1>"
page /report/ 200 "Report an error"
page /api/v1/ 200 '"'
page /review/login/ 200 "csrfmiddlewaretoken"
page /this-page-does-not-exist/ 404

if [ -n "$dossier" ]; then
    page "/d/$dossier/" 200 "$dossier"
    page "/api/v1/dossiers/$dossier/" 200 "$dossier"
fi
if [ -n "$legislature" ]; then
    page "/overview/$legislature/" 200
    page "/api/v1/legislatures/$legislature/dossiers/" 200 '"'
fi

# Whether search engines are told to stay out. A download is asked for too: only a header can say it there.
for path in / /downloads/dossiers.csv; do
    fetch "$path"
    count=$(grep -c -i "^X-Robots-Tag: *noindex" "$headers" || true)
    if [ "$status" = 000 ]; then
        fail "search engines $path" "no answer"
    elif [ "$status" != 200 ]; then
        fail "search engines $path" "status $status (expected 200)"
    elif [ -n "$listed" ] && [ "$count" != 0 ]; then
        fail "search engines $path" "told to stay out (SEARCH_ENGINES is not 1)"
    elif [ -z "$listed" ] && [ "$count" != 1 ]; then
        fail "search engines $path" "not told to stay out (SEARCH_ENGINES is 1, or the header is lost; --listed when that is meant)"
    else
        pass "search engines $path"
    fi
done
fetch /robots.txt
if [ "$status" = 000 ]; then
    fail /robots.txt "no answer"
elif [ "$status" != 200 ]; then
    fail /robots.txt "status $status (expected 200)"
elif [ -z "$listed" ] && grep -q -i -E '^(Disallow: */|Sitemap:)' "$body"; then
    fail /robots.txt "blocks pages or names a sitemap: a search engine never reads the header on a page it may not ask for"
elif [ -n "$listed" ] && ! grep -q '^Sitemap:' "$body"; then
    fail /robots.txt "names no sitemap"
else
    pass /robots.txt
fi

case $base in
    https://*)
        # Public mode: the feeds need SITE_URL, which public mode requires, and every page carries these headers once.
        page /changes/feed/ 200 "<feed"
        fetch /
        for name in Strict-Transport-Security X-Content-Type-Options Content-Security-Policy Referrer-Policy; do
            count=$(grep -c -i "^$name:" "$headers" || true)
            if [ "$count" = 1 ]; then
                pass "header $name"
            else
                fail "header $name" "sent $count times on the start page (expected once)"
            fi
        done
        ;;
    *)
        echo "skip /changes/feed/ and the security headers: asked for on an https address only (public mode)"
        ;;
esac

if [ "$failed" -gt 0 ]; then
    echo "$failed of $checks checks failed at $base"
    exit 1
fi
echo "All $checks checks passed at $base"
