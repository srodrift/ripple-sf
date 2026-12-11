"""Deterministic rules: validate proposed actions and compute their consequences.

The LLM proposes. This module decides whether the proposal is feasible and what
it changes. No model output is ever written to state without passing here.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

CITIZEN_ACTIONS = ["maintain", "reduce_discretionary_trips", "walk_or_cycle",
                   "adjust_discretionary_spending", "modify_savings", "request_assistance"]


class CitizenAction(BaseModel):
    action: Literal["maintain", "reduce_discretionary_trips", "walk_or_cycle",
                    "adjust_discretionary_spending", "modify_savings", "request_assistance"]
    muni_trips_change: int = Field(0, description="Change in weekly Muni trips. Negative = fewer.")
    cafe_spend_change: float = Field(0, description="Change in weekly café spending in dollars. Negative = less.")
    savings_change: float = Field(0, description="Change in weekly savings contribution in dollars.")
    reasoning: str = Field(..., description="One or two sentences, first person.")


class BusinessAction(BaseModel):
    action: Literal["keep_operations", "reduce_staff_hours", "raise_prices", "run_promotion"]
    employee_id: Optional[str] = Field(None, description="Required for reduce_staff_hours.")
    hours_change: int = Field(0, description="Weekly hours change for that employee, negative.")
    price_change_pct: float = Field(0, description="Percent price increase, 0-5.")
    reasoning: str


def weekly_balance(c, fare):
    return round(c["weekly_income"] - c["fixed"] - c["trips"] * fare
                 - c["cafe_spend"] - c["savings_contrib"], 2)


def validate_citizen(c, a: CitizenAction, fare):
    """Return (ok, reason, new_values)."""
    t, s, v = a.muni_trips_change, a.cafe_spend_change, a.savings_change
    if t > 0 or s > 20 or v > 200:
        return False, "increases are capped (trips 0, café +$20, savings +$200)", None
    if t < 0:
        mode_shift = a.action == "walk_or_cycle"
        if mode_shift and not ({"walk", "bike"} & set(c["options"])):
            return False, "no walking or cycling option available", None
        limit = c["trips"] if mode_shift else c["discretionary_trips"]
        if -t > limit:
            return False, f"can cut at most {limit} trips with this action", None
    if s < -c["cafe_spend"]:
        return False, f"cannot cut café spending below $0 (current ${c['cafe_spend']})", None
    if v < -c["savings_contrib"]:
        return False, "cannot cut savings contribution below $0", None
    new = {"trips": c["trips"] + t, "cafe_spend": round(c["cafe_spend"] + s, 2),
           "savings_contrib": round(c["savings_contrib"] + v, 2),
           "discretionary_trips": max(0, c["discretionary_trips"] + min(0, t))
           if a.action != "walk_or_cycle" else c["discretionary_trips"]}
    after = {**c, **new}
    bal = weekly_balance(after, fare)
    if bal < 0 and a.action != "request_assistance":
        return False, f"budget would be ${-bal:.2f}/week short; must cut more or request assistance", None
    new["needs_assistance"] = 1 if (a.action == "request_assistance" or bal < 0) else 0
    return True, "ok", new


def validate_business(b, a: BusinessAction, employees: dict):
    if a.action == "reduce_staff_hours":
        if a.employee_id not in employees:
            return False, f"{a.employee_id} is not an employee (graph: {list(employees)})"
        if not (-10 <= a.hours_change < 0):
            return False, "hours_change must be between -10 and -1"
        if -a.hours_change > employees[a.employee_id]["weekly_hours"]:
            return False, "cannot cut more hours than the employee works"
    if a.action == "raise_prices" and not (0 < a.price_change_pct <= 5):
        return False, "price_change_pct must be in (0, 5]"
    return True, "ok"
