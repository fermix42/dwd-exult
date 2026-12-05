"""Disposable native teleport setup and entrance integration checks."""
import argparse
import collections
import json
import pathlib
import time
import zipfile

from driver import Driver, EngineRefusal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--checkpoint', type=pathlib.Path, required=True,
                        help='Existing disposable SI save with Shamino in the party')
    args = parser.parse_args()
    driver = Driver()
    records = []

    def do(cmd, **values):
        command = {'cmd': cmd, **values}
        response = driver.execute(command)
        records.append({'command': command, 'response': response})
        return response

    def check(label, condition, evidence=None):
        driver.assertions += 1
        if not condition:
            driver.failures += 1
        records.append({'assertion': label, 'ok': bool(condition), 'evidence': evidence})
        if not condition:
            raise AssertionError(label)

    def refuse(label, command, error):
        before = driver.state()
        try:
            driver.execute(command)
        except EngineRefusal as exc:
            check(label, exc.detail.get('error') == error, exc.detail)
        else:
            check(label, False, 'command was accepted')
        after = driver.state()
        check(label + ' preserves location',
              tuple(before[k] for k in ('x', 'y', 'z', 'map')) ==
              tuple(after[k] for k in ('x', 'y', 'z', 'map')))

    def inventory(state):
        return collections.Counter((item['shape'], item['quality']) for item in state['inventory'])

    try:
        do('init', game='si', run=args.run, checkpoint=str(args.checkpoint))
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            state = driver.state()
            if state['input_owner'] == 'acknowledgement':
                do('continue')
            elif state['si_first_scene'] and not state['dont_move'] and state['input_owner'] == 'gameplay':
                break
            else:
                time.sleep(.05)
        slot = int(args.checkpoint.stem[5:7])
        with zipfile.ZipFile(args.checkpoint) as archive:
            npc = archive.read('npc.dat')
        expected = {'x': (npc[10] % 12) * 256 + npc[4],
                    'y': (npc[10] // 12) * 256 + npc[5],
                    'z': npc[13] >> 4, 'map': npc[11]}
        do('load', slot=slot)
        do('wait', until=expected, timeout=10)
        before = driver.state()
        world = do('find_actors', radius=0, limit=10)
        old_ref = world['avatar']
        result = do('teleport', x=1227, y=2119, z=0)
        check('native teleport is explicitly synthetic setup', result['category'] == 'test_setup'
              and result['synthetic_travel'] and result['references_invalidated'], result)
        state = do('wait', until={'x': 1227, 'y': 2119, 'z': 0, 'map': expected['map']}, timeout=5)['state']
        check('teleport preserves inventory', inventory(before) == inventory(state))
        actors = do('find_actors', radius=12, limit=30)['objects']
        check('native party teleport brings Shamino', any(o.get('npc') == 2 for o in actors), actors)
        refuse('same-map teleport invalidates old references',
               {'cmd': 'inspect_object', 'ref': old_ref}, 'stale_object_reference')
        for label, values, error in [
            ('negative tile rejected', {'x': -1, 'y': 2119}, 'invalid_teleport_destination'),
            ('out-of-world tile rejected', {'x': 3072, 'y': 2119}, 'invalid_teleport_destination'),
            ('invalid lift rejected', {'x': 1227, 'y': 2119, 'z': 256}, 'invalid_teleport_destination'),
            ('unavailable map rejected', {'x': 1227, 'y': 2119, 'map': 255}, 'teleport_map_unavailable'),
        ]:
            refuse(label, {'cmd': 'teleport', **values}, error)
        do('key', key='1')
        do('wait', until={'input_owner': 'gump'}, timeout=3)
        refuse('teleport refuses Gump ownership', {'cmd': 'teleport', 'x': 800, 'y': 2682}, 'player_control_owned')
        while driver.state()['input_owner'] == 'gump':
            controls = do('controls')['controls']
            close = next(c for c in controls if c['available'] and c['action'] == 'close')
            do('activate_control', id=close['id'])
        do('teleport', x=1223, y=2119, map=0)
        state = do('wait', timeout=.2)['state']
        check('default setup skips destination egg activation',
              (state['x'], state['y'], state['map']) == (1223, 2119, 0), state)
        do('teleport', x=1227, y=2119)
        result = do('teleport', x=1223, y=2119, activate_eggs=True)
        state = do('wait', timeout=.2)['state']
        # Native try_all_eggs deliberately excludes ordinary teleport eggs;
        # enabling that pass must not invent a new chaining rule.
        check('opt-in preserves native teleport-egg exclusion', result['activate_eggs']
              and (state['x'], state['y'], state['z']) == (1223, 2119, 0), result)
        do('teleport', x=1227, y=2119)
        for target in [(1223, 2119), (1224, 2119)]:
            do('move_to', x=target[0], y=target[1], z=0)
            end = time.monotonic() + 3
            while time.monotonic() < end:
                state = driver.state()
                if (state['x'], state['y']) == (2810, 221):
                    break
                time.sleep(.05)
            if (state['x'], state['y']) == (2810, 221):
                break
        check('ordinary walk after setup traverses original stair',
              (state['x'], state['y'], state['z'], state['map']) == (2810, 221, 0, 0), state)
        do('exit')
    except Exception as exc:
        driver.failures += 1
        records.append({'error': type(exc).__name__, 'detail': str(exc)})
        raise
    finally:
        result = driver.close()
        if driver.run:
            (driver.run / 'teleport-checks.json').write_text(json.dumps(records, indent=2))
        print(json.dumps({'result': result}), flush=True)
    return 0 if result['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
