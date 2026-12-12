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


def check_tutorial(folder, route, capture_hash):
    """Reject obvious modal overlays. This heuristic cannot certify movement."""
    if hashlib.sha256(route.read_bytes()).hexdigest() not in {
            '21f19f4b6936ae1869afda44911abca8aeb9a34c49c0424569208d97260cde6b',
            '6f4df81b169523453ecb9e6b74cad98a0b5622532413fc991bd9dc30f67b5c34'}:
        return None
    names = ['dismissed'] + [f'{d}{i}_{j}' for d in ('Right','Left')
                             for i in range(3) for j in range(2)]
    saved = folder/'scene-check.json'
    if (folder/'dismissed.png').exists():
        from PIL import Image
        fractions = {}
        for name in names:
            with Image.open(folder/(name+'.png')) as im:
                if im.size != (1280,720):
                    raise ValueError('unexpected tutorial screenshot dimensions')
                crop = im.crop((350,120,930,510)).convert('L')
                fractions[name] = sum(crop.histogram()[:90])/(crop.width*crop.height)
    elif saved.is_file():
        record = json.loads(saved.read_text())
        if record['capture_sha256'] != capture_hash:
            raise ValueError('scene record belongs to another capture')
        fractions = record['dark_fraction']
    else:
        raise ValueError('missing tutorial screenshots and scene record')
    # Central region was ~81% dark with the dialog and 7-15% during movement.
    if set(fractions) != set(names) or any(not 0 <= v < .5 for v in fractions.values()):
        raise ValueError('possible tutorial overlay or incomplete scene evidence')
    return dict(capture_sha256=capture_hash, dark_fraction=fractions)


def extract(folder,route, *, include_gaps=False):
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
    if include_gaps:
        result['_gaps'] = all_gaps
    result['capture_sha256'] = hashlib.sha256((folder/'benchmark-frames.csv').read_bytes()).hexdigest()
    scene = check_tutorial(folder,route,result['capture_sha256'])
    if scene is not None:
        result['scene_check'] = scene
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
        cpu = re.findall(r'CPU Usage: Total: ([0-9.]+)%',text)
        if cpu:
            result['mean_rpcs3_cpu_pct_full_run'] = stats.mean(map(float,cpu))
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


def pool(results):
    """Combine complete movement gaps, retaining single-launch variability."""
    if len(results) < 3:
        raise ValueError('need at least three separate launches per ELF')
    if len({r['capture_sha256'] for r in results}) != len(results):
        raise ValueError('duplicate timing capture')
    for r in results[1:]:
        if any(r[k] != results[0][k] for k in ('inputs','initial_state','elf')):
            raise ValueError('different inputs, initial state or ELF')
    pooled = metrics([gap for r in results for gap in r['_gaps']])
    return dict(elf=results[0]['elf'], launches=len(results), pooled=pooled,
                individual_fps=[r['fps'] for r in results],
                individual_low1=[r['low1'] for r in results])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('route',type=Path)
    parser.add_argument('folders',type=Path,nargs='+')
    parser.add_argument('--pool',action='store_true',
                        help='print one JSON summary for repeated launches of a single ELF without writing stats')
    args=parser.parse_args()
    if args.pool:
        try:
            summary = pool([extract(f,args.route,include_gaps=True) for f in args.folders])
        except ValueError as e:
            parser.error(str(e))
        print(json.dumps(summary,indent=2))
        parser.exit()
    results=[extract(f,args.route) for f in args.folders]
    for r in results[1:]:
        if any(r[k]!=results[0][k] for k in ('inputs','initial_state')):
            parser.error('unmatched inputs or initial state')
    for path,r in zip(args.folders,results):
        if 'scene_check' in r:
            (path/'scene-check.json').write_text(json.dumps(r.pop('scene_check'),indent=2)+'\n')
        (path/'stats.json').write_text(json.dumps(r,indent=2)+'\n')
        print(path,round(r['fps'],3),[round(m['fps'],2) for m in r['windows']])
