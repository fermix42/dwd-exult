"""Native inactive-map IFIX regression in a disposable synthetic three-map world.

Requires a checkpoint from a marked disposable run and an existing local synthetic
terrain patch. Neither original resources nor ordinary saves/configs are edited.
This tests native loading metadata, not original campaign traversal.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import time

from driver import BASE, Driver


def flex(members):
    data = bytearray(128 + 8 * len(members))
    title = b'Exult map loading test\0'
    data[:len(title)] = title
    struct.pack_into('<III', data, 80, 0xffff1a00, len(members), 0xcc)
    for i, member in enumerate(members):
        struct.pack_into('<II', data, 128 + i * 8, len(data) if member else 0, len(member))
        data.extend(member)
    return bytes(data)


def ifix(roof_records):
    chunks = [bytearray() for _ in range(256)]
    for x, y, z, shape, frame in roof_records:
        index = (y % 256 // 16) * 16 + x % 256 // 16
        chunks[index].extend(bytes([(x % 16) * 16 + y % 16, z, shape & 255, (frame << 2) | (shape >> 8)]))
    return flex(chunks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--checkpoint', type=Path, required=True)
    parser.add_argument('--base-patch', type=Path, required=True)
    args = parser.parse_args()
    fixture = BASE / 'fixtures' / args.run
    fixture.mkdir(parents=True, exist_ok=False)
    patch = fixture / 'patch'
    patch.mkdir()
    for name in ['u7chunks', 'u7map', 'usecode']:
        shutil.copy2(args.base_patch / name, patch / name)
    snow = [(x, y, 8, 436, 0) for x, y in [(103,103),(111,103),(103,111),(111,111)]]
    for mapnum in range(3):
        directory = patch if mapnum == 0 else patch / f'map{mapnum:02x}'
        directory.mkdir(exist_ok=True)
        if mapnum:
            shutil.copy2(patch / 'u7map', directory / 'u7map')
        (directory / 'u7ifix00').write_bytes(ifix([(103,103,5,941,0)] if mapnum == 1 else snow if mapnum == 2 else []))
        (directory / 'u7ifix01').write_bytes(ifix([(407,103,5,941,0)] if mapnum == 0 else []))
    driver = Driver()
    source = Path(__file__).resolve().parents[2]
    report = {'scope': 'Native synthetic inactive-map loading; not campaign validation', 'checks': [], 'events': [],
              'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),
              'engine_source_tree':subprocess.check_output(['git','rev-parse','HEAD^{tree}'],cwd=source,text=True).strip(),
              'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip()}
    def do(**command):
        response = driver.execute(command)
        report['events'].append({'request': command, 'response': response})
        return response
    def check(name, ok):
        report['checks'].append({'name': name, 'pass': bool(ok)})
        driver.assertions += 1
        driver.failures += not ok
        print(json.dumps(report['checks'][-1]), flush=True)
    def sample(mapnum, x=103, y=103, load=True):
        return do(cmd='inspect_map_tile', x=x, y=y, map=mapnum, load=load)
    try:
        report['init'] = driver.init({'game':'si', 'run':args.run, 'checkpoint':str(args.checkpoint), 'patch_path':str(patch)})
        end = time.monotonic() + 40
        while time.monotonic() < end:
            state = driver.state()
            if state['input_owner'] == 'acknowledgement':
                do(cmd='continue')
            elif not state['dont_move'] and state['input_owner'] == 'gameplay':
                break
            else:
                time.sleep(.05)
        do(cmd='load', slot=5)
        # The checkpoint predates this synthetic Map2. Normal converted initgame
        # archives supply map directories; prepare that fixture prerequisite here.
        for mapnum in (1,2):
            (driver.run / 'gamedat' / f'map{mapnum:02x}').mkdir(parents=True, exist_ok=True)
        do(cmd='teleport', x=160, y=160, z=0, map=0)
        before = driver.state()
        control = sample(0)
        check('active map baseline has no roof at shared coordinates', control['dungeon_lift'] == 0)
        normal = sample(1)
        check('inactive normal roof metadata belongs to Map1', normal['dungeon_lift'] == 5 and normal['active_map'] == 0)
        check('remote normal roof does not contaminate active map', sample(0)['dungeon_lift'] == 0)
        ice = sample(2)
        check('inactive snow roof metadata belongs to Map2', ice['dungeon_lift'] > 0 and ice['ice_dungeon'] == 1 and ice['active_map'] == 0)
        check('remote snow roof does not contaminate active map', sample(0)['dungeon_lift'] == 0 and sample(0)['ice_dungeon'] == 0)
        check('normal roof metadata survives other-map loading', sample(1)['dungeon_lift'] == 5 and sample(1)['ice_dungeon'] == 0)
        after = driver.state()
        check('remote loading preserves actual Avatar coordinates map and input owner',
              all(before[k] == after[k] for k in ['map','x','y','z','input_owner']))
        do(cmd='teleport', x=160, y=160, z=0, map=1)
        reverse = sample(0, 407, 103)
        check('reverse direction loads owner metadata without changing active map', reverse['dungeon_lift'] == 5 and reverse['active_map'] == 1)
        check('reverse direction does not contaminate viewed map', sample(1,407,103)['dungeon_lift'] == 0)
        check('repeated explicit reads preserve owner metadata', sample(0,407,103,False)['dungeon_lift'] == 5)
        do(cmd='save', slot=6)
        do(cmd='teleport', x=160, y=160, z=0, map=0)
        do(cmd='load', slot=6)
        check('save load preserves active map and rebuilt remote metadata', driver.state()['map'] == 1 and sample(0,407,103)['dungeon_lift'] == 5 and sample(1,407,103)['dungeon_lift'] == 0)
    except Exception as exc:
        report['error'] = str(exc)
        driver.failures += 1
    finally:
        report['result'] = driver.close()
        report['pass'] = bool(report['checks']) and not driver.failures
        report['fixture_files'] = {p.relative_to(fixture).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in fixture.rglob('*') if p.is_file()}
        (fixture / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print(json.dumps({'pass':report['pass'], 'checks':len(report['checks']), 'result':report['result'], 'error':report.get('error')}), flush=True)
    return int(not report['pass'])


if __name__ == '__main__':
    raise SystemExit(main())
