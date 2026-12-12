#!/usr/bin/env python3
"""Original SWF bitmap grid and matched host-probe regression replays."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import resource
import statistics
import struct
import subprocess
import tempfile
import zlib

def bits(fields):
    s = ''.join(format(n & ((1 << width)-1), f'0{width}b') for n,width in fields)
    s += '0' * (-len(s)%8)
    return int(s,2).to_bytes(len(s)//8,'big')

def tag(number, data=b''):
    return struct.pack('<HI', number*64+63, len(data)) + data

def grid(count):
    rect = bits([(14,5),(0,14),(6400,14),(0,14),(4800,14)])
    body = rect + struct.pack('<HH',32*256,1)
    for i in range(count):
        pixel = bytes([255,i%256,i//256,(37*i)%256])
        body += tag(36,struct.pack('<HBHH',i+1,5,8,8)+zlib.compress(pixel*64))
    for i in range(768):
        matrix = bits([(0,1),(0,1),(14,5),(200*(i%32),14),(200*(i//32),14)])
        body += tag(26,struct.pack('<BHH',6,i+1,i%count+1)+matrix)
    body += tag(1)+tag(0)
    return b'FWS\x08'+struct.pack('<I',8+len(body))+body

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def replay(binary, swf, prefix, frames):
    result = subprocess.run([binary, swf, str(frames), 'cache', prefix],
                            capture_output=True, check=True, timeout=120)
    def rows(suffix):
        with Path(str(prefix)+suffix+'.csv').open() as f:
            return list(csv.DictReader(f))
    commands = rows('-rsx')
    timing = rows('')
    assert len(commands)==len(timing)==frames
    if swf.stem.startswith('grid'):
        assert all(int(c['accepted']) and int(c['input_draws'])>=768 for c in commands)
    snapshots = [digest(p) for p in sorted(prefix.parent.glob(prefix.name+'-*.rgba'))]
    signature = hashlib.sha256(json.dumps([commands,snapshots]).encode()).hexdigest()
    sample = timing[10:]
    means = {key:statistics.mean(float(t[key]) for t in sample)
             for key in ('logic_ms','render_ms','audio_ms')}
    return signature, means

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('--runs',type=int,default=5)
    args = parser.parse_args()
    assert args.runs>=3
    root = Path(__file__).resolve().parents[1]
    binaries = [args.base.resolve(),args.candidate.resolve()]
    report = dict(binaries=[digest(b) for b in binaries], runs=args.runs, scenarios={})
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        workloads = [root/'tests/fixtures'/f'{name}.swf' for name in ('interactive','tone')]
        for count in (16,128,384):
            path = folder / f'grid{count}.swf'
            path.write_bytes(grid(count))
            workloads.append(path)
        for movie in workloads:
            rec = dict(swf_sha256=digest(movie),base=[],candidate=[])
            for run in range(args.runs):
                for idx in ([0,1] if run%2==0 else [1,0]):
                    signature, means = replay(binaries[idx],movie,folder/'out',160)
                    if rec.setdefault('signature',signature)!=signature:
                        raise RuntimeError(f'Command or sampled image mismatch: {movie}')
                    rec[['base','candidate'][idx]].append(means)
            for label in ('base','candidate'):
                rec[label+'_median_render_ms']=statistics.median(s['render_ms'] for s in rec[label])
            report['scenarios'][movie.stem]=rec
    report['max_child_rss_kib_linux']=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
    print(json.dumps(report,indent=2))

if __name__=='__main__':
    main()
