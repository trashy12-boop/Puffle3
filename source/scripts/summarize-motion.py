#!/usr/bin/env python3
"""Read complete guest draw intervals in three independently marked movement windows."""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics as stats
from pathlib import Path


def metrics(gaps):
    g = sorted(gaps)
    if len(g) < 100:
        raise ValueError("need 100 complete draw intervals per window")
    n = len(g)
    def low(divisor):
        return 1000/stats.mean(g[-math.ceil(n/divisor):])
    return dict(samples=n, fps=1000/stats.mean(g),
                median_fps=stats.median(1000/t for t in g),
                low1=low(100), low01=low(1000) if n >= 1000 else None,
                median_ms=stats.median(g), p99_ms=g[math.ceil(.99*n)-1],
                worst_ms=max(g), over_100ms_pct=100*sum(t>100 for t in g)/n)


def extract(folder,route):
    run = json.loads((folder/'run.json').read_text())
    if run['status'] != 'route-completed-review-required':
        raise ValueError('incomplete route')
    if run['files']['scenario']['sha256'] != hashlib.sha256(route.read_bytes()).hexdigest():
        raise ValueError('scenario differs')
    log = (folder/'ruffle-ps3-dev.log').read_text()
    if re.findall(r'Benchmark input (\d+) guest_us',log) != list(map(str,range(1,15))):
        raise ValueError('missing or additional input')
    markers = re.findall(r'Benchmark scene (\w+) guest_us (\d+)',log)
    if [m[0] for m in markers] != ['startup','move0','stop0','move1','stop1','move2','stop2']:
        raise ValueError('missing or unexpected markers')
    with (folder/'benchmark-frames.csv').open() as f:
        rows = [tuple(int(r[k]) for k in ('completed_us','draw_gap_us','render_cpu_us'))
                for r in csv.DictReader(f)]
    if not rows or rows[-1][0] < int(markers[-1][1]):
        raise ValueError('truncated capture')
    if any(b[1]<=0 or b[0]-a[0]!=b[1] for a,b in zip(rows,rows[1:])):
        raise ValueError('discontinuity in draw capture')
    all_gaps = []
    render = []
    windows = []
    for i in range(3):
        start,end = (int(markers[j][1]) for j in (2*i+1,2*i+2))
        sample = [(dt/1000,cpu/1000) for t,dt,cpu in rows if start<=t-dt<t<=end]
        gaps = [s[0] for s in sample]
        all_gaps.extend(gaps)
        render.extend(s[1] for s in sample)
        windows.append(metrics(gaps))
    result = metrics(all_gaps)
    # These samples span the whole movie launch, including menus.
    core = folder/'ruffle-core.log'
    if core.is_file():
        text = core.read_text(errors='replace')
        pressure = [int(v) for v in re.findall(r'GC pressure .*?duration_us=(\d+)',text)]
        result.update(pressure_calls_full_run=len(pressure),
                      pressure_ms_full_run=sum(pressure)/1000,
                      median_pressure_ms=stats.median(pressure)/1000 if pressure else None,
                      nonzero_pcm='AUDIO nonzero PCM' in text)
    emulator = folder/'RPCS3.log'
    if emulator.is_file():
        text = emulator.read_text(errors='replace')
        peaks = re.findall(r'RAM Usage: \d+MB \(Peak: (\d+)MB\)',text)
        result.update(max_rpcs3_mb=max(map(int,peaks),default=None),
                      port_error_count=text.count('CELL_AUDIO_ERROR_PORT_NOT_RUN'))
    monitor = folder.with_name(folder.name+'-audio.json')
    if monitor.is_file():
        result['monitor'] = json.loads(monitor.read_text())
    motion = log.split('Benchmark scene move0 ')[1].split('Benchmark scene stop2 ')[0]
    ticks = re.findall(r'logic ([\d.]+)ms',motion)
    if ticks:
        result['median_logic_report_ms'] = stats.median(map(float,ticks))
    result['motion_draw_failures'] = sum(map(int,re.findall(r'failures (\d+)',motion)))
    result.update(windows=windows,render_ms=stats.mean(render),
        peak_rust_kib=max(map(int,re.findall(r'Rust heap live \d+ KiB peak (\d+)',log))),
        peak_c_allocated_kib=max(map(int,re.findall(r'C heap: arena \d+ KiB allocated (\d+)',log))),
        elf=run['files']['executable']['sha256'],
        inputs={k:run['files'][k]['sha256'] for k in ('rpcs3','swf','scenario','config.yml')},
        initial_state=run['initial_state'], review='check screenshots for actual gameplay')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('route',type=Path)
    parser.add_argument('folders',type=Path,nargs='+')
    args=parser.parse_args()
    results=[extract(f,args.route) for f in args.folders]
    for r in results[1:]:
        if any(r[k]!=results[0][k] for k in ('inputs','initial_state')):
            parser.error('unmatched inputs or initial state')
    for path,r in zip(args.folders,results):
        (path/'stats.json').write_text(json.dumps(r,indent=2)+'\n')
        print(path,round(r['fps'],3),[round(m['fps'],2) for m in r['windows']])
