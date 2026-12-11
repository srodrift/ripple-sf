# Shared helpers for the proof scripts. Sourced, not run.
log()  { echo "[$(date +%T)] $*" | tee -a "$EV/summary.txt"; }
fail() { log "FAIL: $*"; stop_all; exit 1; }
up()   { curl -s -o /dev/null -m 2 "$1"; }
wait_up()   { for _ in $(seq 1 240); do up "$1" && return 0; sleep 1; done; return 1; }
wait_down() { for _ in $(seq 1 120); do up "$1" || return 0; sleep 1; done; return 1; }

check_diagrid() {
  command -v diagrid >/dev/null || { echo "Diagrid CLI missing. Run:  brew install diagridio/tap/diagrid  then rerun."; exit 1; }
  diagrid version 2>&1 | head -3 > "$EV/diagrid-version.txt"
  if ! diagrid whoami > "$EV/.whoami.raw" 2>&1; then
    rm -f "$EV/.whoami.raw"
    echo "Not logged in to Diagrid. Run:  diagrid login   (browser), then rerun this script."; exit 1
  fi
  # Keep only non-secret lines (org / user / endpoint); never write tokens to evidence.
  # Keep only the org name: no tokens, emails, user names or IDs in evidence.
  grep -iE "^Organization:" "$EV/.whoami.raw" | sed -E 's/ *\([0-9a-f-]+\)//' > "$EV/whoami.txt"; rm -f "$EV/.whoami.raw"
  log "Diagrid authenticated: $(cat "$EV/whoami.txt")"
}

# Stop any `diagrid dev run` still alive for this run file (the CLI may outlive a crashed app).
stop_devrun() { pkill -f "dev run -f $1" 2>/dev/null; for _ in $(seq 1 15); do pgrep -f "dev run -f $1" >/dev/null || return 0; sleep 1; done; pkill -9 -f "dev run -f $1" 2>/dev/null; }
