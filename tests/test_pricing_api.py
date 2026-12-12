import unittest
from pricing_api import compare

class ControlledPricingTests(unittest.TestCase):
    def test_accounting(self):
        d=compare()
        b=d['baseline']
        self.assertEqual((b['revenue'],b['modeled_revenue'],b['background_revenue'],b['margin']),(900000,460000,440000,70000))
        self.assertEqual(b['units'],920)
        self.assertEqual(d['mode'],'controlled')
    def test_identical_initial_and_target(self):
        d=compare(target='priya',increase=4,discount=20)
        self.assertEqual(d['strategies']['increase'][0]['price'],520)
        a=d['strategies']['discount'][0]['customers']
        self.assertEqual(next(x for x in a if x['id']=='priya')['price'],400)
        self.assertTrue(all(x['price']==500 for x in a if x['id']!='priya'))
    def test_assumptions(self):
        d=compare(profiles={'leo':{'elasticity':300,'loyalty':10}})
        self.assertEqual(next(c for c in d['profiles'] if c['id']=='leo')['elasticity'],300)
        self.assertEqual(d['baseline']['revenue'],900000)
        for bad in ({'nobody':{}},{'leo':{'income':999}},{'leo':{'elasticity':501}},{'leo':{'loyalty':True}}):
            with self.assertRaises(ValueError):compare(profiles=bad)
    def test_reproducible(self):
        self.assertEqual(compare(),compare())
    def test_no_post_closure_weeks(self):
        d=compare(fare=600,wage=3000,cash=1)
        self.assertTrue(all(len(rows)==1 and rows[0]['closed'] for rows in d['strategies'].values()))

if __name__=='__main__':unittest.main()
