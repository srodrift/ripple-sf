"""RIPPLE policy library and pure, deterministic policy-effect functions.

Every record matches the policy schema in CONTRACT.md. Official values carry
their sources; values verified against those sources on 2026-12-11 are marked
"verification": "verified (2026-12-11)". Anything RIPPLE adds for simulation is
labelled a hypothetical simulation parameter. No function here touches the DB.
"""
import copy

VERIFIED = "verified against official source on 2026-12-11"

MUNI_SOURCES = [
    "https://www.sfmta.com/notices/muni-fare-changes-effective-jan-4-2027",
    "https://www.sfmta.com/getting-around/muni/fares",
    "https://www.sfmta.com/project-updates/sfmta-approved-budget-fy-2026-27-and-fy-2027-28",
]
MIN_WAGE_SOURCE = "https://media.api.sf.gov/documents/2026_Historical_San_Francisco_Minimum_Wage_Rates_M9ynRNo.pdf"
TRANSIT_AFFORD_SOURCES = ["https://www.sfmta.com/getting-around/muni/fares/free-muni",
                          "https://www.sfmta.com/fares/lifeline-pass"]
ZONING_SOURCE = "https://sfplanning.org/sf-family-zoning-plan"

POLICIES = [
    {
        "id": "muni-fare-2027",
        "title": "Muni fare changes effective January 4, 2027",
        "kind": "approved",
        "status_text": ("Approved in the SFMTA FY2026-27 / FY2027-28 budget. Year 1 changes take effect "
                        "Jan 4, 2027: the Clipper/MuniMobile discount is eliminated, so the adult single "
                        "ride paid with Clipper rises from $2.85 to $3.00; cash fares do not increase in Year 1."),
        "effective": "2027-01-04",
        "sources": MUNI_SOURCES,
        "parameters": {
            "fare_old": 2.85,             # adult Clipper/MuniMobile single ride today (fares page)
            "fare_new": 3.00,             # full fare single ride from Jan 4, 2027 (notice)
            "cash_fare": 3.00,            # adult cash, unchanged in Year 1 (fares page + budget page)
            "monthly_m_pass_new": 90.00,  # Adult "M" Monthly Pass (notice)
            "senior_disability_single_new": 1.50,  # (notice)
            "clipper_start_single_new": 1.50,      # (notice)
        },
        "verification": VERIFIED,
        "verification_detail": {
            "fare_new": "notice: 'Full Fare Single Ride: $3.00'",
            "fare_old": "fares page: adult $2.85 via MuniMobile/Clipper, $3.00 cash",
            "cash_fare": "fares page $3.00 cash; budget page: 'No increase to cash fares in Year 1'",
            "monthly_m_pass_new": "notice: 'Adult \"M\" Monthly Pass: $90.00'",
            "senior_disability_single_new": "notice: $1.50",
            "clipper_start_single_new": "notice: $1.50",
        },
        "alternatives": [
            {"id": "keep-2.85", "kind": "hypothetical", "title": "Hypothetical: keep the adult Clipper fare at $2.85",
             "parameters": {"fare_old": 2.85, "fare_new": 2.85}},
            {"id": "fare-3.25", "kind": "hypothetical", "title": "Hypothetical: adult single ride at $3.25",
             "parameters": {"fare_old": 2.85, "fare_new": 3.25}},
            {"id": "targeted-subsidy", "kind": "hypothetical",
             "title": "Hypothetical: $3.00 fare plus a weekly transit subsidy for lower-income households",
             "parameters": {"fare_old": 2.85, "fare_new": 3.00, "subsidy_weekly": 5.00,
                            "income_threshold": 1000.00},
             "eligibility": "weekly_income < income_threshold (hypothetical simulation parameters, "
                            "not an SFMTA program)"},
            {"id": "daily-cap", "kind": "hypothetical",
             "title": "Hypothetical: $3.00 fare with a daily fare cap",
             "parameters": {"fare_old": 2.85, "fare_new": 3.00, "cap_daily": 6.00},
             "note": ("The SFMTA budget page says daily fare capping is targeted for Summer 2027 (unlimited "
                      "rides after the first two paid rides). cap_daily=6.00 is a hypothetical simulation "
                      "parameter equal to two $3.00 rides; it is not an adopted SFMTA rule.")},
        ],
        "simplifications": ("Each modeled citizen pays the adult single-ride fare for every trip; passes, "
                            "transfers and discount fares are not modeled. Trips are spread evenly over 5 days "
                            "for the daily-cap alternative."),
    },
    {
        "id": "sf-minimum-wage",
        "title": "San Francisco minimum wage",
        "kind": "approved",
        "status_text": "San Francisco minimum wage is $19.61 per hour effective July 1, 2026 (was $19.18 from July 1, 2025).",
        "effective": "2026-07-01",
        "sources": [MIN_WAGE_SOURCE],
        "parameters": {"min_wage": 19.61, "previous_min_wage": 19.18},
        "verification": VERIFIED,
        "alternatives": [
            {"id": f"min-wage-{w}", "kind": "hypothetical", "title": f"Hypothetical: minimum wage ${w:.2f}/hour",
             "parameters": {"min_wage": float(w)}} for w in (20, 21, 23)
        ],
        "simplifications": ("Only modeled hourly employees with 0 < hourly_wage < new wage are raised to the new "
                            "wage, hours unchanged; no ripple raises for workers already above it. The employer's "
                            "labor cost rises by the same amount (payroll taxes and benefits ignored). Salaried "
                            "citizens (hourly_wage 0) are unaffected. Cohort weights are applied by the caller."),
    },
    {
        "id": "transit-affordability",
        "title": "Transit affordability programs (Free Muni, Lifeline / Clipper START)",
        "kind": "approved",
        "status_text": ("Existing SFMTA programs: Free Muni for all youth 18 and under; Free Muni for low- and "
                        "moderate-income seniors 65+ and people with qualifying disabilities living in SF; an "
                        "Access Pass for people experiencing homelessness; the Lifeline pass ($43/month, half a "
                        "regular monthly pass) handled through the Clipper START application for riders with low "
                        "to moderate incomes. Income limits are on SFMTA program pages and are not encoded here."),
        "effective": None,
        "sources": TRANSIT_AFFORD_SOURCES,
        "parameters": {},
        "verification": ("qualitative descriptions verified 2026-12-11; no program income limits encoded "
                         "because the fetched pages did not state them"),
        "alternatives": [
            {"id": "expanded-subsidy", "kind": "hypothetical",
             "title": "Hypothetical: expanded weekly transit subsidy for lower-income households",
             "parameters": {"subsidy_weekly": 10.00, "income_threshold": 1000.00},
             "note": "subsidy_weekly and income_threshold are hypothetical simulation parameters."},
            {"id": "half-fare-low-income", "kind": "hypothetical",
             "title": "Hypothetical: 50% fare discount for households under the income threshold",
             "parameters": {"discount_pct": 50, "income_threshold": 1000.00},
             "note": "Modeled on the Clipper START discount; threshold is a hypothetical simulation parameter."},
        ],
        "simplifications": ("Real programs are not simulated for the modeled citizens (none are youth, seniors or "
                            "enrolled). Hypothetical expansions use a single weekly-income threshold as eligibility."),
    },
    {
        "id": "family-zoning",
        "title": "SF Family Zoning Plan",
        "kind": "informational",
        "status_text": ("Adopted in December 2025: the Board of Supervisors adopted the ordinances on Dec 9, 2025 "
                        "and Mayor Lurie signed them on Dec 12, 2025; effective Jan 12, 2026. RIPPLE does not "
                        "model rent or housing-supply effects; shown for context only."),
        "effective": "2026-01-12",
        "sources": [ZONING_SOURCE],
        "parameters": {},
        "verification": VERIFIED,
        "alternatives": [],
        "simplifications": "Not simulated. RIPPLE does not model rent effects.",
    },
]

SIMULATED_IDS = {"muni-fare-2027", "sf-minimum-wage", "transit-affordability"}


def library():
    return copy.deepcopy(POLICIES)


def get(policy_id):
    for p in POLICIES:
        if p["id"] == policy_id:
            return copy.deepcopy(p)
    return None


def alternative(policy_id, alt_id):
    p = get(policy_id)
    if not p:
        return None
    return next((a for a in p["alternatives"] if a["id"] == alt_id), None)


# ── Pure effect functions (no DB; deterministic; rounded to cents) ──────────
def apply_min_wage(citizen, new_wage):
    """Raise an hourly worker paid below new_wage to new_wage, hours unchanged.
    Per modeled person (not cohort-weighted)."""
    w = float(citizen.get("hourly_wage") or 0)
    h = float(citizen.get("weekly_hours") or 0)
    if 0 < w < new_wage:
        return {"weekly_income_delta": round((new_wage - w) * h, 2), "hourly_wage_new": round(float(new_wage), 2)}
    return {"weekly_income_delta": 0.0, "hourly_wage_new": 0.0}


def business_labor_delta(employees, new_wage):
    """Weekly labor-cost increase for the modeled employees listed (not cohort-weighted:
    a business's modeled employees are its own staff)."""
    return round(sum(apply_min_wage(e, new_wage)["weekly_income_delta"] for e in employees), 2)


def transit_subsidy(citizen, subsidy_weekly, income_threshold):
    """Weekly benefit = subsidy_weekly if weekly_income < income_threshold and the citizen
    rides Muni (trips > 0), else 0. Flat amount; not capped at the citizen's fare spend."""
    if float(citizen.get("weekly_income") or 0) < income_threshold and int(citizen.get("trips") or 0) > 0:
        return round(float(subsidy_weekly), 2)
    return 0.0


def daily_cap_cost(trips_per_week, fare, cap_daily, days=5):
    """Weekly fare cost with a daily cap; trips spread as evenly as possible over `days`."""
    if trips_per_week <= 0:
        return 0.0
    base, extra = divmod(int(trips_per_week), days)
    total = 0.0
    for d in range(days):
        n = base + (1 if d < extra else 0)
        total += min(n * fare, cap_daily) if cap_daily else n * fare
    return round(total, 2)
