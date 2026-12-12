import runpy
import tempfile
import unittest
from pathlib import Path

summarize = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/summarize-draws.py'))['summarize']

class DrawSummary(unittest.TestCase):
    def test_tail_and_discontinuity(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)/'capture.csv'
            lines = ['completed_us,draw_gap_us,render_cpu_us','1,0,0']
            time = 1
            for gap in [10000]*990+[20000]*9+[100000]:
                time += gap
                lines.append(f'{time},{gap},2300')
            p.write_text('\n'.join(lines))
            r = summarize(p,1,1000)
            self.assertAlmostEqual(r['average_fps'],1e9/(time-1))
            self.assertEqual(r['median_fps'],100)
            self.assertEqual(r['low_0_1_fps'],10)
            self.assertAlmostEqual(r['low_1_fps'],1e6/28000)
            self.assertEqual(r['over_two_32hz_periods_pct'],0.1)
            with self.assertRaises(ValueError):
                summarize(p,1,1001)
            lines[-1] = '2,0,0'
            p.write_text('\n'.join(lines))
            with self.assertRaises(ValueError):
                summarize(p,1,1000)
