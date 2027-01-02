#!/usr/bin/env bash
# Maintains a private disposable checkpoint. Never use an existing volume.
set -euo pipefail
umask 077
if [[ $# != 4 ]]; then
    echo 'Usage: bash scripts/reconstruction/verify-mcp503.sh PRIVATE_PACKAGE_DIR PRIVATE_FIXTURE_JSON LAB_WORK_DIR NEW_EVIDENCE_DIR' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repo=$(git -C "$here" rev-parse --show-toplevel)
package=$(realpath -e -- "$1")
fixture=$(realpath -e -- "$2")
work_root=$(realpath -e -- "$3")
[[ -d "$package" && -f "$fixture" && -d "$work_root" && "$work_root" != / && "$work_root" != "$repo" ]]
# Keep the clean cache on the same filesystem as the source checkout.
[[ "$(stat -c %d "$repo")" == "$(stat -c %d "$work_root")" ]]
[[ "$(realpath -m -- "$4")" != "$repo"/* ]]
mkdir -- "$4"
evidence=$(realpath -e -- "$4")
root=$(mktemp -d -- "$work_root/jjparallel-dt.XXXXXXXX")
runtime=$root/runtime
mkdir "$runtime"
mkdir "$runtime"/{source,assets,input,socket,npm-cache}
chmod 0777 "$runtime/socket"
pin=3c2e694501f4e159ea3241ed37180eaedce45747
start_head=$(git -C "$repo" rev-parse HEAD)
tool_image=sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f
db_image=sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8
label=${root##*/}
app=$label-app
db=$label-db
volume=$label-data
phase=preflight
stable=${DT_STABLE_PROOF:-0}
[[ "$stable" == 0 || "$stable" == 1 ]]
editor_mount=()
editor_source=${DT_EDITOR_BUILD_DIR:-}
owned_app=
owned_db=
owned_volume=

cleanup() {
    local rc=$? cleanup_ok=true
    trap - EXIT
    set +e
    if [[ -n "$owned_app" ]]; then docker rm -fv "$owned_app" >/dev/null || cleanup_ok=false; fi
    if [[ -n "$owned_db" ]]; then docker rm -fv "$owned_db" >/dev/null || cleanup_ok=false; fi
    if [[ -n "$owned_volume" ]]; then docker volume rm "$owned_volume" >/dev/null || cleanup_ok=false; fi
    docker ps -a --filter "label=t168-proof=$label" --format '{{.ID}}' >"$evidence/remaining-containers"
    docker volume ls --filter "label=t168-proof=$label" --format '{{.Name}}' >"$evidence/remaining-volumes"
    if [[ -s "$evidence/remaining-containers" || -s "$evidence/remaining-volumes" ]]; then cleanup_ok=false; fi
    if [[ "${root%/*}" == "$work_root" && "${root##*/}" =~ ^jjparallel-dt\.[A-Za-z0-9]{8}$ ]]; then
        rm -rf -- "$root"
    else
        cleanup_ok=false
    fi
    if [[ -e "$root" ]]; then cleanup_ok=false; fi
    git -C "$repo" status --porcelain=v1 >"$evidence/source-after.status"
    git -C "$repo" diff --binary | sha256sum >"$evidence/source-after.diff.sha256"
    local source_preserved=false
    if cmp -s "$evidence/source-before.status" "$evidence/source-after.status" &&
       cmp -s "$evidence/source-before.diff.sha256" "$evidence/source-after.diff.sha256" &&
       [[ "$(git -C "$repo" rev-parse HEAD)" == "$start_head" ]]; then source_preserved=true; fi
    if [[ "$cleanup_ok" != true || "$source_preserved" != true ]]; then rc=1; fi
    jq -n --arg phase "$phase" --argjson exit_code "$rc" --argjson cleanup "$cleanup_ok" \
        --argjson source_preserved "$source_preserved" \
        '{last_phase:$phase,exit_code:$exit_code,cleanup_verified:$cleanup,original_source_preserved:$source_preserved,host_ports_published:false}' >"$evidence/runtime-result.json"
    printf 'Phase %s, exit %s, cleanup %s, source preserved %s\n' "$phase" "$rc" "$cleanup_ok" "$source_preserved"
    exit "$rc"
}
trap cleanup EXIT

logged() {
    local name=$1 rc=0
    shift
    phase=$name
    printf 'Running %s\n' "$name"
    "$@" >"$evidence/$name.stdout" 2>"$evidence/$name.stderr" || rc=$?
    printf '%s\n' "$rc" >"$evidence/$name.exit"
    return "$rc"
}

git -C "$repo" status --porcelain=v1 >"$evidence/source-before.status"
git -C "$repo" diff --binary | sha256sum >"$evidence/source-before.diff.sha256"
git -C "$repo" archive "$pin" | tar -xf - -C "$runtime/source"
cp "$here/settings_local.py" "$runtime/source/ietf/settings_local.py"
cp "$fixture" "$runtime/input/prepared-native-fixture.json"
printf '%s  %s\n' 223085e4cf89381602ea5588790be67471338e5e6807c03a41ce45384b4ca11c \
    "$runtime/input/prepared-native-fixture.json" | sha256sum --check >"$evidence/fixture-check.txt"
cp "$here/source-build-inputs.sha256" "$runtime/input/source-build-inputs.sha256"
cp "$here/probe-mcp503.sh" "$runtime/input/probe.sh"
if [[ "$stable" == 1 ]]; then
    cp "$here/seed-inventory.json" "$runtime/input/seed-inventory.json"
    cp "$repo/ietf/meeting/management/commands/seed_reconstruction.py" \
        "$runtime/source/ietf/meeting/management/commands/"
fi
if [[ "${DT_FICTIONAL_BROWSER_PROOF:-0}" == 1 ]]; then
    [[ "$stable" == 1 ]]
    cp "$here/seed-fictional-browser.py" "$runtime/input/seed-fictional-browser.py"
fi
if [[ "${DT_REFERENCE_PROOF:-0}" == 1 ]]; then
    cp "$here/check-role-references.py" "$runtime/input/check-role-references.py"
    for file in ietf/meeting/views.py ietf/templates/base/menu_user.html ietf/templates/registration/password_reset_email.txt; do
        cp "$repo/$file" "$runtime/source/$file"
    done
fi
if [[ "${DT_EDITOR_REGRESSION_PROOF:-0}" == 1 || "${DT_MINUTES_GUARD_PROOF:-0}" == 1 ]]; then
    cp "$here/editor-test-settings.py" "$runtime/source/ietf/reconstruction_test_settings.py"
    cp "$here/check-editor-regressions.py" "$runtime/input/check-editor-regressions.py"
fi
if [[ "${DT_MINUTES_GUARD_PROOF:-0}" == 1 ]]; then
    for file in ietf/doc/storage.py ietf/meeting/{minutes_guard,minutes_replacement,test_minutes_guard,test_minutes_replacement,urls,utils,views}.py; do
        cp "$repo/$file" "$runtime/source/$file"
    done
fi
if [[ -n "$editor_source" ]]; then
    [[ "$stable" == 1 ]]
    editor_source=$(realpath -e -- "$editor_source")
    initializer=ex3.5-grid-editor-dtls/cmd/grid-nvim-sidecar/src/document-initializer.mjs
    [[ -x "$editor_source/grid-editor" && -f "$editor_source/$initializer" ]]
    cp "$here/check-grid-editor.py" "$runtime/input/check-grid-editor.py"
    openssl rand -hex -out "$runtime/input/editor-token" 48
    editor_mount=(--mount "type=bind,src=$editor_source,dst=/editor-build,readonly")
fi
# Verify the pinned archive before parsing its members or extracting anything.
(cd "$package" && printf '%s  %s\n' b3f010085926a28224a96cc9620a9423b9f856c258c62e836b4766c22684f1f8 materials.tar | sha256sum --check) >"$evidence/archive-check.txt"
tar -tf "$package/materials.tar" | sort >"$runtime/input/archive-list"
awk '{print $2}' "$here/materials.sha256" | sort | cmp - "$runtime/input/archive-list"
tar -tvf "$package/materials.tar" | awk 'substr($1,1,1)!="-" {bad=1} END {exit bad || NR!=3}'

owned_app=$(docker run -d --name "$app" --label "t168-proof=$label" --network bridge \
    --memory 3g --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:mode=1777 \
    --mount "type=bind,src=$runtime/source,dst=/workspace" \
    --mount "type=bind,src=$runtime/assets,dst=/assets" \
    --mount "type=bind,src=$runtime/socket,dst=/socket,readonly" \
    --mount "type=bind,src=$runtime/input,dst=/input,readonly" \
    --mount "type=bind,src=$runtime/npm-cache,dst=/npm-cache" \
    "${editor_mount[@]}" \
    --workdir /workspace -e DJANGO_SETTINGS_MODULE=ietf.settings \
    -e DT_ORIGIN=http://127.0.0.1:18080 -e "DT_SITE_NAME=Disposable MCP 503 proof" -e DT_DATA_ROOT=/assets \
    -e DT_DB_SOCKET=/socket -e DT_DB_PORT=5432 -e DT_DB_NAME=datatracker -e DT_DB_USER=django \
    -e PYTHONDONTWRITEBYTECODE=1 "$tool_image" sleep infinity)
logged build-input-before docker exec "$app" sha256sum --check /input/source-build-inputs.sha256
logged npm-ci timeout 240 docker exec "$app" bash -ec '
    touch /tmp/t168-npm-user /tmp/t168-npm-global
    exec npm ci --userconfig=/tmp/t168-npm-user --globalconfig=/tmp/t168-npm-global --cache=/npm-cache --no-audit --no-fund --fetch-retries=0 --fetch-timeout=30000'
docker network disconnect bridge "$app"
[[ "$(docker inspect "$app" --format '{{len .NetworkSettings.Networks}}')" == 0 ]]
logged vite-build timeout 180 docker exec "$app" npm run build
logged parcel-build timeout 180 docker exec "$app" npm run legacy:build
logged build-input-after docker exec "$app" sha256sum --check /input/source-build-inputs.sha256

if docker volume inspect "$volume" >/dev/null 2>&1; then
    echo 'Refusing a pre-existing database volume' >&2
    exit 1
fi
owned_volume=$(docker volume create --label "t168-proof=$label" "$volume")
owned_db=$(docker run -d --name "$db" --label "t168-proof=$label" --network none --memory 2g \
    --mount "type=volume,src=$volume,dst=/var/lib/postgresql/data" \
    --mount "type=bind,src=$runtime/socket,dst=/socket" "$db_image" \
    postgres -c listen_addresses= -c unix_socket_directories=/socket)
docker inspect "$app" "$db" --format '{{.Name}} network={{.HostConfig.NetworkMode}} attachments={{len .NetworkSettings.Networks}} published={{json .HostConfig.PortBindings}}' >"$evidence/isolation.txt"
database_ready() {
    for attempt in {1..45}; do
        if docker exec "$db" pg_isready -h /socket -U django -d datatracker 2>/dev/null; then return; fi
        sleep 2
    done
    return 1
}
logged database-ready database_ready
query() {
    docker exec -i "$db" psql -X -h /socket -U django -d datatracker -qAt -v ON_ERROR_STOP=1 <"$1"
}
logged fixture-preflight query "$here/preflight.sql"
jq -e '.fixture_pk_clear and .stable_keys_clear' "$evidence/fixture-preflight.stdout" >/dev/null
openssl rand -hex -out "$runtime/input/secret" 48
django() {
    timeout 150 docker exec "$app" bash -ec 'export DT_FIXTURE_DJANGO_SECRET="$(< /input/secret)"; exec python -u -m django "$@"' django "$@"
}
logged native-directories docker exec "$app" bash docker/scripts/app-create-dirs.sh
if ! logged native-check-first django check --database default --verbosity 2; then
    grep -q 'datatracker.E0022' "$evidence/native-check-first.stderr"
    if grep -oE 'datatracker\.E[0-9]+' "$evidence/native-check-first.stderr" | grep -qv '^datatracker.E0022$'; then exit 1; fi
fi
logged native-check-clean django check --database default --verbosity 2
grep -q 'System check identified no issues' "$evidence/native-check-clean.stdout"
logged migrate-plan django migrate --plan --noinput
grep -E '^[a-z_]+\.[0-9]' "$evidence/migrate-plan.stdout" | cmp - <(printf '%s\n' meeting.0022_grid_editor_minutes)
logged migrate django migrate --noinput
logged migrate-complete django migrate --check --noinput

logged native-state-id django shell --verbosity 0 -c 'from ietf.doc.models import State; print(State.objects.get(type_id="reuse_policy", slug="single").pk)'
state_id=$(< "$evidence/native-state-id.stdout")
[[ "$state_id" =~ ^[0-9]+$ ]]
phase=fixture-storage-state
jq --argjson state "$state_id" 'map(
  if .model=="doc.document" and .fields.type=="slides" then .fields.states=[$state]
  else . end
)' "$runtime/input/prepared-native-fixture.json" >"$runtime/input/native-fixture.json"
jq -e --argjson state "$state_id" '
  length==9 and ([.[] | select(.model=="doc.document" and .fields.type=="slides")|.fields.states] == [[$state],[$state]])
' "$runtime/input/native-fixture.json" >/dev/null
jq -r '.[] | select(.model=="doc.document" and .fields.type=="slides")|.fields.name' \
    "$runtime/input/native-fixture.json" >"$evidence/slides-with-exact-source-reuse-policy.txt"
state_query() { query "$here/material-states.sql"; }

phase=material-restore
tar -xf "$package/materials.tar" --directory "$runtime/assets" --no-same-owner --no-same-permissions
(cd "$runtime/assets" && sha256sum --check "$here/materials.sha256") >"$evidence/restored-material-hashes.txt"
cp "$here/materials.sha256" "$runtime/input/files.sha256"
load_fixture() {
    local pass=$1
    if [[ "$stable" == 1 ]]; then
        logged "seed-$pass" django seed_reconstruction /input/seed-inventory.json \
            --document-fixture /input/prepared-native-fixture.json --without-identities --apply
        if [[ "$pass" == first ]]; then
            jq -e '.applied and .identities_skipped and
                .changes == {"doc.document":3,"group.group":21,"group.groupfeatures":2,
                  "meeting.meeting":6,"meeting.session":1,"meeting.sessionpresentation":3,
                  "name.meetingtypename":1}' "$evidence/seed-$pass.stdout" >/dev/null
        else
            jq -e '.applied and .identities_skipped and .changes == {}' "$evidence/seed-$pass.stdout" >/dev/null
        fi
    else
        logged "loaddata-$pass" django loaddata /input/native-fixture.json
        grep -q 'Installed 9 object(s)' "$evidence/loaddata-$pass.stdout"
    fi
}
load_fixture first
logged first-snapshot query "$here/snapshot.sql"
logged first-storage-states state_query
[[ "$(wc -l <"$evidence/first-storage-states.stdout")" == 2 ]]
[[ "$(grep -Fc '|reuse_policy|single' "$evidence/first-storage-states.stdout")" == 2 ]]
jq -e --argjson stable "$stable" --slurpfile before "$evidence/fixture-preflight.stdout" '
  . as $after | ($before[0].counts) as $old |
  (.counts.groups==$old.groups+1+$stable*20) and (.counts.meetings==$old.meetings+1+$stable*5) and
  (.counts.sessions==$old.sessions+1) and (.counts.documents==$old.documents+3) and
  (.counts.associations==$old.associations+3) and
  ([.documents[]|[.type,.owner,.rev]]|sort)==[["minutes","cswg","00"],["slides","cswg","00"],["slides","cswg","00"]] and
  ([.associations[]|[.meeting,.group,.purpose,.revision,.order]]) ==
    [["mcp-503-cswg-workshop-status","cswg","regular","00",0],
     ["mcp-503-cswg-workshop-status","cswg","regular","00",1],
     ["mcp-503-cswg-workshop-status","cswg","regular","00",2]]
' "$evidence/first-snapshot.stdout" >/dev/null
load_fixture second
logged second-snapshot query "$here/snapshot.sql"
cmp "$evidence/first-snapshot.stdout" "$evidence/second-snapshot.stdout"
logged second-storage-states state_query
cmp "$evidence/first-storage-states.stdout" "$evidence/second-storage-states.stdout"
serve() {
    docker exec -d "$app" bash -ec 'export DT_FIXTURE_DJANGO_SECRET="$(< /input/secret)"; exec python -u -m django runserver 127.0.0.1:18080 --noreload --nothreading >/tmp/t168-server.log 2>&1'
}
editor_proof() {
    local step=$1
    docker exec -d "$app" bash -ec '
        exec /editor-build/grid-editor --listen 127.0.0.1:3000 --data-root /assets/editor-proof \
            --credential-file /input/editor-token --initializer-script "$1" >/tmp/t168-editor.log 2>&1
    ' editor "/editor-build/$initializer"
    for attempt in {1..30}; do
        if docker exec "$app" curl -fs --max-time 2 -o /dev/null http://127.0.0.1:3000/; then
            timeout 150 docker exec -e "DT_EDITOR_PROOF_PHASE=$step" "$app" bash -ec '
                export DT_FIXTURE_DJANGO_SECRET="$(< /input/secret)"
                exec python -u -m django shell -c "exec(open(\"/input/check-grid-editor.py\").read())"
            '
            return
        fi
        sleep 1
    done
    return 1
}
serve
if ! logged http-routes timeout 90 docker exec "$app" bash /input/probe.sh; then
    docker exec "$app" tail -60 /tmp/t168-server.log >"$evidence/server-tail.txt" || true
    exit 1
fi
docker exec "$app" tail -40 /tmp/t168-server.log >"$evidence/server-tail.txt"
if [[ "${DT_BROWSER_PROOF:-0}" == 1 ]]; then
    logged chromium-downloads node "$here/check-mcp503-browser.cjs" "$app" "$runtime" "$here/materials.sha256" "$stable" "$runtime/input/prepared-native-fixture.json"
fi
if [[ -n "$editor_source" ]]; then logged editor-initial editor_proof initial; fi
logged after-http-snapshot query "$here/snapshot.sql"
cmp "$evidence/second-snapshot.stdout" "$evidence/after-http-snapshot.stdout"
logged after-http-storage-states state_query
cmp "$evidence/second-storage-states.stdout" "$evidence/after-http-storage-states.stdout"
(cd "$runtime/assets" && sha256sum --check "$here/materials.sha256") >"$evidence/material-hashes-after-http.txt"

logged stop-owned-app docker stop "$owned_app"
logged restart-owned-db docker restart "$owned_db"
logged restart-db-ready database_ready
logged restart-owned-app docker start "$owned_app"
[[ "$(docker inspect "$owned_app" --format '{{len .NetworkSettings.Networks}}')" == 0 ]]
logged restart-migrate-check django migrate --check --noinput
if [[ "$stable" == 1 ]]; then load_fixture post-restart; fi
if [[ -n "$editor_source" ]]; then logged editor-restart editor_proof restart; fi
serve
logged after-restart-http timeout 90 docker exec "$app" bash /input/probe.sh
cmp "$evidence/http-routes.stdout" "$evidence/after-restart-http.stdout"
logged after-restart-snapshot query "$here/snapshot.sql"
cmp "$evidence/second-snapshot.stdout" "$evidence/after-restart-snapshot.stdout"
logged after-restart-states state_query
cmp "$evidence/second-storage-states.stdout" "$evidence/after-restart-states.stdout"
(cd "$runtime/assets" && sha256sum --check "$here/materials.sha256") >"$evidence/material-hashes-after-restart.txt"
if [[ "${DT_FICTIONAL_BROWSER_PROOF:-0}" == 1 ]]; then
    logged fictional-history-seed django shell -c 'exec(open("/input/seed-fictional-browser.py").read())'
    mkdir "$runtime/fictional-browser"
    logged fictional-history-browser node "$here/check-mcp503-browser.cjs" "$app" "$runtime/fictional-browser" \
        "$here/materials.sha256" "$stable" "$runtime/input/prepared-native-fixture.json" \
        "$runtime/assets/media/reconstruction-fictional-browser.json"
fi
if [[ "${DT_REFERENCE_PROOF:-0}" == 1 ]]; then
    logged role-reference-audit django shell -c 'exec(open("/input/check-role-references.py").read())'
fi
if [[ "${DT_EDITOR_REGRESSION_PROOF:-0}" == 1 ]]; then
    logged editor-regressions django shell --settings=ietf.reconstruction_test_settings \
        -c 'exec(open("/input/check-editor-regressions.py").read())'
fi
if [[ "${DT_MINUTES_GUARD_PROOF:-0}" == 1 ]]; then
    logged minutes-guard django shell --settings=ietf.reconstruction_test_settings \
        -c '
legacy = "ietf.meeting.tests_views.MaterialsTests."
test_modules = ["ietf.meeting.test_minutes_guard", "ietf.meeting.test_minutes_replacement"] + [
    legacy + name for name in (
        "test_upload_minutes_agenda",
        "test_upload_minutes_agenda_apply_to_all_covers_scheduled_sessions_only",
        "test_shared_agenda_or_minutes_can_be_revised_or_replaced",
        "test_taking_back_own_agenda_or_minutes_gives_other_sessions_copies",
        "test_upload_minutes_agenda_unscheduled",
        "test_upload_minutes_agenda_interim",
        "test_upload_narrativeminutes",
    )
]
exec(open("/input/check-editor-regressions.py").read())
'
fi
phase=complete
