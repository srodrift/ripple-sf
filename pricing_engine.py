"""RIPPLE 2.0 controlled pricing model. All money is integer cents.
Synthetic assumptions, not measured customer behavior or AI execution.
"""
from dataclasses import dataclass, replace, asdict
from fractions import Fraction

BASE_PRICE = 500
BASE_FARE = 285
BACKGROUND = 440000
BASE_LABOR = 420000
FIXED_COST = 272000
UNIT_COST = 150
BASE_WAGE = 1961
WEEKS = 6

@dataclass(frozen=True)
class Customer:
    id: str
    income: int
    fixed: int
    savings: int
    trips: int
    baseline_units: int
    cohort: int = 40
    elasticity: int = 100  # percent: 150 means elasticity 1.5
    loyalty: int = 50  # 0..100; affects return after loss
    alternative: str = 'home coffee'
    units: int | None = None
    missed_weeks: int = 0

CUSTOMERS = (
    Customer('daniel',190000,135000,20000,10,6,elasticity=80,loyalty=65,alternative='coffee at work'),
    Customer('priya',105000,76000,8000,6,9,elasticity=150,loyalty=75,alternative='home workspace'),
    Customer('leo',43000,34000,1000,14,4,elasticity=210,loyalty=35,alternative='home coffee'),
    Customer('ruth',150000,112000,12000,8,4,elasticity=110,loyalty=70,alternative='home coffee'),
)

@dataclass(frozen=True)
class Economy:
    customers: tuple[Customer, ...] = CUSTOMERS
    price: int = BASE_PRICE
    discount_pct: int = 0
    discount_targets: tuple[str, ...] = ()
    maya_hours: int = 34
    tomas_hours: int = 37
    cash: int = 300000  # illustrative opening reserve
    closed: bool = False

@dataclass(frozen=True)
class Strategy:
    action: str = 'maintain'
    price_pct: int = 0
    discount_pct: int = 0
    targets: tuple[str, ...] = ()
    employee: str = ''
    hours_cut: int = 0

STRATEGIES = {
    'maintain': Strategy(),
    'increase': Strategy('increase',price_pct=5),
    'discount': Strategy('discount',discount_pct=15,targets=('leo',)),
}


def check_int(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f'{label} must be an integer in [{lo}, {hi}]')


def effective_price(e, customer):
    return (e.price * (100-e.discount_pct) + 50)//100 if customer.id in e.discount_targets else e.price


def budget(c, fare):
    return c.income-c.fixed-c.savings-c.trips*fare


def apply_strategy(e, s):
    if e.closed:
        raise ValueError('business closed')
    if s.action in ('maintain','accept_lower_margin'):
        return e
    if s.action == 'increase':
        check_int(s.price_pct,1,5,'price increase')
        price=(e.price*(100+s.price_pct)+50)//100
        check_int(price,100,1500,'coffee price')
        return replace(e,price=price,discount_pct=0,discount_targets=())
    if s.action == 'discount':
        check_int(s.discount_pct,1,25,'discount')
        if not s.targets or not set(s.targets) <= {c.id for c in e.customers}:
            raise ValueError('unknown or empty discount targets')
        return replace(e,discount_pct=s.discount_pct,discount_targets=tuple(sorted(set(s.targets))))
    if s.action == 'reduce_hours':
        check_int(s.hours_cut,1,10,'hours cut')
        if s.employee not in ('maya','tomas'):
            raise ValueError('unknown employee')
        field=s.employee+'_hours'
        if s.hours_cut > getattr(e,field):
            raise ValueError('cannot cut more hours than worked')
        return replace(e,**{field:getattr(e,field)-s.hours_cut})
    raise ValueError('unknown strategy')


def demand(c, fare, price):
    """Controlled, deterministic ceiling, not a fitted empirical demand curve."""
    check_int(c.elasticity,0,500,'elasticity')
    check_int(c.loyalty,0,100,'loyalty')
    available=budget(c,fare)
    pressure=Fraction(max(0,budget(c,BASE_FARE)-available),max(1,budget(c,BASE_FARE)))
    factor=1-Fraction(c.elasticity,100)*Fraction(price-BASE_PRICE,BASE_PRICE)-pressure/2
    desired=max(0,int(c.baseline_units*factor))
    cap=max(0,available//price)
    units=min(desired,cap)
    previous=c.baseline_units if c.units is None else c.units
    # A lapsed regular cannot immediately recover their full former frequency.
    if previous == 0 and c.missed_weeks and units:
        units=min(units,1 if c.loyalty >= 50 or c.missed_weeks >= 2 else 0)
    elif c.missed_weeks and units > previous:
        units=min(units,previous+1)
    return units,cap


def purchase(e,c,fare,proposed=None):
    p=effective_price(e,c)
    expected,cap=demand(c,fare,p)
    units=expected if proposed is None else proposed
    check_int(units,0,expected,'purchase units (demand and affordability ceiling)')
    previous=c.baseline_units if c.units is None else c.units
    missed=(c.missed_weeks+1 if units==0 else (c.missed_weeks if units<c.baseline_units else 0))
    reason=('switch to '+c.alternative if units==0 else 'reduce purchases' if units<c.baseline_units else 'continue purchasing' if units==c.baseline_units else 'increase purchases')
    return replace(c,units=units,missed_weeks=missed),dict(id=c.id,cohort=c.cohort,previous_units=previous,baseline_units=c.baseline_units,units=units,price=p,spend=units*p,available=budget(c,fare),remaining=budget(c,fare)-units*p,affordability_cap=cap,reason=reason,
        baseline_price=BASE_PRICE,baseline_spend=c.baseline_units*BASE_PRICE,
        baseline_available=budget(c,BASE_FARE),baseline_remaining=budget(c,BASE_FARE)-c.baseline_units*BASE_PRICE,
        transit_cost=c.trips*fare,baseline_transit_cost=c.trips*BASE_FARE,
        elasticity=c.elasticity,loyalty=c.loyalty,missed_weeks=missed,
        substitution_preference=c.alternative,deterministic_demand_cap=expected)


def settle(e,rows,wage):
    check_int(wage,BASE_WAGE,3000,'minimum wage')
    units=sum(r['units']*r['cohort'] for r in rows)
    modeled=sum(r['spend']*r['cohort'] for r in rows)
    maya=e.maya_hours*max(wage,BASE_WAGE)
    tomas=e.tomas_hours*max(wage,2400)
    labor=BASE_LABOR-34*BASE_WAGE-37*2400+maya+tomas
    revenue=modeled+BACKGROUND
    margin=revenue-labor-FIXED_COST-units*UNIT_COST
    cash=e.cash+margin
    closed=cash<=0
    metrics=dict(modeled_revenue=modeled,background_revenue=BACKGROUND,revenue=revenue,units=units,labor=labor,fixed_cost=FIXED_COST,variable_cost=units*UNIT_COST,margin=margin,cash=cash,closed=closed,closure_reason='cash exhausted' if closed else None,maya_hours=e.maya_hours,tomas_hours=e.tomas_hours,maya_income=maya,tomas_income=tomas,active_cohort_weight=sum(r['cohort'] for r in rows if r['units']>0),total_cohort_weight=sum(r['cohort'] for r in rows))
    return replace(e,cash=cash,closed=closed),metrics


def run_week(e,fare,wage,strategy=Strategy(),proposals=None):
    check_int(fare,0,600,'fare')
    e=apply_strategy(e,strategy)
    outcomes=[purchase(e,c,fare,None if proposals is None else proposals[c.id]) for c in e.customers]
    customers,rows=zip(*outcomes)
    e,metrics=settle(replace(e,customers=customers),rows,wage)
    return e,dict(metrics,price=e.price,customers=list(rows),strategy=asdict(strategy))


def evaluate(fare=500,wage=2500,initial=Economy(),strategies=None):
    """Same opening state; each controlled strategy is applied once, not compounded."""
    results={}
    for name,strategy in (STRATEGIES if strategies is None else strategies).items():
        e=initial
        weeks=[]
        for week in range(1,WEEKS+1):
            if e.closed:
                break
            e,row=run_week(e,fare,wage,strategy if week==1 else Strategy())
            weeks.append(dict(row,week=week))
        results[name]=weeks
    return dict(mode='controlled',background_revenue_assumption='fixed at $4,400 while open; not price-sensitive',closure_rule='stop after first week with cash <= 0',strategies=results)
