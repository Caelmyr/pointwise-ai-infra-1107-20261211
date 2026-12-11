#!/usr/bin/env bash
# Reproducible FiberBath task rehearsal using separate CLI processes.
#
# Covers:
#   1. exact residual loop-gap reports for calm / loop / weighted;
#   2. shift permission (calm rejected, loop opens a rising direction shift);
#   3. the one-cartridge main lot strategy and who delivers/waits;
#   4. the independent station: broken evidence rejected and retained,
#      cold process restart + cached frames at ticks 4 and 6, then issuance;
#   5. readback of trace, supplement and signed ticket after restart.
#
# Usage: bash scripts/rehearse.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/src"
export PYTHONDONTWRITEBYTECODE=1

MAIN_JOURNAL="$ROOT/state/rehearse.sqlite3"
STATION_JOURNAL="$ROOT/state/rehearse-station.sqlite3"
export MAIN_JOURNAL STATION_JOURNAL
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$ROOT/state"
rm -f "$MAIN_JOURNAL" "$MAIN_JOURNAL-"* "$STATION_JOURNAL" "$STATION_JOURNAL-"*

say() { printf '\n=== %s ===\n' "$*"; }

fb() { # journal, then exact fiberbath arguments
  python3 -m fiberbath --journal "$1" "${@:2}"
}

expect_failure() { # description, output-file, command...
  local description="$1" out="$2"; shift 2
  if "$@" >"$out" 2>&1; then
    echo "FATAL: $description unexpectedly succeeded" >&2
    cat "$out" >&2
    exit 1
  fi
  printf 'OK (rejected): %s -> %s\n' "$description" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("error",""))' "$out" 2>/dev/null || tail -1 "$out")"
}

say '1. Register the pellicle lot and the three survey documents'
fb "$MAIN_JOURNAL" register examples/lot.json
for name in calm loop weighted; do
  fb "$MAIN_JOURNAL" sweep pellicle "examples/$name.json" >/dev/null
done

say '2. Exact residual loop-gap reports (reduced fractions)'
echo '-- calm (expect mean [0,1], eligible false):'
fb "$MAIN_JOURNAL" loop pellicle calm | python3 -c 'import json,sys; r=json.load(sys.stdin); print([c["loop_difference"] for c in r["cycles"]], r["mean"], r["eligible"])'
echo '-- loop (expect [[4,1],[4,1]], mean [4,1], eligible true, rising):'
fb "$MAIN_JOURNAL" loop pellicle loop | python3 -c 'import json,sys; r=json.load(sys.stdin); print([c["loop_difference"] for c in r["cycles"]], r["mean"], r["eligible"], r["authorized_direction"])'
echo '-- weighted non-uniform widths (expect [[7,3],[7,3]], mean [7,3], eligible false):'
fb "$MAIN_JOURNAL" loop pellicle weighted | python3 -c 'import json,sys; r=json.load(sys.stdin); print([c["loop_difference"] for c in r["cycles"]], r["mean"], r["eligible"])'

say '3. Permission: calm cannot open a shift and must not occupy the slot'
cat >"$WORK/calm-open.json" <<'JSON'
{"id":"calm-shift","sweep":"calm","cartridge":"calm-cart","direction":"rising","operator":"duty-officer"}
JSON
expect_failure 'calm direct opening' "$WORK/calm.err" \
  fb "$MAIN_JOURNAL" open pellicle "$WORK/calm-open.json"
echo '-- shifts after rejected opening (expect []):'
fb "$MAIN_JOURNAL" inventory pellicle | python3 -c 'import json,sys; print(json.load(sys.stdin)["record_ids"]["shift"])'

say '4. Main lot: open the qualified rising (dry-base 0) class from loop'
cat >"$WORK/main-open.json" <<'JSON'
{"id":"rise-class","sweep":"loop","cartridge":"cartridge-rise-01","direction":"rising","operator":"duty-officer"}
JSON
fb "$MAIN_JOURNAL" open pellicle "$WORK/main-open.json" >"$WORK/main-shift.json"
python3 -c 'import json; s=json.load(open("'"$WORK"'/main-shift.json")); print("shift",s["id"],s["direction"],"digest",s["digest"][:16],"sweep_fp",s["opening"]["sweep_fingerprint"][:16])'

cat >"$WORK/damp-trace.json" <<'JSON'
{"id":"damp-run-1","job":"label-damp","subject":"damp-strip-alpha-1","gauge":"bench-h",
 "cartridge_digest":"PLACEHOLDER",
 "frames":[{"tick":0,"humidity":0,"optical":120},{"tick":2,"humidity":2,"optical":122},
           {"tick":4,"humidity":4,"optical":124},{"tick":6,"humidity":6,"optical":126},
           {"tick":8,"humidity":8,"optical":128},{"tick":10,"humidity":8,"optical":128},
           {"tick":12,"humidity":8,"optical":128}]}
JSON
cat >"$WORK/control-trace.json" <<'JSON'
{"id":"control-run-1","job":"label-control","subject":"control-strip-alpha-1","gauge":"bench-h",
 "cartridge_digest":"PLACEHOLDER",
 "frames":[{"tick":0,"humidity":0,"optical":200},{"tick":1,"humidity":3,"optical":203},
           {"tick":2,"humidity":5,"optical":205},{"tick":4,"humidity":5,"optical":205},
           {"tick":6,"humidity":5,"optical":205},{"tick":8,"humidity":5,"optical":205}]}
JSON
DIGEST="$(python3 -c 'import json; print(json.load(open("'"$WORK"'/main-shift.json"))["digest"])')"
python3 - "$WORK/damp-trace.json" "$WORK/control-trace.json" "$DIGEST" <<'PY'
import json, sys
for path in sys.argv[1:3]:
    doc = json.load(open(path))
    doc['cartridge_digest'] = sys.argv[3]
    with open(path, 'w') as handle:
        json.dump(doc, handle)
PY
fb "$MAIN_JOURNAL" record pellicle rise-class "$WORK/damp-trace.json" >/dev/null
fb "$MAIN_JOURNAL" record pellicle rise-class "$WORK/control-trace.json" >/dev/null

cat >"$WORK/damp-dispatch.json" <<'JSON'
{"id":"ticket-damp-01","office":"damp-desk","trace":"damp-run-1"}
JSON
cat >"$WORK/control-dispatch.json" <<'JSON'
{"id":"ticket-control-01","office":"lab","trace":"control-run-1"}
JSON
fb "$MAIN_JOURNAL" dispatch pellicle rise-class "$WORK/damp-dispatch.json" >"$WORK/damp-ticket.json"
fb "$MAIN_JOURNAL" dispatch pellicle rise-class "$WORK/control-dispatch.json" >"$WORK/control-ticket.json"

python3 - "$WORK/damp-ticket.json" "$WORK/control-ticket.json" <<'PY'
import json, sys, subprocess, os
journal = os.environ['MAIN_JOURNAL']
for path, office, inspector in (
        (sys.argv[1], 'damp-desk', 'damp-receiving'),
        (sys.argv[2], 'lab', 'lab-receiving')):
    ticket = json.load(open(path))
    body = {'office': office, 'digest': ticket['digest'], 'inspector': inspector}
    payload = path + '.ack.json'
    json.dump(body, open(payload, 'w'))
    subprocess.run(['python3', '-m', 'fiberbath', '--journal', journal,
                    'verify', 'pellicle', ticket['id'], payload], check=True)
    print('signed', ticket['id'], 'at', office)
PY

say '5. Duty board and the two custody desks: who got it, who waits and why'
fb "$MAIN_JOURNAL" board pellicle rise-class | python3 "$ROOT/scripts/board_summary.py"
for office in dry-desk damp-desk lab; do
  printf '{"office":"%s","shift":"rise-class"}\n' "$office" >"$WORK/office.json"
  echo "-- office-status $office:"
  fb "$MAIN_JOURNAL" office-status pellicle "$WORK/office.json" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(" specimens=",r["specimens"],"pending=",r["pending"],"accepted_by=",r["accepted_by"])'
done
echo '-- control label:'
fb "$MAIN_JOURNAL" label.txt pellicle ticket-control-01

say '6. Independent station: qualified rising cartridge + the [0,1,2,8]/[0,3,5,5] record'
fb "$STATION_JOURNAL" register examples/lot.json >/dev/null
fb "$STATION_JOURNAL" sweep pellicle examples/loop.json >/dev/null
cat >"$WORK/station-open.json" <<'JSON'
{"id":"ctrl-shift","sweep":"loop","cartridge":"cartridge-control-01","direction":"rising","operator":"station-operator"}
JSON
fb "$STATION_JOURNAL" open pellicle "$WORK/station-open.json" >"$WORK/station-shift.json"
SDIGEST="$(python3 -c 'import json; print(json.load(open("'"$WORK"'/station-shift.json"))["digest"])')"
cat >"$WORK/ctrl-raw.json" <<JSON
{"id":"ctrl-raw","job":"label-control","subject":"control-spec-A","gauge":"bench-h",
 "cartridge_digest":"$SDIGEST",
 "frames":[{"tick":0,"humidity":0,"optical":10},{"tick":1,"humidity":3,"optical":13},
           {"tick":2,"humidity":5,"optical":15},{"tick":8,"humidity":5,"optical":15}]}
JSON
fb "$STATION_JOURNAL" record pellicle ctrl-shift "$WORK/ctrl-raw.json" >/dev/null
cat >"$WORK/ctrl-dispatch-raw.json" <<'JSON'
{"id":"ctrl-ticket-raw","office":"lab","trace":"ctrl-raw"}
JSON
expect_failure 'broken evidence dispatch (gap ticks 2->8)' "$WORK/ctrl-reject.err" \
  fb "$STATION_JOURNAL" dispatch pellicle ctrl-shift "$WORK/ctrl-dispatch-raw.json"
echo '-- raw trace retained; parcels (expect []):'
fb "$STATION_JOURNAL" inventory pellicle | python3 -c 'import json,sys; r=json.load(sys.stdin)["record_ids"]; print("trace=",r["trace"],"parcel=",r["parcel"])'

say '7. Cold restart (fresh process) and backfill cached frames at ticks 4 and 6'
cat >"$WORK/cache.json" <<'JSON'
{"id":"cache-ticks-4-6","frames":[{"tick":4,"humidity":5,"optical":15},
                                   {"tick":6,"humidity":5,"optical":15}]}
JSON
fb "$STATION_JOURNAL" supplement pellicle ctrl-raw "$WORK/cache.json" >/dev/null
fb "$STATION_JOURNAL" supplements pellicle ctrl-raw | python3 -c '
import json,sys
v=json.load(sys.stdin)
q=v["ticket_qualification"]
print("merged ticks:", [f["tick"] for f in v["merged_frames"]])
print("stable:", q["stable"]["covered_interval"], "duration", q["stable"]["duration"], "passed", q["passed"])
print("motion:", q["motion"]["last_direction"], q["motion"]["last_distance"])'

cat >"$WORK/ctrl-dispatch-fixed.json" <<'JSON'
{"id":"ctrl-ticket","office":"lab","trace":"ctrl-raw"}
JSON
fb "$STATION_JOURNAL" dispatch pellicle ctrl-shift "$WORK/ctrl-dispatch-fixed.json" >"$WORK/ctrl-ticket.json"
python3 - "$WORK/ctrl-ticket.json" <<'PY'
import json, sys, subprocess
ticket = json.load(open(sys.argv[1]))
payload = sys.argv[1] + '.ack.json'
json.dump({'office':'lab','digest':ticket['digest'],'inspector':'receiving-lab'}, open(payload,'w'))
subprocess.run(['python3','-m','fiberbath','--journal',__import__('os').environ['STATION_JOURNAL'],
                'verify','pellicle','ctrl-ticket',payload], check=True)
print('issued and signed ctrl-ticket; evidence=', [r['id'] for r in ticket['evidence_records']])
PY

say '8. Restart readback and the physical label'
fb "$STATION_JOURNAL" ticket pellicle ctrl-ticket | python3 -c 'import json,sys; t=json.load(sys.stdin); print("ticket",t["id"],"trace",t["trace"],"stable",t["stable"]["covered_interval"],"digest",t["digest"][:16])'
fb "$STATION_JOURNAL" label.txt pellicle ctrl-ticket
echo
echo 'REHEARSE OK'
echo "Main journal: $MAIN_JOURNAL"
echo "Station journal: $STATION_JOURNAL"
