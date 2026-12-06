"""Execute the original shared7B2 handler remotely through native scheduled Usecode."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time

from driver import BASE, Driver
from map_loading_checks import ifix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ['run', 'base-patch', 'restoration-source', 'movement-stage']:
        parser.add_argument('--' + key, required=True)
    parser.add_argument('--native-context', action='store_true',
        help='Run ordinary four-argument queries with the source on the selected viewing map')
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.restoration_source) / 'tools'))
    from native_usecode import Function, intrinsic, intrinsic_ids, local, pop, push, read_functions
    ids = intrinsic_ids(Path(__file__).resolve().parents[2])
    fixture = BASE / 'fixtures' / args.run
    fixture.mkdir(parents=True, exist_ok=False)
    patch = fixture / 'patch'; shutil.copytree(args.base_patch, patch)
    fs = {f.id: f for f in read_functions((Path(args.movement_stage) / 'usecode').read_bytes())}

    def array(values):
        return b''.join(push(v) for v in reversed(values)) + b'\x1e' + len(values).to_bytes(2, 'little')

    scene_xy = 168 if args.native_context else 1000
    for m in [0, 1]:
        directory = patch if m == 0 else patch / 'map01'
        (directory / 'u7ifix00').write_bytes(ifix([(160, 160, 0, 690, 0)]))
        source_file = 'u7ifix00' if args.native_context else 'u7ifix27'
        source_objects = [(160, 160, 0, 690, 0)] if args.native_context else []
        (directory / source_file).write_bytes(ifix(source_objects + [(scene_xy, scene_xy, 0, 641, 0)]))
    # The source remains on the opposite map from Avatar/camera. Its original
    # native script event3 executes7B2; quality1 selects its original first arm.
    map_argument = b'' if args.native_context else push(1) + push(-356) + intrinsic(ids['get_map_num'], 1) + b'\x0a'
    body = (map_argument
        + push(0) + push(0) + push(641) + array([scene_xy, scene_xy, 0])
        + intrinsic(ids['find_nearby'], 4 if args.native_context else 5) + pop(1) + push(1) + b'\x26\x01\0' + pop(2)
        + push(1) + local(2) + intrinsic(ids['set_item_quality'], 2, False)
        + array([0x80, 0x7b2, 3]) + local(2) + intrinsic(ids['execute_usecode_array'], 2, False) + b'\x25')
    (patch / 'usecode').write_bytes(b''.join((fs[fid] if fid == 0x7b2 else Function(fid,b'',
        1 if fid < 0x800 else 0, 2 if fid == 690 else 0,b'',body if fid == 690 else b'\x25')).encode()
        for fid in range(4096)))
    driver = Driver(); report = {'scope': 'Original7B2 with synthetic native event setup; not campaign', 'native_context': args.native_context, 'checks': [], 'events': []}

    def do(cmd, **values):
        result = driver.execute({'cmd': cmd, **values})
        report['events'].append({'command': {'cmd': cmd, **values}, 'response': result})
        return result

    def check(name, ok):
        driver.assertions += 1; driver.failures += not ok
        report['checks'].append({'check': name, 'pass': bool(ok)})
        print(json.dumps(report['checks'][-1]), flush=True)

    def objects(m):
        return do('inspect_map_tile', x=scene_xy, y=scene_xy, map=m, load=True)['anchored_objects']

    try:
        do('init', game='si', run=args.run, patch_path=str(patch.resolve()))
        for avatar_map in [0, 1]:
            target_map = avatar_map if args.native_context else 1-avatar_map
            do('teleport', x=160, y=162, z=0, map=avatar_map)
            before = driver.state()
            control = next(o for o in do('find_objects', shape=690, radius=5, limit=20)['objects'] if o['tile']['x'] == 160)
            do('interact_object', ref=control['ref'])
            deadline = time.monotonic()+10
            while time.monotonic() < deadline:
                targets = [o for o in objects(target_map) if o['shape'] == 768]
                if targets: break
                time.sleep(.05)
            check(f'Original7B2 creates its original shape on Map{target_map:02d}', len(targets) == 1)
            after = driver.state()
            check('Remote scene leaves Avatar and view map unchanged', all(before[k] == after[k] for k in ['map','x','y','z']) and do('view_state')['view_map'] == avatar_map)
            do('interact_object', ref=control['ref'])
            time.sleep(.3)
            check('Original nearby guard prevents duplicate scene creation', len([o for o in objects(target_map) if o['shape'] == 768]) == 1)
        do('exit')
    except Exception as exc:
        report['error'] = str(exc); driver.failures += 1
    finally:
        report['result'] = driver.close()
        (fixture / 'result.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'result': report['result'], 'error': report.get('error')}), flush=True)
    return int(bool(driver.failures))


if __name__ == '__main__':
    raise SystemExit(main())
