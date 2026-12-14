"""Run paired D3D12 timings and compare the occupied light bins to the stock shader."""
from __future__ import annotations

import argparse
import csv
from contextlib import chdir
import hashlib
import json
import math
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parents[3] / 'artifacts'
HD = ART / 'WayfinderHD13'
OUT = ART / 'WayfinderCore' / 'bench'
STOCK = HD / 'native.cso'
BASE = HD / 'combined.dxil'
TOWNS = (1, 40, 75, 103, 109)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    vc = next(Path('C:/Program Files/Microsoft Visual Studio').glob('*/Community/VC/Auxiliary/Build/vcvars64.bat'))
    shutil.copyfile(HERE / 'probe.cpp', OUT / 'probe.cpp')
    (OUT / 'build.cmd').write_text(
        f'@call "{vc}" >nul\n'
        '@cl /nologo /utf-8 /O2 /EHsc /std:c++20 probe.cpp /Fe:probe.exe /link d3d12.lib dxgi.lib\n',
        encoding='mbcs')
    subprocess.run(['cmd', '/c', 'build.cmd'], cwd=OUT, check=True)


def fixtures():
    """Use the same HD13 tile variants as its oracle without writing to HD13."""
    sys.path.insert(0, str(HD))
    with chdir(HD):
        import town_compare as tc

    tc.D = OUT
    tc.pm = None
    base = HD / 'mods/WayfinderHD13/WayfinderHD13.mpq'
    shutil.copyfile(HD / 'sim.exe', OUT / 'sim.exe')

    def table(root, lv):
        refs = read(root / ('data/hd/env/preset/' + tc.names[lv][0] + '.json'))
        result = {}
        for path in refs['specialTiles']:
            file = root / path.lower().replace('\\', '/')
            result[file.name] = tc.rawgroups(file if file.exists() else HD / 'native' / file.name)
        return result

    tc.table = table
    stations = read(ART / 'WayfinderW3/stations.json')
    camps = {item[0]: line for item, line in zip(read(ART / 'PMNav4/ref.json'), read(HD / 'town.json'))}
    seeds = [int(s) for s in stations if int(s) in camps][:4]
    shots = {(g, 1): camps[g] for g in seeds}
    for sample in tc.simulate(base, seeds):
        shots[sample[0], sample[1]] = tc.line(base, sample)
    return seeds, shots, stations


def cases(warm, rounds):
    seeds, shots, stations = fixtures()
    rows = []

    def emit(scene, ix, g, lv, frame, fresh=False, batch=1):
        # Timestamp the first dispatch separately. The remaining dispatches
        # replay the same view in place to isolate stable cache-hit costs.
        payload = frame.strip().split(maxsplit=2)[2]
        # Reverse the order again every seed cycle, so every seed sees both
        # AB and BA in a full set of eight measured rounds.
        reverse = (ix ^ (ix // len(seeds))) & 1
        row = f'0 30 17 {reverse} {int(fresh)} {batch} 16 {payload}'
        rows.append((scene, ix, g, lv, row))

    for ix in range(-warm, rounds):
        g, h = seeds[ix % len(seeds)], seeds[(ix+1) % len(seeds)]
        for act, lv in enumerate(TOWNS, 1):
            # Read back the cold result before allowing any retry.
            emit(f'cold_A{act}', ix, g, lv, shots[g, lv], True)
            emit(f'hit_A{act}', ix, g, lv, shots[g, lv], False, 9)
            emit(f'swap_A{act}', ix, h, lv, shots[h, lv])
        # After A5 seed replacement, enter the marsh, walk and jump to Kurast.
        def outdoor(lv, step):
            _, act, _, u, v, _ = next(s for s in stations[str(h)] if s[0] == lv)
            x, z = 2*(u+step), 2*(v+step)
            return f'0 0 {x} {z} {x} {z} 47.625 {2*u} {2*v} {304.625+act}'
        emit('enter_6', ix, h, 6, outdoor(6, 0))
        for step in range(1, 5):
            emit('walk_6', ix, h, 6, outdoor(6, step))
        emit('enter_80', ix, h, 80, outdoor(80, 0))
        emit('walk_80', ix, h, 80, outdoor(80, 1))
    return rows


def lighting():
    # Deliberately include all private light tags behind a normal-light prefix.
    tags = [47, 48, *range(128, 153), 175, 176, *range(224, 229), *range(288, 323)]
    extra = ' '.join(f'{i % 27} {i % 31} {r + .625}' for i, r in enumerate(tags))
    for gx, gy in ((4, 4), (15, 9), (30, 17)):
        for n in (0, 1, 32, 96, 216, 217, 250):
            if n >= 216 and gx != 4:
                continue
            for marked in (False, True):
                yield f'1 {gx} {gy} {int(marked)} 1 1 {n} 0 20 ' + (extra if marked else '')


def measure(shader, rounds, warm):
    build()
    rows = cases(warm, rounds)
    controls = list(lighting())
    sources = (STOCK, BASE, shader)
    hashes = [sha(s) for s in sources]
    files = []
    for source, digest in zip(sources, hashes):
        destination = OUT / (digest + '.cso')
        if not destination.exists() or sha(destination) != digest:
            shutil.copyfile(source, destination)
        files.append(destination)
    text = '\n'.join(controls + [r[-1] for r in rows]) + '\n'
    proc = subprocess.run([OUT / 'probe.exe', *files], cwd=OUT, text=True, encoding='utf8',
                          input=text, stdout=subprocess.PIPE, timeout=max(240, rounds*15))
    proc.check_returncode()
    gpu, *results = proc.stdout.splitlines()
    light_checks = []
    for line, control in zip(results, controls):
        _, gx, gy, marked, _, _, n, *_ = map(int, control.split()[:7])
        kind, total, peak, nonempty = line.split()
        if kind != 'light' or bool(int(total)) != bool(n) or (n >= 216 and int(peak) != n):
            raise ValueError((line, control))
        light_checks.append(dict(grid=[gx, gy], ordinary=n, markers=bool(marked),
                                 total=int(total), peak=int(peak), nonempty=int(nonempty)))

    pairs = []
    for (scene, ix, g, lv, _), line in zip(rows, results[len(controls):], strict=True):
        values = line.split()
        elapsed = {}
        for offset in (0, 7):
            side, first, hot, state, seed, area, act = values[offset:offset+7]
            old = side == '1' or hashes[1] == hashes[2]
            expected = 0x4e415631 if old else 0x57460103
            actual = int(state), int(seed), int(area), int(act)
            want = expected, g, lv, 1 + sum(lv >= i for i in TOWNS[1:])
            if actual != want:
                raise ValueError(f'{scene} round {ix} shader {side} got {actual}, expected {want}')
            elapsed[int(side)] = float(first), float(hot)
        if ix >= 0:
            j = int(scene.startswith('hit_'))
            a, b = elapsed[1][j], elapsed[2][j]
            if min(a, b) <= 0:
                raise ValueError('invalid timestamp')
            pairs.append(dict(scene=scene, round=ix, seed=g, level=lv, first=int(values[0]),
                              hd13_us=a, core_us=b, ratio=b/a))
    summary = {}
    for label in dict.fromkeys(p['scene'] for p in pairs):
        group = [p for p in pairs if p['scene'] == label]
        stats = {'n':len(group)}
        for key in ('hd13_us','core_us'):
            samples = sorted(p[key] for p in group)
            stats[key] = round(statistics.median(samples), 3)
            stats[key[:-3] + '_p95_us'] = round(samples[math.ceil(.95*len(samples))-1], 3)
        delta = 100*(statistics.median(p['ratio'] for p in group)-1)
        stats['paired_delta_pct'] = round(delta, 2)
        summary[label] = stats
        print(f'{label:12} {stats["hd13_us"]:9.3f} -> {stats["core_us"]:9.3f} us {delta:+.2f}%')
    report = dict(gpu=gpu, rounds=rounds, warmup=warm, grid=[30,17], ordinary=16,
                  shader_sha256=dict(zip(('stock','baseline','candidate'),hashes)),
                  summary=summary, native_light_checks=light_checks)
    with (OUT / 'pairs.csv').open('w', newline='') as out:
        writer = csv.DictWriter(out, fieldnames=list(pairs[0]))
        writer.writeheader()
        writer.writerows(pairs)
    (OUT / 'report.json').write_text(json.dumps(report, indent=2))
    print(f'{gpu}: {len(light_checks)} lighting cases, {len(pairs)} paired timestamps')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('shader', type=Path)
    parser.add_argument('--rounds', type=int, default=16)
    parser.add_argument('--smoke', action='store_true')
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error('rounds must be positive')
    measure(args.shader.resolve(), 2 if args.smoke else args.rounds, 1 if args.smoke else 3)

