#!/usr/bin/env bash
set -euo pipefail
umask 077
out=$(mktemp -d)
trap 'rm -rf -- "$out"' EXIT
base=http://127.0.0.1:18080
meeting=mcp-503-cswg-workshop-status
session=/meeting/$meeting/session/cswg

ready=false
for attempt in {1..30}; do
    if curl -fs --max-time 3 -o /dev/null "$base/health/"; then ready=true; break; fi
    sleep 1
done
[[ "$ready" == true ]]

fetch() {
    local route=$1 key=$2 accept=$3 status
    status=$(curl --silent --show-error --max-time 12 -H "Accept: $accept" \
        -D "$out/$key.headers" -o "$out/$key.body" -w '%{http_code}' "$base$route")
    printf '%s\t%s\n' "$status" "$route"
    [[ "$status" == 200 ]]
}

fetch "$session" session text/html
while read -r expected relative; do
    file=${relative##*/}
    name=${file%-00.*}
    doc=/doc/$name/
    material=/meeting/$meeting/materials/$file
    fetch "$doc" "$name-page" text/html
    grep -qi '^Content-Type: text/html' "$out/$name-page.headers"
    grep -Fq "$name" "$out/$name-page.body"
    grep -Fq "href=\"$doc\"" "$out/session.body"

    if [[ "$file" == *.pdf ]]; then
        accept=application/pdf
        grep -zEq "<a[^>]+href=\"$material\"[^>]*[[:space:]]download([[:space:]>])" "$out/$name-page.body"
        printf 'download attribute\t%s\n' "$doc"
    else
        accept=text/markdown
    fi
    fetch "$material" "$name-file" "$accept"
    grep -qi "^Content-Type: $accept" "$out/$name-file.headers"
    tr -d '\r' <"$out/$name-file.headers" | grep -Fxiq "Content-Disposition: inline; filename=\"$file\""
    actual=$(sha256sum "$out/$name-file.body")
    [[ "${actual%% *}" == "$expected" ]]
    cmp "$out/$name-file.body" "/assets/$relative"
    printf 'exact bytes\t%s\t%s\t%s\n' "$file" "$(wc -c <"$out/$name-file.body")" "$expected"
done </input/files.sha256
