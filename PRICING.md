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
