import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from routebench import cost, choose, check

class RoutingTest(unittest.TestCase):
    def test_bill(self):
        self.assertAlmostEqual(cost('sol',dict(input_tokens=1000000,cached_input_tokens=500000,output_tokens=100000)),2.05)
    def test_escalate(self):
        self.assertEqual(choose(True),'sol')
        self.assertEqual(choose(False),'astra')
    def test_check(self):
        self.assertTrue(check('rank','select acct,id from (select *,dense_rank() over(partition by acct order by val desc) r from events where val is not null) where r<=2',1))
        self.assertFalse(check('rank','select acct,id from events',1))
        self.assertFalse(check('rank','delete from events',1))

    def test_oracles(self):
        from sql_checks import reference
        events = [(1,1,0,-5),(2,1,1,4),(3,1,1,3),(4,1,2,-5),(5,1,3,1),(6,1,8,None)]
        spans = [(1,0,10),(1,1,2),(1,4,6),(1,10,12)]
        expected = {
            'fifo': [(3,2),(5,1)], 'latest': [(1,1)], 'rank': [(1,2),(1,3)],
            'window': [(1,1),(2,3),(3,3),(4,3),(5,4),(6,2)],
            'asof': [(1,None),(2,-5),(3,-5),(4,3),(5,-5),(6,1)],
            'streak': [(1,1,1)], 'islands': [(1,0,12)], 'capacity': [(1,2,3)]}
        for task, result in expected.items():
            self.assertCountEqual(reference(task, events, spans), result, task)

    def test_cost_includes_failures(self):
        from routebench import evaluate
        failed = dict(usage=dict(input_tokens=1000000, cached_input_tokens=0,output_tokens=0),
                      gate=False, passed=False)
        result = evaluate({'fifo':dict(sol=failed,astra=dict(failed,passed=True))})
        self.assertEqual(result['checked']['cost'],10)
        self.assertEqual(result['checked']['passed'],1)
        self.assertEqual(result['checked']['calls'],2)
        self.assertEqual(result['previous']['cost'],8)
        # A hidden failure may not influence routing.
        result = evaluate({'fifo':dict(sol=dict(failed,gate=True),astra=dict(failed,passed=True))})
        self.assertEqual(result['checked']['passed'],0)
        self.assertEqual(result['checked']['cost'],2)

    def test_strong_prior_and_cache(self):
        from routebench import evaluate
        r = dict(usage=dict(input_tokens=1000000,cached_input_tokens=1000000,output_tokens=0),gate=True,passed=True)
        table = evaluate({'schedule':dict(sol=r,astra=r)}, strong={'schedule'})
        self.assertEqual(table['previous']['cold'],8)
        self.assertEqual(table['previous']['cost'],.4)
        self.assertEqual(table['checked']['cost'],.1)
