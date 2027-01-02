#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $# != 3 ]]; then
    echo 'Usage: bash scripts/reconstruction/test-seed.sh PRIVATE_FIXTURE_JSON LAB_WORK_DIR NEW_EVIDENCE_DIR' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
repo=$(git -C "$here" rev-parse --show-toplevel)
fixture=$(realpath -e -- "$1")
work_root=$(realpath -e -- "$2")
[[ -f "$fixture" && -d "$work_root" && "$work_root" != / && "$work_root" != "$repo" ]]
[[ "$(stat -c %d "$repo")" == "$(stat -c %d "$work_root")" ]]
[[ "$(realpath -m -- "$3")" != "$repo"/* ]]
mkdir -- "$3"
evidence=$(realpath -e -- "$3")
runtime=$(mktemp -d "$work_root/jjparallel-dt.XXXXXXXX")
prefix=${runtime##*/}
app=
db=
volume=
cleanup() {
    local rc=$? cleanup_ok=true
    trap - EXIT
    set +e
    if [[ -n "$app" ]]; then docker rm -fv "$app" >/dev/null || cleanup_ok=false; fi
    if [[ -n "$db" ]]; then docker rm -fv "$db" >/dev/null || cleanup_ok=false; fi
    if [[ -n "$volume" ]]; then docker volume rm "$volume" >/dev/null || cleanup_ok=false; fi
    if [[ "${runtime%/*}" == "$work_root" && "${runtime##*/}" =~ ^jjparallel-dt\.[A-Za-z0-9]{8}$ ]]; then rm -rf -- "$runtime"; else cleanup_ok=false; fi
    if [[ -e "$runtime" ]]; then cleanup_ok=false; fi
    printf 'exit=%s cleanup=%s prefix=%s\n' "$rc" "$cleanup_ok" "$prefix" | tee "$evidence/runtime-result.txt"
    [[ "$cleanup_ok" == true ]] || rc=1
    exit "$rc"
}
trap cleanup EXIT
mkdir "$runtime"/{source,assets,socket,input}
chmod 0777 "$runtime/socket"
git -C "$repo" archive HEAD | tar -xf - -C "$runtime/source"
for path in scripts/reconstruction/settings_local.py scripts/reconstruction/check-blobdb.py ietf/meeting/management/commands/seed_reconstruction.py ietf/meeting/test_seed_reconstruction.py; do
    cp "$repo/$path" "$runtime/source/$path"
done
cp "$repo/scripts/reconstruction/settings_local.py" "$runtime/source/ietf/settings_local.py"
cp "$repo/scripts/reconstruction/seed-inventory.json" "$runtime/input/seed-inventory.json"
cp "$fixture" "$runtime/input/private.json"
printf '%s  %s\n' 223085e4cf89381602ea5588790be67471338e5e6807c03a41ce45384b4ca11c \
  "$runtime/input/private.json" | sha256sum --check >"$evidence/private-fixture-check.txt"
openssl rand -hex -out "$runtime/input/secret" 48
volume=$(docker volume create --label "t168-proof=$prefix" "$prefix-db")
db_args=(run -d --name "$prefix-db" --label "t168-proof=$prefix" --network none --memory 2g
    --mount "type=volume,src=$volume,dst=/var/lib/postgresql/data"
    --mount "type=bind,src=$runtime/socket,dst=/socket"
    sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8
    postgres -c listen_addresses= -c unix_socket_directories=/socket)
db=$(docker "${db_args[@]}")
app_args=(run -d --name "$prefix-test" --label "t168-proof=$prefix" --network none --memory 2g
    --mount "type=bind,src=$runtime/source,dst=/workspace,readonly"
    --mount "type=bind,src=$runtime/assets,dst=/assets"
    --mount "type=bind,src=$runtime/socket,dst=/socket,readonly"
    --mount "type=bind,src=$runtime/input,dst=/input,readonly"
    --workdir /workspace -e DJANGO_SETTINGS_MODULE=ietf.settings
    -e DT_ORIGIN=http://127.0.0.1:18080 -e "DT_SITE_NAME=Disposable seed verification"
    -e DT_DATA_ROOT=/assets -e DT_DB_SOCKET=/socket -e DT_DB_PORT=5432
    -e DT_DB_NAME=datatracker -e DT_DB_USER=django -e DT_BLOB_DB_NAME=reconstruction_blobdb
    -e PYTHONDONTWRITEBYTECODE=1
    sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f sleep infinity)
app=$(docker "${app_args[@]}")
wait_for_db() {
    for attempt in {1..45}; do
        if docker exec "$db" pg_isready -h /socket -U django -d datatracker >/dev/null 2>&1; then break; fi
        sleep 2
    done
    docker exec "$db" pg_isready -h /socket -U django -d datatracker
}
wait_for_db
docker exec "$db" createdb -h /socket -U django reconstruction_blobdb
django() {
    timeout 150 docker exec "$app" bash -ec 'export DT_FIXTURE_DJANGO_SECRET="$(< /input/secret)"; exec python -u -m django "$@"' django "$@"
}
docker exec "$app" bash docker/scripts/app-create-dirs.sh >"$evidence/native-directories.log"
rc=0
django check >"$evidence/check-first.log" 2>&1 || rc=$?
if ((rc)); then grep -q 'datatracker.E0022' "$evidence/check-first.log"; fi
django check >"$evidence/check.log" 2>&1
django migrate --noinput >"$evidence/migrate.log" 2>&1
django migrate blobdb --database=blobdb --noinput >"$evidence/blob-migrate.log" 2>&1
django migrate blobdb --database=blobdb --check --noinput >"$evidence/blob-migrate-check.log" 2>&1
printf 'Running recorded scope preview\n'
rc=0
django seed_reconstruction /input/seed-inventory.json --document-fixture /input/private.json --without-identities >"$evidence/recorded-scope-preview.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$evidence/recorded-scope-preview.exit"
sed -n '1,4p' "$evidence/recorded-scope-preview.log"
if ((rc == 0)); then
    seed_args=(seed_reconstruction /input/seed-inventory.json --document-fixture /input/private.json --without-identities --apply)
    django "${seed_args[@]}" >"$evidence/recorded-seed-first.json" 2>"$evidence/recorded-seed-first.stderr"
    django "${seed_args[@]}" >"$evidence/recorded-seed-second.json" 2>"$evidence/recorded-seed-second.stderr"
    jq -e '.applied and .identities_skipped and .changes == {}' "$evidence/recorded-seed-second.json" >/dev/null
else
    exit "$rc"
fi
printf 'Running native isolated seed integration tests\n'
django shell -c 'import sys, unittest; suite=unittest.defaultTestLoader.loadTestsFromName("ietf.meeting.test_seed_reconstruction"); sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())' |& tee "$evidence/tests.log"
blob_check() {
    timeout 60 docker exec -e "DT_BLOB_PROOF_PHASE=$1" "$app" bash -ec '
        export DT_FIXTURE_DJANGO_SECRET="$(< /input/secret)"
        exec python -u -m django shell -c "exec(open(\"scripts/reconstruction/check-blobdb.py\").read())"
    '
}
blob_check write >"$evidence/blob-before-restart.json" 2>"$evidence/blob-before-restart.stderr"
docker stop --time 15 "$app" >"$evidence/app-stop.log"
docker restart --time 30 "$db" >"$evidence/db-restart.log"
wait_for_db
docker start "$app" >"$evidence/app-start.log"
django "${seed_args[@]}" >"$evidence/recorded-seed-post-restart.json" 2>"$evidence/recorded-seed-post-restart.stderr"
jq -e '.applied and .identities_skipped and .changes == {}' "$evidence/recorded-seed-post-restart.json" >/dev/null
blob_check restart >"$evidence/blob-after-restart.json" 2>"$evidence/blob-after-restart.stderr"
cmp "$evidence/blob-before-restart.json" "$evidence/blob-after-restart.json"
