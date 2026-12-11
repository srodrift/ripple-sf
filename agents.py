"""CrewAI agents. Each citizen and the café reason independently over their own
identity, state, memories and graph connections, and return a structured action.

Real LLM calls need OPENAI_API_KEY. RIPPLE_TEST_MODE=1 swaps in a simple rule
(clearly labelled "test-mode", never used for the demo) so the plumbing can be
tested without a model.
"""
import json
import os

from engine import BusinessAction, CitizenAction

MODEL = os.environ.get("RIPPLE_MODEL", "gpt-4o-mini")


def test_mode():
    return os.environ.get("RIPPLE_TEST_MODE") == "1"


def _run_crew(role, goal, backstory, prompt, schema):
    from crewai import Agent, Crew, Task  # heavy import, lazy
    agent = Agent(role=role, goal=goal, backstory=backstory, llm=MODEL, verbose=False,
                  allow_delegation=False)
    task = Task(description=prompt, expected_output="A JSON object matching the schema.",
                agent=agent, output_pydantic=schema)
    out = Crew(agents=[agent], tasks=[task], verbose=False).kickoff()
    parsed = out.pydantic if getattr(out, "pydantic", None) else schema.model_validate_json(out.raw)
    u = getattr(out, "token_usage", None)
    usage = {"total_tokens": getattr(u, "total_tokens", None),
             "prompt_tokens": getattr(u, "prompt_tokens", None),
             "completion_tokens": getattr(u, "completion_tokens", None)} if u else None
    return parsed, {"mode": "crewai", "model": MODEL, "token_usage": usage}


def citizen_decide(identity_md, state, memories, connections, policy, environment, fare_old, fare_new):
    if test_mode():
        cut = min(state["cafe_spend"], 10.0)
        return CitizenAction(action="adjust_discretionary_spending" if cut else "maintain",
                             cafe_spend_change=-cut, reasoning="[test-mode rule, not an LLM]"), \
            {"mode": "test-mode", "token_usage": None}
    prompt = f"""You are this person. Decide how you respond this week.

## Your identity
{identity_md}

## Your current weekly finances
{json.dumps({k: state[k] for k in ("weekly_income","fixed","trips","discretionary_trips","cafe_spend","savings_contrib","savings_balance")}, indent=1)}
Weekly Muni cost now: {state['trips']} trips x ${fare_new:.2f} = ${state['trips']*fare_new:.2f} (was ${state['trips']*fare_old:.2f}).
Transport options: {state['options']}

## Policy
{policy['summary']}

## What is happening around you
{environment}

## Your memories (oldest first)
{chr(10).join('- ' + m for m in memories) or '- none yet'}

## Your connections (from the city graph)
{chr(10).join(f"- {c['rel']} {c['other']}" for c in connections) or '- none'}

Choose ONE primary action: {', '.join(['maintain','reduce_discretionary_trips','walk_or_cycle','adjust_discretionary_spending','modify_savings','request_assistance'])}.
Set the numeric fields to the weekly changes you will actually make (0 if none). Negative means less.
Your choice must be realistic for your constraints and keep your weekly budget at or above $0,
unless you choose request_assistance. Be specific to your own situation."""
    return _run_crew(f"{state['name']}, San Francisco resident",
                     "Make a realistic personal decision in response to changing circumstances.",
                     "You reason as this specific person, from their own circumstances and memories.",
                     prompt, CitizenAction)


def business_decide(identity_md, biz, change, employees, customers, memories):
    if test_mode():
        if change < -0.03 and employees:
            e = sorted(employees)[0]
            return BusinessAction(action="reduce_staff_hours", employee_id=e, hours_change=-4,
                                  reasoning="[test-mode rule, not an LLM]"), {"mode": "test-mode", "token_usage": None}
        return BusinessAction(action="keep_operations", reasoning="[test-mode rule, not an LLM]"), \
            {"mode": "test-mode", "token_usage": None}
    prompt = f"""You run this business. Decide how to respond this week.

## Your business
{identity_md}

## Current numbers (weekly)
Baseline revenue: ${json.loads(biz['baseline'])['weekly_revenue']:,.0f}
Projected revenue now: ${biz['revenue']:,.0f} ({change*100:+.1f}% vs baseline)
Labor: ${biz['labor']:,.0f}   Other costs: ${biz['other_costs']:,.0f}
Projected margin: ${biz['revenue']-biz['labor']-biz['other_costs']:,.0f}

## Why revenue changed (recorded customer decisions)
{chr(10).join('- ' + m for m in memories) or '- no recorded changes'}

## Your employees (from the city graph)
{json.dumps(employees, indent=1)}

## Your regular customers (from the city graph)
{', '.join(customers)}

Choose ONE: keep_operations, reduce_staff_hours (set employee_id and a negative hours_change, -1 to -10),
raise_prices (price_change_pct 0-5), run_promotion. Choose the smallest change that protects the business."""
    return _run_crew("Owner of Fogline Café", "Keep the café open and fair to staff and regulars.",
                     "A careful small-business owner in San Francisco.", prompt, BusinessAction)
