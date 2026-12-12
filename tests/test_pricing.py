from dataclasses import replace
import unittest
from pricing_engine import (Economy, Strategy, BASE_FARE, BASE_WAGE, CUSTOMERS,
                            run_week, apply_strategy, purchase, evaluate)

class PricingTests(unittest.TestCase):
    def test_baseline(self):
        _,r=run_week(Economy(),BASE_FARE,BASE_WAGE)
        self.assertEqual((r['modeled_revenue'],r['background_revenue'],r['revenue'],r['margin']), (460000,440000,900000,70000))
        self.assertEqual(r['units'],920)
        self.assertEqual(r['labor']+r['fixed_cost']+r['variable_cost'],830000)
    def test_wage_and_hours(self):
        _,r=run_week(Economy(),285,2500,Strategy('reduce_hours',employee='maya',hours_cut=5))
        self.assertEqual(r['maya_income'],29*2500)
        self.assertEqual(r['tomas_income'],37*2500)
        self.assertEqual(r['labor'],420000-34*1961-37*2400+66*2500)
    def test_affordability(self):
        _,r=run_week(Economy(),600,2500,Strategy('increase',price_pct=5))
        self.assertTrue(all(c['spend']<=max(0,c['available']) for c in r['customers']))
        self.assertTrue(all(c['units']>=0 for c in r['customers']))
        self.assertEqual(r['customers'][2]['units'],0)
        with self.assertRaises(ValueError):
            purchase(Economy(),CUSTOMERS[2],600,100)
    def test_price_and_discount(self):
        _,a=run_week(Economy(),500,2500)
        _,b=run_week(Economy(),500,2500,Strategy('increase',price_pct=5))
        _,d=run_week(Economy(),500,2500,Strategy('discount',discount_pct=15,targets=('leo',)))
        self.assertLessEqual(b['units'],a['units'])
        self.assertEqual(d['customers'][2]['price'],425)
        self.assertEqual(d['customers'][0]['price'],500)
        self.assertEqual(b['revenue'],440000+sum(c['spend']*c['cohort'] for c in b['customers']))
    def test_retention(self):
        c=replace(CUSTOMERS[2],units=0,missed_weeks=1)
        c,r=purchase(Economy(),c,285)
        self.assertEqual(r['units'],0)
        c,r=purchase(Economy(),c,285)
        self.assertEqual(r['units'],1)
        c,r=purchase(Economy(),c,285)
        self.assertEqual(r['units'],2)
    def test_closure(self):
        e,r=run_week(Economy(cash=1),600,3000)
        self.assertTrue(e.closed)
        self.assertLessEqual(r['cash'],0)
        with self.assertRaises(ValueError): run_week(e,285,1961)
    def test_controlled(self):
        a=evaluate(); self.assertEqual(a,evaluate())
        self.assertEqual(set(a['strategies']),{'maintain','increase','discount'})
        self.assertEqual(a['strategies']['increase'][0]['price'],525)
        self.assertTrue(all(r['price']==525 for r in a['strategies']['increase']))
        self.assertTrue(all(len(v)<=6 for v in a['strategies'].values()))
    def test_invalid(self):
        for s in (Strategy('increase',price_pct=6),Strategy('discount',discount_pct=15,targets=('nobody',)),Strategy('reduce_hours',employee='maya',hours_cut=11)):
            with self.assertRaises(ValueError): apply_strategy(Economy(),s)
        with self.assertRaises(ValueError): run_week(Economy(),-1,1961)

if __name__=='__main__': unittest.main()
