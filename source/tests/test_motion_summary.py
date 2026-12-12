import hashlib
import json
import runpy
import tempfile
import unittest
from pathlib import Path

module = runpy.run_path(str(Path(__file__).resolve().parents[1]/'scripts/summarize-motion.py'))


class MotionSummary(unittest.TestCase):
    def test_tail(self):
        m = module['metrics']([10]*990+[20]*9+[100])
        self.assertAlmostEqual(m['low1'],1000/28)
        self.assertEqual(m['low01'],10)
        self.assertIsNone(module['metrics']([10]*500)['low01'])
        with self.assertRaises(ValueError):
            module['metrics']([10]*99)

    def test_scene_alignment(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            route = root/'route'
            route.write_bytes(b'synthetic')
            files = {k:{'sha256':hashlib.sha256(route.read_bytes()).hexdigest()}
                     for k in ('executable','scenario','rpcs3','config.yml','swf')}
            (root/'run.json').write_text(json.dumps(dict(files=files,initial_state={},
                status='route-completed-review-required')))
            log = 'Rust heap live 50 KiB peak 100 KiB\nC heap: arena 100 KiB allocated 80 KiB\n'
            log += ''.join(f'Benchmark input {n} guest_us 0\n' for n in range(1,15))
            log += 'Benchmark scene startup guest_us 0\n'
            for i in range(3):
                log += f'Benchmark scene move{i} guest_us {i*2000000+5000}\n'
                log += f'Benchmark scene stop{i} guest_us {i*2000000+1015000}\n'
            logfile = root/'ruffle-ps3-dev.log'
            logfile.write_text(log)
            capture = root/'benchmark-frames.csv'
            csv = 'completed_us,draw_gap_us,render_cpu_us\n0,0,0\n'
            csv += ''.join(f'{i*10000},10000,500\n' for i in range(1,503))
            capture.write_text(csv)
            (root/'ruffle-core.log').write_text('GC pressure before=98 after=83 duration_us=50000\n')
            (root/'RPCS3.log').write_text('RAM Usage: 500MB (Peak: 710MB)')
            r = module['extract'](root,route)
            self.assertEqual(r['max_rpcs3_mb'],710)
            self.assertEqual(r['median_pressure_ms'],50)
            self.assertEqual(r['samples'],300)
            self.assertEqual(r['fps'],100)
            self.assertEqual(r['render_ms'],0.5)
            logfile.write_text(log+'Benchmark input 99 guest_us 1\n')
            with self.assertRaises(ValueError):
                module['extract'](root,route)
            logfile.write_text(log)
            capture.write_text(csv.replace('20000,10000,500','20000,9000,500',1))
            with self.assertRaises(ValueError):
                module['extract'](root,route)

    def test_pool(self):
        runs = [dict(module['metrics'](g), _gaps=g, inputs={}, initial_state={},
                     elf='a', capture_sha256=str(i))
                for i,g in enumerate(([10]*500,[20]*300,[30]*200))]
        summary = module['pool'](runs)
        self.assertAlmostEqual(summary['pooled']['fps'],1000/17)
        self.assertAlmostEqual(summary['pooled']['low01'],1000/30)
        for invalid in (runs[:2],runs+[runs[0]]):
            with self.assertRaises(ValueError):
                module['pool'](invalid)
        for k in ('elf','inputs','initial_state'):
            with self.assertRaises(ValueError):
                module['pool'](runs[:2]+[dict(runs[2],**{k:'changed'})])

    def test_tutorial_overlay(self):
        from PIL import Image
        route = Path(__file__).resolve().parents[1]/'validation/sm63-exclusive/route-motion.json'
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            im = Image.new('L',(1280,720),160)
            for step in json.loads(route.read_text())['steps']:
                if step.get('capture','').startswith(('Right','Left','dismissed')):
                    im.save(root/(step['capture']+'.png'))
            check = module['check_tutorial']
            record = check(root,route,'hash')
            self.assertIsNotNone(record)
            Image.new('L',im.size,60).save(root/'Left2_1.png')
            with self.assertRaisesRegex(ValueError,'overlay'):
                check(root,route,'hash')
            for path in root.glob('*.png'):
                path.unlink()
            (root/'scene-check.json').write_text(json.dumps(record))
            self.assertEqual(record,check(root,route,'hash'))
            with self.assertRaisesRegex(ValueError,'another capture'):
                check(root,route,'other')

    def test_group_comparison(self):
        compare = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                     'scripts/compare-motion.py'))['compare']
        def captures(elf, gap):
            gaps = [gap]*400
            return [dict(module['metrics'](gaps), _gaps=gaps, inputs={'scenario':'s'},
                         initial_state={}, elf=elf, capture_sha256=elf+str(i),
                         motion_draw_failures=0) for i in range(3)]
        a, b = captures('a',20),captures('b',16)
        self.assertAlmostEqual(compare(a,b)['change_pct']['fps'],25)
        for key,value in [('elf','a'),('inputs',{}),('initial_state',{'changed':True}),
                          ('capture_sha256','a0'),('motion_draw_failures',1)]:
            with self.assertRaises(ValueError):
                compare(a,[dict(b[0],**{key:value})]+b[1:])
        with self.assertRaises(ValueError):
            compare(a,b[:2])
