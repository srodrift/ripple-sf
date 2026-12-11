#!/usr/bin/env bash
# RIPPLE recovery proof on Diagrid: crash after a citizen's economic transaction
# commits, restart, verify the same instance completes with no duplicate effects.
#   ./scripts/proof_ripple.sh [instance-id] [crash-citizen]
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; APP="$(cd "$HERE/.." && pwd)"
ID="${1:-ripple-$(date +%H%M%S)}"; CRASH="${2:-priya}"; LAB="${3:-}"   # optional Policy Lab preset, e.g. stress-combo
EV="$APP/evidence/$ID"
[ -e "$EV" ] && { echo "Evidence for $ID already exists; use a NEW instance id (reusing one only attaches to the finished run)."; exit 1; }
mkdir -p "$EV"
API=http://localhost:5002; RUNFILE=ripple.yaml
# Diagrid orgs have a per-region project cap (ours: 3). RIPPLE runs as its own app ID ("ripple")
# inside an existing project; override with DIAGRID_PROJECT=...
PROJECT="${DIAGRID_PROJECT:-go-live}"
source "$HERE/lib.sh"
stop_all() { stop_devrun "$RUNFILE"; }
trap 'stop_all' INT
cd "$APP"
if [ -f .env ]; then set -a; source .env; set +a
elif [ -f ../go-live/.env ]; then set -a; source ../go-live/.env; set +a; fi
[ -n "${OPENAI_API_KEY:-}" ] || [ "${RIPPLE_TEST_MODE:-}" = 1 ] || { echo "OPENAI_API_KEY not set (put it in ripple/.env)."; exit 1; }
check_diagrid
up "$API/health" && { echo "Port 5002 in use. Stop the other app first."; exit 1; }
uv sync -q || fail "uv sync"
start_worker() { log "Starting worker ($1): uv run diagrid dev run -f $RUNFILE --project $PROJECT --approve"
  nohup uv run diagrid dev run -f "$RUNFILE" --project $PROJECT --approve >> "$EV/worker-$1.log" 2>&1 & }

log "Workflow instance ID: $ID   (crash armed after $CRASH's period-1 transaction commits)"
start_worker run1; wait_up "$API/health" || fail "worker did not come up (see worker-run1.log)"
curl -s -X POST "$API/ripple/start" -H 'Content-Type: application/json' \
  -d "{\"id\":\"$ID\",\"crash_citizen\":\"$CRASH\"${LAB:+,\"lab\":\"$LAB\"}}" | tee "$EV/01-start.json"; echo
for _ in $(seq 1 300); do up "$API/health" || break; sleep 1; done
up "$API/health" && fail "worker never crashed (did $CRASH's activity run?)"
log "WORKER TERMINATED"
stop_devrun "$RUNFILE"; sleep 2

start_worker run2; wait_up "$API/health" || fail "worker did not restart (see worker-run2.log)"
log "Worker restarted with the SAME run file, project and app ID"
for _ in $(seq 1 420); do curl -s "$API/ripple/status/$ID" | grep -qE '"status": ?"(COMPLETED|FAILED)"' && break; sleep 2; done
curl -s "$API/ripple/status/$ID" > "$EV/02-final-status.json"
curl -s "$API/ripple/world/$ID" > "$EV/03-world.json"

ALL="$EV/worker-run1.log $EV/worker-run2.log"
c() { cat $ALL 2>/dev/null | grep -c "$1"; }
log "Period-1 decisions committed before crash: $(grep -c 'P1 CITIZEN .* COMMITTED' "$EV/worker-run1.log")"
log "$CRASH P1 activity executions: $(c "P1 CITIZEN $CRASH deciding")  (pass = 2)"
log "$CRASH P1 RECONCILED lines: $(c "P1 CITIZEN $CRASH RECONCILED")  (pass = 1)"
python3 - "$EV/03-world.json" "$EV/02-final-status.json" <<'PY' | while read -r l; do log "$l"; done
import json, sys
w = json.load(open(sys.argv[1])); s = json.load(open(sys.argv[2])); m = w["metrics"]
print(f"Final status: {s.get('status')}")
print(f"Ledger transactions: {w['ledger_count']} (applied {m['transactions_applied']}, rejected {m['transactions_rejected']})")
print(f"Activity attempts: {m['activity_attempts']}")
print(f"Duplicate economic effects: {m['duplicate_effects']}  Ledger reconciles: {m['reconciliation']['ok']}")
print(f"Café revenue/wk: {m['business_revenue_weekly']}  Citizens changing transport: {m['citizens_changed_transport']}")
modes = {d['decision'].get('_meta', {}).get('mode') for c in w['citizens'] for d in c['decisions']}
print(f"Agent modes used: {sorted(x for x in modes if x)}")
for ch in w["chains"]:
    print(f"CHAIN: {ch['actor']} -> {ch['decision']} -> {ch['impact']} {ch['amount']:+} -> {ch['affected']} -> {ch['later_decisions']}")
PY
stop_all; log "Evidence saved to $EV"
