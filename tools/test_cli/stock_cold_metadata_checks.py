"""Bounded cold IFIX metadata probes through native placement, movement and cameras.

The diagnostic case deliberately forces a foreign IFIX read. It is a negative
control, not a natural gameplay reproduction. All resources are disposable.
"""
import argparse
import json
import shutil
import sys
import time
from pathlib import Path
from driver import BASE, Driver, EngineRefusal
from map_loading_checks import ifix


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('run', 'patch', 'gamedat', 'original-gamedat', 'restoration-source', 'engine-source'):
        p.add_argument('--'+k, required=True)
    a = p.parse_args()
    sys.path.insert(0, str(Path(a.restoration_source)/'tools'))
    from native_usecode import Function, read_functions, intrinsic_ids, intrinsic, local, pop, push
    ids = intrinsic_ids(Path(a.engine_source))
    root = BASE/'fixtures'/a.run
    root.mkdir(parents=True, exist_ok=False)
    report = {'scope': __doc__, 'checks': [], 'cases': []}
    fields = ('dungeon_lift', 'ice_dungeon', 'dungeon_lights', 'outside_lights')
    for label, candidate, kind, forced in (
        ('original-create', False, 'create', False),
        ('candidate-create', True, 'create', False),
        ('original-npc', False, 'npc', False),
        ('candidate-npc', True, 'npc', False),
        ('candidate-diagnostic', True, 'create', True),
        ('candidate-diagnostic-direct', True, 'direct', True),
    ):
        m = int(candidate)
        stage = root/label
        patch = stage/'patch'
        stage.mkdir()
        if candidate:
            shutil.copytree(a.patch, patch)
            fs = {f.id: f for f in read_functions((patch/'usecode').read_bytes())}
        else:
            patch.mkdir()
            fs = {}
        pos = push(m)+push(0)+push(1382)+push(391)+b'\x1e\x04\0'
        if kind != 'npc':
            body = pos+push(495)+intrinsic(ids['create_new_object2'], 2)+pop(0)
        else:
            body = pos+push(-16)+intrinsic(ids['move_object'], 2, False)+push(-16)+pop(0)
        body += push(15)+local(0)+intrinsic(ids['set_schedule_type'], 2, False)
        # A native ground light makes the light-list classification observable.
        body += pos+push(701)+intrinsic(ids['create_new_object2'], 2)+pop(1)
        body += push(60)+local(1)+intrinsic(ids['set_item_quality'], 2, False)
        body += b'\x1c\0\0\x33'
        camera = (b'\xa4'+(0xa103).to_bytes(4, 'little')) if candidate else intrinsic(ids['set_camera'], 1, False)
        body += local(0)+camera+b'\x1c\x07\0\x33'
        body += (push(-356)+camera if kind != 'direct' else b'')+pos+push(-356)+intrinsic(ids['move_object'], 2, False)+b'\x1c\x0c\0\x33\x25'
        fs[690] = Function(690, b'placed\0view\0entry\0', 0, 2, b'', body)
        (patch/'usecode').write_bytes(b''.join(fs[i].encode() for i in sorted(fs)))
        (patch/'u7ifix00').write_bytes(ifix([(160, 160, 0, 690, 0)]))
        d = Driver()
        o = {'label': label, 'forced_diagnostic_load': forced, 'events': []}
        report['cases'].append(o)

        def do(cmd, **kw):
            r = d.execute({'cmd': cmd, **kw})
            o['events'].append({'cmd': cmd, 'values': kw, 'result': r})
            return r

        def check(name, passed):
            d.assertions += 1
            d.failures += not passed
            row = {'check': label+' '+name, 'pass': bool(passed)}
            report['checks'].append(row)
            print(json.dumps(row), flush=True)
            if not passed:
                raise AssertionError(name)

        def tile(load=False):
            return do('inspect_map_tile', map=m, x=391, y=1382, load=load)

        def cold():
            try:
                tile()
                return False
            except EngineRefusal as e:
                o.setdefault('cold_refusals', []).append(str(e))
                if 'world_region_not_loaded' not in str(e):
                    raise
                return True

        def pause():
            end = time.monotonic()+10
            while time.monotonic() < end:
                s = d.state()
                if s['input_owner'] in ('acknowledgement', 'speech_acknowledgement'):
                    return s
                time.sleep(.05)
            raise TimeoutError('Native fixture pause not reached')

        try:
            d.init({'game': 'si', 'run': a.run+'-'+label, 'patch_path': str(patch),
                    'gamedat_fixture': a.gamedat if candidate else a.original_gamedat})
            do('teleport', map=0, x=162, y=162, z=0, activate_eggs=False)
            check('target IFIX is initially cold', cold())
            if forced:
                o['forced_before'] = tile(True)
                check('diagnostic foreign load reproduces missing dungeon height', o['forced_before']['dungeon_lift'] == 0)
            control = next(x for x in do('find_objects', shape=690, radius=8, limit=30)['objects'] if x['tile']['x'] == 160)
            do('interact_object', ref=control['ref'])
            pause()
            if not forced:
                check('native placement/movement does not initialize IFIX', cold())
            if kind == 'npc':
                actor = do('inspect_npc_registry', offset=16, limit=1)['actors'][0]
                check('actual NPC owns target map before view', (actor['map'], actor['x'], actor['y']) == (m, 391, 1382))
            do('continue')
            pause()
            o['remote_view'] = do('view_state')
            o['remote_tile'] = tile()
            o['remote_capture'] = do('screenshot')
            check('native camera selected owning map', o['remote_view']['view_map'] == m)
            check('remote metadata reflects expected initialization', o['remote_tile']['dungeon_lift'] == (0 if forced else 5))
            check('native ground light classified', o['remote_tile']['dungeon_lights' if not forced else 'outside_lights'] > 0)
            do('continue')
            pause()
            o['entry_view'] = do('view_state')
            o['entry_tile'] = tile()
            o['entry_capture'] = do('screenshot')
            check('subsequent native Avatar entry has expected cache result', o['entry_tile']['dungeon_lift'] == (0 if kind == 'direct' else 5))
            check('Avatar entry consumes expected dungeon classification', o['entry_view']['dungeon_lift'] == (0 if kind == 'direct' else 5))
            do('continue')
            while d.state()['in_usecode']:
                time.sleep(.05)
            do('save', slot=4)
            do('load', slot=4)
            o['loaded_tile'] = tile()
            o['loaded_view'] = do('view_state')
            check('native save/load rebuilds correct active-map metadata', o['loaded_tile']['dungeon_lift'] == o['loaded_view']['dungeon_lift'] == 5)
            do('exit')
        except Exception as e:
            o['error'] = str(e)
            d.failures += 1
            print(label, 'ERROR', str(e), flush=True)
        finally:
            o['result'] = d.close()
    (root/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(any(x['result']['failures'] for x in report['cases']))


if __name__ == '__main__':
    raise SystemExit(main())
