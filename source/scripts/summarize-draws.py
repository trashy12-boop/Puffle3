#!/usr/bin/env python3
"""Summarize matched native benchmark-frames.csv captures, never host replay CSVs."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median

def summarize(path, start, frames):
    with path.open() as f:
        rows = list(csv.DictReader(f))
    if not rows or list(rows[0]) != ['completed_us','draw_gap_us','render_cpu_us']:
        raise ValueError(f'{path}: expected a native draw capture')
    if start < 1 or frames < 1000 or len(rows) < start+frames:
        raise ValueError('need a preceding draw and at least 1000 complete intervals')
    gaps = []
    for i in range(start,start+frames):
        gap = int(rows[i]['draw_gap_us'])
        if gap <= 0 or gap != int(rows[i]['completed_us'])-int(rows[i-1]['completed_us']):
            raise ValueError(f'{path}: timing discontinuity at draw {i}')
        gaps.append(gap)
    gaps.sort()
    def low(divisor):
        return 1e6 / mean(gaps[-math.ceil(frames/divisor):])
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                average_fps=1e6/mean(gaps), median_fps=median(1e6/t for t in gaps),
                low_1_fps=low(100), low_0_1_fps=low(1000),
                mean_ms=mean(gaps)/1000, median_ms=median(gaps)/1000,
                p99_ms=gaps[math.ceil(.99*frames)-1]/1000,
                p999_ms=gaps[math.ceil(.999*frames)-1]/1000,
                over_two_32hz_periods_pct=100*sum(t>62500 for t in gaps)/frames,
                render_cpu_ms=mean(int(r['render_cpu_us']) for r in rows[start:start+frames])/1000)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base','candidate'):
        parser.add_argument('--'+name, type=Path, nargs='+', required=True)
    parser.add_argument('--start',type=int,default=1)
    parser.add_argument('--frames',type=int,required=True)
    args = parser.parse_args()
    if len(args.base)<3 or len(args.base)!=len(args.candidate):
        parser.error('provide at least three matched pairs for one reviewed scene')
    report = dict(start=args.start,frames=args.frames)
    seen = set()
    for label in ('base','candidate'):
        runs = [summarize(p,args.start,args.frames) for p in getattr(args,label)]
        for r in runs:
            if r['sha256'] in seen:
                parser.error('duplicate capture, supply independent runs')
            seen.add(r['sha256'])
        report[label] = runs
        report[label+'_median'] = {k:median(r[k] for r in runs) for k in runs[0] if k!='sha256'}
    report['fps_change_pct'] = {
        k:100*(report['candidate_median'][k]/v-1)
        for k,v in report['base_median'].items() if k.endswith('_fps')}
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    main()
