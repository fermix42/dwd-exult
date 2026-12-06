"""Focused native explicit-map nearby queries in a synthetic disposable world."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time

from driver import BASE, Driver, EngineRefusal
from map_loading_checks import ifix


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ['run', 'base-patch', 'restoration-source']:
        parser.add_argument('--' + key, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(args.restoration_source) / 'tools'))
    from native_usecode import Assembler, Function, intrinsic, intrinsic_ids, local, pop, push
    ids = intrinsic_ids(Path(__file__).resolve().parents[2])
    fixture = BASE / 'fixtures' / args.run
    patch = fixture / 'patch'
    fixture.mkdir(parents=True, exist_ok=False)
    shutil.copytree(args.base_patch, patch)

    def array(values):
        return b''.join(push(v) for v in reversed(values)) + b'\x1e' + len(values).to_bytes(2, 'little')

    cases = [
        ('XYZ remote Map01', [1000, 1000, 0], 1, 0, 3),
        ('XYZ remote Map00', [1000, 1000, 0], 0, 0, 2),
        ('click-result origin Map01', [0, 1000, 1000, 0], 1, 0, 3),
        ('quality/frame origin Map01', [1000, 1000, 0, 0, 3], 1, 0, 3),
        ('quality/frame exclusion Map00', [1000, 1000, 0, 0, 3], 0, 0, -1),
        ('object origin Map01', None, 1, 1, 3),
        ('object origin Map00', None, 0, 1, 2),
        ('omitted map retains current map', [1000, 1000, 0], None, 0, 2),
    ]
    controls = [(160 + 4*i, 160, 0, 690, 0) for i in range(len(cases))]
    for m in [0, 1]:
        directory = patch if m == 0 else patch / 'map01'
        near = [(x+1, y, 0, 641, 2+m) for x, y, *_ in controls]
        (directory / 'u7ifix00').write_bytes(ifix(controls + near if m == 0 else near))
        (directory / 'u7ifix27').write_bytes(ifix([(1000, 1000, 0, 641, 2+m)]))
    body = Assembler()
    body.emit(b'\x3e' + intrinsic(ids['get_object_position'], 1) + pop(1))
    for i, (name, origin, m, radius, expected) in enumerate(cases):
        x = 160 + 4*i
        body.emit(push(1) + b'\x26\x01\0' + push(x) + b'\x22')
        body.jump(0x05, 'next' + str(i))
        if m is not None:
            body.emit(push(m))
        body.emit(push(0) + push(radius) + push(641) + (array(origin) if origin is not None else b'\x3e'))
        body.emit(intrinsic(ids['find_nearby'], 4 if m is None else 5) + pop(2))
        # Record -1 for empty; otherwise the actual selected object's frame.
        body.emit(local(2) + intrinsic(ids['get_array_size'], 1))
        body.jump(0x05, 'empty' + str(i))
        body.emit(push(1) + b'\x26\x02\0' + intrinsic(ids['get_item_frame'], 1))
        body.jump(0x06, 'result' + str(i))
        body.label('empty' + str(i)); body.emit(push(-1))
        body.label('result' + str(i)); body.emit(pop(3))
        body.emit(array([x, 164, 0, 0]) + push(641) + intrinsic(ids['create_new_object2'], 2) + pop(4))
        body.emit(local(3) + local(4) + intrinsic(ids['set_item_quality'], 2, False) + b'\x25')
        body.label('next' + str(i))
    body.emit(b'\x25')
    (patch / 'usecode').write_bytes(b''.join(Function(fid, b'', 1 if fid < 0x800 else 0,
        4 if fid == 690 else 0, b'', body.finish() if fid == 690 else b'\x25').encode() for fid in range(4096)))
    driver = Driver()
    report = {'scope': 'Synthetic explicit-map nearby-query ABI, not campaign qualification', 'checks': [], 'events': []}

    def do(cmd, **values):
        result = driver.execute({'cmd': cmd, **values})
        report['events'].append({'command': {'cmd': cmd, **values}, 'response': result})
        return result

    def check(name, ok):
        driver.assertions += 1; driver.failures += not ok
        report['checks'].append({'check': name, 'pass': bool(ok)})
        print(json.dumps(report['checks'][-1]), flush=True)

    try:
        do('init', game='si', run=args.run, patch_path=str(patch.resolve()))
        do('teleport', x=160, y=162, z=0, map=0)
        unloaded = False
        try:
            do('inspect_map_tile', x=1000, y=1000, map=1, load=False)
        except EngineRefusal as exc:
            unloaded = 'world_region_not_loaded' in str(exc)
        check('Remote target begins unloaded', unloaded)
        for i, (name, origin, m, radius, expected) in enumerate(cases):
            x = 160 + 4*i
            do('teleport', x=x, y=162, z=0, map=0)
            control = next(o for o in do('find_objects', shape=690, radius=5, limit=30)['objects'] if o['tile']['x'] == x)
            before = driver.state()
            view = do('view_state')
            do('interact_object', ref=control['ref'])
            end = time.monotonic() + 10
            while driver.state()['in_usecode']:
                if time.monotonic() > end: raise TimeoutError('Query fixture did not finish')
                time.sleep(.02)
            key = next(o for o in do('find_objects', shape=641, radius=8, limit=50)['objects'] if o['tile']['x'] == x and o['tile']['y'] == 164)
            after = driver.state()
            check(name, key['quality'] == expected)
            after_view = do('view_state')
            check(name + ' preserves Avatar and native view', all(before[k] == after[k] for k in ['map','x','y','z'])
                  and all(after_view[k] == v for k, v in view.items() if k != 'id'))
        do('exit')
    except Exception as exc:
        report['error'] = str(exc); driver.failures += 1
    finally:
        report['result'] = driver.close()
        (fixture / 'result.json').write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps({'result': report['result'], 'error': report.get('error')}), flush=True)
    return int(bool(driver.failures))


if __name__ == '__main__':
    raise SystemExit(main())
