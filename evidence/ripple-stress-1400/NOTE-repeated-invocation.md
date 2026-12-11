# Note on this evidence folder (added 14:05 PT, Dec 11 2026)

`scripts/proof_ripple.sh ripple-stress-1400 ...` was run **twice** with the same instance ID.

**Run 1 (13:46:05 – 13:47:02): the real experiment.** Lines 1–21 of `summary.txt`.
- The worker was killed after Priya's period-1 transaction committed.
- It restarted under the same Diagrid app ID and project.
- Priya's activity ran 2 times and was reconciled once.
- The run finished COMPLETED: 10 ledger transactions (8 applied, 2 rejected), 0 duplicate effects, ledger reconciles.
- `02-final-status.json` and `03-world.json` hold the final state of this same instance.

**Run 2 (13:51:22 – 13:52:45): a repeat invocation, NOT a second experiment.** Lines 22–42 of `summary.txt`.
- **What it did:** because the instance already existed, `POST /ripple/start` returned
  `{"started": false, "note": "instance exists; not starting a second one"}`. That response
  **overwrote `01-start.json`**. No new workflow started, no crash was armed, and no activity ran again.
- **"WORKER TERMINATED" (13:52:33):** this was the worker being stopped. The script logs any loss
  of the worker that way. It was not an injected crash; the only `CRASH:` line in `worker-run1.log`
  belongs to run 1.
- **Its counts are not new measurements.** The script appends to the same worker logs and recounts
  every line in them, so lines 28–41 repeat run 1's numbers.

**Kept unchanged:** all original files (`summary.txt`, the worker logs, `02-final-status.json`, `03-world.json`).
The script now refuses to reuse an existing instance ID, so this can't happen again.
