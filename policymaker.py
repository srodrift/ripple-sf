"""Policymaker: turn a natural-language request into a structured PolicyProposal.

The proposal is NEVER applied here. Approval is a separate human step handled by
the coordinator (POST /api/policy/approve), and only takes effect on a new
simulation branch. With RIPPLE_TEST_MODE=1 or no OPENAI_API_KEY a keyword
matcher is used and the result is labelled mode="test-mode" (not AI).
"""
import json
import os
import re
from typing import List, Optional

from pydantic import BaseModel, Field

import policies

PULSE_METRICS = ["disposable_income_weekly", "transport_cost_pct_income_avg", "household_savings_weekly",
                 "business_revenue_weekly", "business_labor_expense_weekly", "modeled_employment_hours_weekly",
                 "financial_hardship_count", "transit_fare_revenue_weekly", "simulated_economic_activity_weekly"]
CATEGORIES = ["hourly workers", "salaried workers", "Muni riders", "lower-income households",
              "students", "café customers", "small businesses (café)", "transit agency (fare revenue)"]


class PolicyProposal(BaseModel):
    policy_id: str = Field(..., description=f"One of: {sorted(p['id'] for p in policies.POLICIES)}")
    alternative_id: Optional[str] = Field(None, description="An alternative id of that policy, or null for the baseline.")
    title: str
    baseline: str = Field(..., description="The approved/current policy this is compared against.")
    parameters: dict = Field(default_factory=dict)
    objectives: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    affected: List[str] = Field(default_factory=list, description=f"Categories only, from: {CATEGORIES}")
    metrics: List[str] = Field(default_factory=list, description=f"Subset of: {PULSE_METRICS}")
    effective_period: int = Field(1, description="Simulation period (1-3) at which it starts.")
    supported: bool = True
    note: str = ""


def answer_catalog():
    """What can be introduced: each library policy and its alternatives, with whether RIPPLE simulates it."""
    out = []
    for p in policies.POLICIES:
        out.append({"policy_id": p["id"], "title": p["title"], "kind": p["kind"],
                    "simulated": p["id"] in policies.SIMULATED_IDS,
                    "baseline_parameters": p["parameters"],
                    "alternatives": [{"id": a["id"], "title": a["title"], "parameters": a["parameters"]}
                                     for a in p["alternatives"]]})
    return out


def _use_test_mode():
    return os.environ.get("RIPPLE_TEST_MODE") == "1" or not os.environ.get("OPENAI_API_KEY")


def _baseline_text(pid):
    p = policies.get(pid)
    return f"{p['title']}: {p['status_text']}" if p else "unknown"


def _keyword(text):
    t = text.lower()
    nums = [float(x) for x in re.findall(r"\$?(\d+(?:\.\d{1,2})?)", t)]
    if "minimum wage" in t or "min wage" in t or "wage" in t:
        pid = "sf-minimum-wage"
        w = next((n for n in nums if 10 <= n <= 50), None)
        alt = next((a for a in policies.get(pid)["alternatives"] if w and a["parameters"]["min_wage"] == w), None)
        params = {"min_wage": w} if w else {}
        return dict(policy_id=pid, alternative_id=alt["id"] if alt else None,
                    title=f"Minimum wage ${w:.2f}/hour" if w else "SF minimum wage", parameters=params,
                    objectives=["raise low-wage workers' income"], affected=["hourly workers", "small businesses (café)"],
                    metrics=["disposable_income_weekly", "business_labor_expense_weekly", "financial_hardship_count",
                             "modeled_employment_hours_weekly"],
                    note="" if (alt or not w) else "Custom wage value; not one of the library alternatives (hypothetical).")
    if "zoning" in t or "housing" in t or "rent" in t:
        return dict(policy_id="family-zoning", alternative_id=None, title="SF Family Zoning Plan",
                    supported=False, note="Informational only: RIPPLE does not model rent or zoning effects.")
    if "subsid" in t or "lifeline" in t or "free muni" in t or "discount" in t:
        pid, alt = ("muni-fare-2027", "targeted-subsidy") if "fare" in t else ("transit-affordability", "expanded-subsidy")
        params = dict(policies.alternative(pid, alt)["parameters"])
        if nums:
            params["subsidy_weekly"] = nums[0]
        return dict(policy_id=pid, alternative_id=alt, title="Targeted weekly transit subsidy (hypothetical)",
                    parameters=params, objectives=["reduce transit cost burden for lower-income households"],
                    affected=["lower-income households", "Muni riders"],
                    metrics=["transport_cost_pct_income_avg", "financial_hardship_count", "disposable_income_weekly"])
    if "cap" in t:
        return dict(policy_id="muni-fare-2027", alternative_id="daily-cap", title="Daily fare cap (hypothetical)",
                    parameters=policies.alternative("muni-fare-2027", "daily-cap")["parameters"],
                    affected=["Muni riders", "transit agency (fare revenue)"],
                    metrics=["transport_cost_pct_income_avg", "transit_fare_revenue_weekly"])
    if "fare" in t or "muni" in t:
        fare = next((n for n in nums if 1 <= n <= 10), None)
        alt = {2.85: "keep-2.85", 3.25: "fare-3.25"}.get(fare)
        return dict(policy_id="muni-fare-2027", alternative_id=alt,
                    title=f"Adult Muni fare ${fare:.2f}" if fare else "Muni fare change effective Jan 4, 2027",
                    parameters={"fare_old": 2.85, "fare_new": fare} if fare else
                    policies.get("muni-fare-2027")["parameters"],
                    affected=["Muni riders", "café customers", "small businesses (café)", "transit agency (fare revenue)"],
                    metrics=["transport_cost_pct_income_avg", "transit_fare_revenue_weekly",
                             "business_revenue_weekly", "disposable_income_weekly"])
    return None


def _validate(d):
    d = dict(d)
    p = policies.get(d.get("policy_id"))
    if not p:
        d["supported"] = False
        d["note"] = (d.get("note", "") + f" Unknown policy id {d.get('policy_id')!r}; not in the library.").strip()
        return d
    if d.get("alternative_id") and not policies.alternative(p["id"], d["alternative_id"]):
        d["note"] = (d.get("note", "") + f" Unknown alternative {d['alternative_id']!r}; treated as custom.").strip()
        d["alternative_id"] = None
    if p["kind"] == "informational":
        d["supported"] = False
    d["metrics"] = [m for m in d.get("metrics", []) if m in PULSE_METRICS]
    d["affected"] = [a for a in d.get("affected", []) if a in CATEGORIES]
    d["effective_period"] = min(3, max(1, int(d.get("effective_period") or 1)))
    return d


def propose(text: str) -> dict:
    if _use_test_mode():
        m = _keyword(text)
        if m is None:
            m = dict(policy_id="unknown", title="Unrecognized request", supported=False,
                     note="No library policy matched. See answer_catalog() for what can be introduced.")
        m.setdefault("baseline", _baseline_text(m["policy_id"]))
        m.setdefault("assumptions", ["Hypothetical parameters are simulation inputs, not adopted policy."])
        prop = PolicyProposal(**m).model_dump()
        out = _validate(prop)
        out.update({"mode": "test-mode", "applied": False, "requires_human_approval": True})
        return out

    from agents import _run_crew
    prompt = f"""Translate this request into a structured policy proposal for the RIPPLE simulation.

Request: {text!r}

Policy library (policy_id MUST be one of these ids; alternative_id one of its alternatives or null):
{json.dumps(answer_catalog(), indent=1)}

Rules:
- If the request matches no library policy, set policy_id to the closest id and supported=false, explaining in note.
- affected: categories only, chosen from {CATEGORIES}. Never invent people's names.
- metrics: subset of {PULSE_METRICS}.
- parameters: numeric values from the request; label anything not in the library as hypothetical in assumptions.
- baseline: describe the approved/current policy it is compared against.
- effective_period: integer 1-3."""
    parsed, meta = _run_crew("San Francisco policy analyst",
                             "Structure policy requests precisely without inventing facts.",
                             "You translate requests into proposals for a transparent simulation.",
                             prompt, PolicyProposal)
    out = _validate(parsed.model_dump())
    out.update({"mode": meta.get("mode", "crewai"), "model": meta.get("model"),
                "token_usage": meta.get("token_usage"), "applied": False, "requires_human_approval": True})
    return out
