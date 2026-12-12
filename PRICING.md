# RIPPLE 2.0: The Living Economy

Phase 1: deterministic pricing foundation. No sponsor executions are claimed by this module.
Run `python -m unittest discover -s tests -p test_pricing.py -v` (Python 3.10+).

Original workflow, evidence, UI, and advisor are unchanged. The new model is opt-in.
All money is in cents; prices and purchase quantities are explicit.
Baseline: 920 modeled units at $5 = $4,600, plus fixed $4,400 background revenue.
Labor $4,200, fixed/background costs $2,720, modeled variable cost $1.50/unit
($1,380 at baseline) = $8,300 total cost, $700 operating margin.
Opening cash reserve $3,000, elasticity, loyalty and variable-cost split are
illustrative configurable assumptions, not measured data. Background purchases
are not modeled and background revenue is not price-sensitive.
Customer participation is cohort-weighted, not actual unique-person retention.
A lapsed cohort returns gradually. Closure stops future weeks when cash <= 0;
post-closure liabilities and liquidation are not modeled. Staffing changes
affect the two modeled employees; other labor stays fixed.
Controlled strategies share the same baseline and apply their initial pricing
change once. The discount targets Leo as an illustrative eligible cohort.
Autonomous decisions, graph projection, durable execution and Nasiko deployment
are separate milestones; do not treat this evaluation as an agent experiment.

## Explainable city and controlled lab

Open a recorded city or live city, select Fogline Café, and use the Pricing Lab.
The read-only GET /api/pricing/evaluate computes all three strategies from the same opening state. It never starts an agent or mutates a recorded run. All inputs are integer cents/percentages; editable elasticity and loyalty are synthetic assumptions.
Representative routines are labeled and can be disabled; travel pause retains ambient motion. Completed runs show home anchors rather than invented trips. Speech bubbles link to committed transactions; rejected proposals are separate.
Run `node tests/test_activity.js` to check both immutable snapshots. Run `python -m unittest discover -s tests -p 'test_pricing*.py' -v` for controlled tests. Browser and authenticated sponsor verification are separate.

## Versioned autonomous worker (implementation; authenticated verification required)

The new worker uses port 5003, appID ripple-pricing-v2, pricing-v2.db and ripple-pricing-graph. The original worker and its histories are unchanged. Set a valid local model key and authenticated Diagrid project, then run `bash scripts/pricing_worker.sh`.

POST /pricing/start with an ID beginning pricing-v2- and config containing fare (cents), wage (cents/hour), cash (cents), optional profiles, recovery_test (boolean). Week 1 uses starting prices; after each settlement, the owner can choose a strategy effective next week. All four customer decisions, both employee budgets, settlements and strategies are committed separately. Stop after week six or closure. A negative employee budget requires an explicit assistance request; assistance is not automatically funded.

For real recovery verification, use recovery_test=true and a new ID. This human-approved 5% strategy is deliberately not represented as an autonomous business choice. When committed, the worker exits 71 before acknowledgement. Restart the identical v2 app in the same Diagrid project. Verify the same workflow completes, exactly one strategy transaction moves $5.00 to $5.25, and an attempt is reconciled; graph projection runs again from the committed row. The local subprocess test exercises ledger idempotency only, not Diagrid. GET /pricing/export/{id} returns evidence only after authenticated COMPLETED status and deterministic replay reconciliation.

Start the isolated v2 preview with `bash scripts/pricing_preview.sh` on port 3003. Its databases are separate from RIPPLE 1.0. Corrected the employee deficit test to model an actual hours cut before asserting assistance is required.

Open http://127.0.0.1:3003/?recorded&sim=ripple-stress-1400 and select Fogline Café. Controlled evaluation needs no worker. The autonomous launch requires the separate worker on port 5003. Its city URL is /?pricing=<id>, and it never substitutes a v1 recording when disconnected. Authenticated sponsor execution remains to be verified.
