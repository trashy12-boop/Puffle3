#!/usr/bin/env python3
"""Paired CPU submission timings. No GPU, frame pacing or gameplay FPS."""
import argparse
import csv
import io
import json
from pathlib import Path
import statistics
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('baseline', help='Git revision in the current source tree')
parser.add_argument('--runs', type=int, default=7)
args = parser.parse_args()
if args.runs < 3:
    parser.error('need at least three pairs')

def run(*cmd):
    return subprocess.check_output(cmd, cwd=root, text=True)

with tempfile.TemporaryDirectory() as folder:
    temp = Path(folder)
    old = temp / 'original.c'
    rev = run('git', 'rev-parse', '--verify', args.baseline+'^{commit}').strip()
    old.write_text(run('git', 'show', rev+':source/src/rsx_renderer.c'))
    flags = '-std=c11 -O2 -Wall -Wextra -Werror -Itests -Itests/mock -Iinclude'.split()
    for label, src in [('base', old), ('new', 'src/rsx_renderer.c')]:
        run('cc', *flags, src, 'src/pixel_convert.c', 'tests/bench_texture_lookup.c',
            '-o', temp / label)
    samples = {}
    for i in range(args.runs):
        for label in (['base', 'new'] if i%2 == 0 else ['new', 'base']):
            for row in csv.DictReader(io.StringIO(run(temp / label))):
                kind = 'bitmap' if int(row['persistent']) else 'transient'
                key = kind + '-' + row['textures']
                counters = [int(row[k]) for k in ('batches', 'hits')]
                rec = samples.setdefault(key, dict(base=[], new=[], counters=counters))
                if counters != rec['counters']:
                    raise RuntimeError('Changed batch/hit counts for '+key)
                rec[label].append(float(row['ns_per_draw']))
    for rec in samples.values():
        for label in ('base','new'):
            assert len(rec[label]) == args.runs
            rec[label+'_median'] = statistics.median(rec[label])
        rec['time_saved_pct'] = round(100*(1-rec['new_median']/rec['base_median']),2)
    print(json.dumps(dict(baseline=rev, compiler=run('cc','--version').splitlines()[0],
                          flags=flags, unit='CPU ns/draw', samples=samples), indent=2))
