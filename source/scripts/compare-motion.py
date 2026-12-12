#!/usr/bin/env python3
"""Compare two reviewed, matched groups of PS3 movement captures."""
import argparse
import json
from pathlib import Path
import runpy

motion = runpy.run_path(str(Path(__file__).with_name('summarize-motion.py')))


def compare(reference, candidate):
    runs = reference + candidate
    if len(reference) != len(candidate) or len(reference) < 3:
        raise ValueError('use equally sized groups of at least three launches')
    if any(r['inputs'] != runs[0]['inputs'] or r['initial_state'] != runs[0]['initial_state']
           for r in runs):
        raise ValueError('unmatched input hashes or profiles')
    if len({r['capture_sha256'] for r in runs}) != len(runs):
        raise ValueError('duplicate capture across groups')
    if any(r['motion_draw_failures'] for r in runs):
        raise ValueError('draw failures detected')
    if reference[0]['elf'] == candidate[0]['elf']:
        raise ValueError('identical ELF hashes')
    groups = {}
    for label, group in [('reference', reference), ('candidate', candidate)]:
        result = motion['pool'](group)
        result['runs'] = [{k:v for k,v in r.items() if k not in (
            '_gaps','inputs','initial_state','scene_check','windows','monitor','review','elf')}
                          for r in group]
        groups[label] = result
    a,b = [groups[label]['pooled'] for label in ('reference','candidate')]
    delta = {k:100*(b[k]/v-1) for k,v in a.items()
             if k != 'samples' and v and b[k] is not None}
    return dict(route_sha256=runs[0]['inputs']['scenario'], **groups, change_pct=delta)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('route', type=Path)
    parser.add_argument('--reference', nargs='+', type=Path, required=True)
    parser.add_argument('--candidate', nargs='+', type=Path, required=True)
    args = parser.parse_args()

    def read(paths):
        return [dict(motion['extract'](p,args.route,include_gaps=True), run=p.name) for p in paths]

    try:
        print(json.dumps(compare(read(args.reference),read(args.candidate)),indent=2))
    except ValueError as exc:
        parser.error(str(exc))
