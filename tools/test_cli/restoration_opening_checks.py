"""Observe the original opening in a private converted-world integration fixture.

No checkpoint, actor teleport or quest-state mutation is used.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time
import traceback

from driver import BASE, Driver
from partition_save_checks import archive_files, encode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--world-stage', type=Path)
    parser.add_argument('--movement-stage', type=Path)
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--mod', default='')
    args = parser.parse_args()
    fixture = BASE / 'fixtures' / args.run
    patch = fixture / 'patch'
    patch.mkdir(parents=True, exist_ok=False)
    if args.candidate:
        world = json.loads((args.candidate / 'candidate-manifest.json').read_text())
        hashes = world['output_sha256']
        source_root = args.candidate / 'patch'
    else:
        if not args.world_stage or not args.movement_stage:
            parser.error('Supply --candidate or both component stages')
        world = json.loads((args.world_stage / 'initial-world-stage.json').read_text())
        hashes = world['terrain_ifix']['output_sha256']
        source_root = args.world_stage
    for name, digest in hashes.items():
        source = source_root / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('World-stage digest mismatch: ' + name)
        destination = patch / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    if not args.candidate:
        usecode = (args.movement_stage / 'usecode-patch').read_bytes()
        (patch / 'usecode').write_bytes(usecode)
        marker = json.loads((patch / 'sirpart.dat').read_text())
        marker['usecode_abi'] = 2
        marker['generator_rules_sha256'] = hashlib.sha256(
            (marker['generator_rules_sha256'] + hashlib.sha256(usecode).hexdigest()).encode()).hexdigest()
        canonical = (json.dumps(marker, sort_keys=True, separators=(',', ':')) + '\n').encode()
        (patch / 'sirpart.dat').write_bytes(canonical)
        files = archive_files((patch / 'initgame.dat').read_bytes())
        files['sirpart.dat'] = canonical
        (patch / 'initgame.dat').write_bytes(encode(files, 'flex'))
    (fixture / '.incomplete').write_text('Opening integration fixture; not an installed candidate.\n')
    driver = Driver()
    report = {'scope': 'Natural converted opening; not full campaign qualification', 'events': [], 'checks': []}

    def do(cmd, **values):
        result = driver.execute({'cmd': cmd, **values})
        report['events'].append({'command': {'cmd': cmd, **values}, 'response': result})
        return result

    def check(label, ok):
        driver.assertions += 1
        driver.failures += not ok
        report['checks'].append({'check': label, 'pass': bool(ok)})
        print(json.dumps(report['checks'][-1]), flush=True)

    try:
        init_options = {'mod': args.mod} if args.mod else {'patch_path': str(patch.resolve())}
        do('init', game='si', run=args.run, **init_options)
        initial = do('state')['state']
        check('Original initial staging begins on Map01', initial['map'] == 1 and initial['si_first_scene'] == 0 and initial['dont_move'] == 1)
        seen = set()
        pages = 0
        shore_route = [(410, 2505), (416, 2527)]
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            state = do('state')['state']
            seen.add((state['map'], state['x'], state['y'], state['z']))
            if state['input']:
                if state['choices_active']:
                    do('choose', index=0)
                else:
                    do('continue')
                    pages += 1
            elif state['si_first_scene'] and not state['dont_move'] and not state['in_usecode'] and not state['moving']:
                if state['map'] == 0:
                    break
                if shore_route:
                    # Original Type5 egg calls759 at416,2527; walk the shore.
                    x, y = shore_route.pop(0)
                    do('path_query', x=x, y=y, z=0)
                    do('move_to', x=x, y=y, z=0)
            time.sleep(.15)
        else:
            raise TimeoutError('Natural converted opening timed out')
        report['observed_positions'] = sorted(seen)
        check('Original dialogue progressed through native acknowledgements', pages > 1)
        check('Original opening reaches controlled genuine Map00 shoreline', state['map'] == 0 and state['si_first_scene'] == 1 and state['dont_move'] == 0)
        do('save', slot=0)
        do('load', slot=0)
        after = do('state')['state']
        keys = ['map', 'x', 'y', 'z', 'si_first_scene', 'dont_move']
        check('Opening arrival survives native save/load', all(state[key] == after[key] for key in keys))
        do('screenshot')
        do('exit')
    except Exception:
        driver.failures += 1
        report['error'] = traceback.format_exc()
        print(report['error'], flush=True)
    finally:
        report['result'] = driver.close()
        (fixture / 'opening-report.json').write_text(json.dumps(report, indent=2) + '\n')
    return 0 if report['result'] and report['result']['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
