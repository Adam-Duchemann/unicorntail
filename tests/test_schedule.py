import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bin'))
from schedules import valid, optimum

class TestSchedule(unittest.TestCase):
    def test_optimal(self):
        self.assertEqual(optimum([3,2,2],[]),4)
        self.assertEqual(optimum([3,2,2],[[0,1],[0,2]]),5)
        self.assertEqual(optimum([5,4,3,2],[[0,1],[2,3]]),9)
    def test_invalid(self):
        for starts in ([0,0,0],[0,1,3],[-1,3,3],[0,3,4],[0,3],None):
            self.assertFalse(valid([3,2,2],[[0,1],[0,2]],starts,5))
        self.assertTrue(valid([3,2,2],[[0,1],[0,2]],[0,3,3],5))

    def test_live_dispatch(self):
        from unittest.mock import patch
        import tempfile
        import schedules
        with tempfile.TemporaryDirectory() as directory, patch.object(schedules,'DATA',Path(directory)):
            (Path(directory)/'schedules.json').write_text('[{"durations":[3,2,2],"deps":[[0,1],[0,2]]}]')
            with patch.object(schedules,'call',return_value=('[0,3,3]',{})) as model:
                schedules.run(Path(directory)/'pass.jsonl',controls=False)
                self.assertEqual(model.call_count,1)
            with patch.object(schedules,'call',side_effect=[('[]',{}),('[0,3,3]',{})]) as model:
                schedules.run(Path(directory)/'fail.jsonl',controls=False)
                self.assertEqual([c.args[0] for c in model.call_args_list],['codex:gpt-6.2-sol','codex:gpt-6.2-astra'])
