"""Controlled evaluation configuration. No model calls, database writes or workflow launches."""
import json
from dataclasses import replace, asdict
from pricing_engine import (Economy, CUSTOMERS, Strategy, BASE_FARE, BASE_WAGE,
                            run_week, evaluate, check_int)

def compare(fare=500,wage=2500,increase=5,discount=15,target='leo',cash=300000,profiles=None):
    check_int(fare,0,600,'fare')
    check_int(wage,BASE_WAGE,3000,'minimum wage')
    check_int(increase,1,5,'price increase')
    check_int(discount,1,25,'discount')
    check_int(cash,1,10000000,'cash reserve')
    ids={c.id for c in CUSTOMERS}
    if target not in ids:
        raise ValueError('unknown discount target')
    profiles={} if profiles is None else profiles
    if not isinstance(profiles,dict) or not set(profiles)<=ids:
        raise ValueError('unknown customer profile')
    customers=[]
    for c in CUSTOMERS:
        edit=profiles.get(c.id,{})
        if not isinstance(edit,dict) or not set(edit)<={'elasticity','loyalty'}:
            raise ValueError('only elasticity and loyalty are editable')
        elasticity=edit.get('elasticity',c.elasticity)
        loyalty=edit.get('loyalty',c.loyalty)
        check_int(elasticity,0,500,'elasticity')
        check_int(loyalty,0,100,'loyalty')
        customers.append(replace(c,elasticity=elasticity,loyalty=loyalty))
    initial=Economy(customers=tuple(customers),cash=cash)
    _,baseline=run_week(initial,BASE_FARE,BASE_WAGE)
    strategies={'maintain':Strategy(),'increase':Strategy('increase',price_pct=increase),
                'discount':Strategy('discount',discount_pct=discount,targets=(target,))}
    result=evaluate(fare,wage,initial,strategies)
    return dict(result,baseline=baseline,opening_cash=cash,profiles=[asdict(c) for c in customers],
                inputs=dict(fare=fare,wage=wage,increase=increase,discount=discount,target=target,cash=cash),
                disclaimer='Synthetic cohort assumptions; deterministic evaluation only. No CrewAI, Relate, Diagrid or Nasiko execution.')
