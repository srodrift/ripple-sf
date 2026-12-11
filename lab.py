"""Policy Lab: builds a simulation's policy stack from three clearly labelled
categories, enabling ONLY levers the engine has economic rules for:
  - Muni adult fare (engine.weekly_balance uses policy fare_new; 0 = free transit)
  - SF minimum wage (policy_activity: sf-minimum-wage)
  - Targeted transit subsidy (policy_activity: transit-subsidy)
"""

ACTUAL_FARE = {"old": 2.85, "new": 3.00}       # SFMTA, effective Jan 4, 2027 (approved)
ACTUAL_MIN_WAGE = 19.61                        # SF, effective Jul 1, 2026 (in force)

PRESETS = {
    "actual": {"category": "actual", "title": "Actual SF policy: Muni fare $2.85 → $3.00 (Jan 4, 2027)",
               "fare_new": 3.00},
    "amend-wage21": {"category": "hypothetical", "title": "Hypothetical amendment: actual fare + $21 minimum wage",
                     "fare_new": 3.00, "min_wage": 21.0},
    "amend-wage21-subsidy": {"category": "hypothetical",
                             "title": "Hypothetical amendment: actual fare + $21 minimum wage + $10/wk transit subsidy",
                             "fare_new": 3.00, "min_wage": 21.0, "subsidy_weekly": 10.0},
    "amend-subsidy": {"category": "hypothetical", "title": "Hypothetical: actual fare + $10/wk targeted transit subsidy",
                      "fare_new": 3.00, "subsidy_weekly": 10.0},
    "stress-fare5": {"category": "stress", "title": "STRESS TEST (hypothetical): Muni fare $5.00", "fare_new": 5.00},
    "stress-wage25": {"category": "stress", "title": "STRESS TEST (hypothetical): actual fare + $25 minimum wage",
                      "fare_new": 3.00, "min_wage": 25.0},
    "stress-free-transit": {"category": "stress", "title": "STRESS TEST (hypothetical): free Muni ($0 fare)",
                            "fare_new": 0.0},
    "stress-combo": {"category": "stress",
                     "title": "STRESS TEST (hypothetical): $5 fare + $25 minimum wage (competing effects)",
                     "fare_new": 5.00, "min_wage": 25.0},
}
LIMITS = {"fare_new": (0.0, 6.0), "min_wage": (ACTUAL_MIN_WAGE, 30.0), "subsidy_weekly": (0.0, 50.0)}


def options():
    return {"presets": PRESETS, "limits": LIMITS,
            "supported_levers": ["fare_new", "min_wage", "subsidy_weekly"],
            "note": "Only levers with implemented economic rules are enabled. Hypothetical and stress-test "
                    "scenarios are simulations, not enacted San Francisco policy."}


def build(spec: dict):
    """spec = a preset name or {category, fare_new, min_wage?, subsidy_weekly?, title?} -> (policy, scenario)."""
    if isinstance(spec, str):
        if spec not in PRESETS:
            raise ValueError(f"unknown preset {spec}; choose from {list(PRESETS)}")
        spec = PRESETS[spec]
    for k, (lo, hi) in LIMITS.items():
        if k in spec and spec[k] is not None and not (lo <= float(spec[k]) <= hi):
            raise ValueError(f"{k} must be between {lo} and {hi}")
    fare = float(spec.get("fare_new", ACTUAL_FARE["new"]))
    actual_fare = abs(fare - ACTUAL_FARE["new"]) < 1e-9
    cat = spec.get("category") or ("actual" if actual_fare and not spec.get("min_wage") else "hypothetical")
    label = "approved SFMTA fare, effective Jan 4, 2027" if actual_fare else \
        f"HYPOTHETICAL fare (actual approved fare is ${ACTUAL_FARE['new']:.2f})"
    policy = {
        "version": "sfmta-2027-01" if actual_fare else f"lab-fare-{fare:.2f}",
        "category": cat, "title": spec.get("title"),
        "summary": (f"Muni adult single-ride fare (Clipper) ${ACTUAL_FARE['old']:.2f} -> "
                    + ("free ($0.00)" if fare == 0 else f"${fare:.2f}") + f" [{label}]"),
        "fare_old": ACTUAL_FARE["old"], "fare_new": fare,
    }
    scenario = []
    if spec.get("min_wage"):
        scenario.append({"period": 2, "policy_id": "sf-minimum-wage",
                         "parameters": {"hourly_wage": float(spec["min_wage"])}})
    if spec.get("subsidy_weekly"):
        scenario.append({"period": 3, "policy_id": "transit-subsidy",
                         "parameters": {"subsidy_weekly": float(spec["subsidy_weekly"]),
                                        "income_threshold_weekly": float(spec.get("subsidy_threshold", 800))}})
    return policy, scenario


def from_proposal(base_policy: dict, proposal: dict, scenario: list):
    """Turn an approved Policymaker proposal into a lab spec for a NEW branch:
    keeps the parent's levers and changes only the one the proposal targets."""
    spec = {"category": "hypothetical", "fare_new": base_policy.get("fare_new", ACTUAL_FARE["new"])}
    for p in scenario or []:
        if p["policy_id"] == "sf-minimum-wage":
            spec["min_wage"] = p["parameters"]["hourly_wage"]
        if p["policy_id"] == "transit-subsidy":
            spec["subsidy_weekly"] = p["parameters"]["subsidy_weekly"]
    params = proposal.get("parameters") or {}
    pid = proposal.get("policy_id")
    if pid == "sf-minimum-wage" and params.get("min_wage"):
        spec["min_wage"] = float(params["min_wage"])
    elif pid in ("muni-fare-2027",) and params.get("fare_new") is not None:
        spec["fare_new"] = float(params["fare_new"])
    elif params.get("subsidy_weekly"):
        spec["subsidy_weekly"] = float(params["subsidy_weekly"])
    else:
        raise ValueError("proposal does not map to a supported lever (fare, minimum wage, subsidy)")
    spec["title"] = "Intervention branch: " + (proposal.get("title") or pid)
    build(spec)  # validates limits
    return spec
