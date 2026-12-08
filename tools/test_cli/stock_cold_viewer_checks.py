"""Cold original 3A6 magic telescope/mirror views, compared at the same source tiles."""
import argparse
import json
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from driver import BASE, Driver, EngineRefusal


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('run', 'patch', 'gamedat', 'original-gamedat', 'restoration-source', 'engine-source', 'original-usecode'):
        p.add_argument('--'+k, required=True)
    a = p.parse_args()
    sys.path.insert(0, str(Path(a.restoration_source)/'tools'))
    from native_usecode import read_functions, instructions, descriptors, intrinsic_ids
    ids = intrinsic_ids(Path(a.engine_source))
    f = next(f for f in read_functions(Path(a.original_usecode).read_bytes()) if f.id == 0x3a6)
    ops = {off: (op, data) for off, op, data in instructions(f.code, descriptors(Path(a.engine_source)))}
    targets = []
    for off, (op, data) in ops.items():
        if op == 0x38 and int.from_bytes(data[:2], 'little') == ids['create_new_object2']:
            z, y, x = [int.from_bytes(ops[off-n][1], 'little', signed=True) for n in (15, 12, 9)]
            targets.append((x, y, z))
    assert len(targets) == 17
    root = BASE/'fixtures'/a.run
    root.mkdir(parents=True, exist_ok=False)
    report = {'scope': __doc__, 'checks': [], 'variants': {}}
    fields = ('dungeon_lift', 'ice_dungeon', 'dungeon_lights', 'outside_lights')
    for variant in ('original', 'candidate'):
        candidate = variant == 'candidate'
        d = Driver()
        o = {'events': []}
        report['variants'][variant] = o

        def do(cmd, **kw):
            r = d.execute({'cmd': cmd, **kw})
            o['events'].append({'cmd': cmd, 'values': kw, 'result': r})
            return r

        def check(name, passed):
            d.assertions += 1
            d.failures += not passed
            row = {'check': variant+' '+name, 'pass': bool(passed)}
            report['checks'].append(row)
            print(json.dumps(row), flush=True)
            if not passed:
                raise AssertionError(name)

        def sample(x, y):
            return {(dx, dy): do('inspect_map_tile', map=0, x=x+dx, y=y+dy, load=False)
                    for dx, dy in ((0, 0), (-4, 0), (4, 0), (0, -4), (0, 4))}

        try:
            d.init({'game': 'si', 'run': a.run+'-'+variant,
                    'gamedat_fixture': a.gamedat if candidate else a.original_gamedat,
                    **({'patch_path': str(Path(a.patch).resolve())} if candidate else {})})
            do('teleport', map=int(candidate), x=2366, y=170, z=0, activate_eggs=False)
            o['cold_targets'] = []
            for x, y, z in targets:
                try:
                    do('inspect_map_tile', map=0, x=x, y=y, load=False)
                except EngineRefusal as e:
                    if 'world_region_not_loaded' not in str(e):
                        raise
                    o['cold_targets'].append([x, y, z])
            ball = next(b for b in do('find_objects', shape=934, radius=8, limit=30)['objects']
                        if b['tile']['x'] == 2364 and b['tile']['y'] == 168)
            do('interact_object', ref=ball['ref'])
            start = time.monotonic()
            end = start+20
            seen = False
            while time.monotonic() < end:
                s, v = d.state(), do('view_state')
                if v['camera_npc'] != 0 and not seen:
                    seen = True
                    # Native set_scrolls(Tile_coord) centers by the current logical window size.
                    config = ET.parse(d.run/'exult.cfg').getroot()
                    x = (v['scroll_x']+int(config.findtext('video/game/width'))//16) % 3072
                    y = (v['scroll_y']+int(config.findtext('video/game/height'))//16) % 3072
                    target = next(t for t in targets if t[:2] == (x, y))
                    o['target'] = target
                    check('selected original target IFIX was cold', list(target) in o['cold_targets'])
                    check('original remote viewer uses retained Map00', v['view_map'] == v['camera_map'] == 0)
                    o['remote_view'] = v
                    o['remote_tiles'] = {str(k): val for k, val in sample(x, y).items()}
                    o['remote_capture'] = do('screenshot')
                if s['input_owner'] in ('acknowledgement', 'speech_acknowledgement'):
                    do('continue')
                if seen and v['camera_npc'] == 0 and not s['in_usecode'] and not s['dont_move']:
                    break
                time.sleep(.05)
            check('native timed viewer returns normally', seen and v['camera_npc'] == 0 and not s['dont_move'])
            o['elapsed'] = time.monotonic()-start
            x, y, z = o['target']
            do('teleport', map=0, x=x, y=y, z=z, activate_eggs=False)
            o['entry_tiles'] = {str(k): val for k, val in sample(x, y).items()}
            check('later active-map entry retains correct sampled metadata', all(
                all(vv[f] == o['entry_tiles'][k][f] for f in fields) for k, vv in o['remote_tiles'].items()))
            o['entry_view'] = do('view_state')
            do('exit')
        except Exception as e:
            d.failures += 1
            o['error'] = str(e)
            print(variant, 'ERROR', str(e), flush=True)
        finally:
            o['result'] = d.close()
    # Independent original native entry at the candidate's exact random destination.
    candidate = report['variants']['candidate']
    if 'entry_tiles' in candidate:
        d = Driver()
        try:
            d.init({'game': 'si', 'run': a.run+'-reference', 'gamedat_fixture': a.original_gamedat})
            x, y, z = candidate['target']
            d.execute({'cmd': 'teleport', 'map': 0, 'x': x, 'y': y, 'z': z, 'activate_eggs': False})
            ref = {str(k): val for k, val in sample(x, y).items()}
            o['reference_tiles'] = ref
            check('restored remote samples match original at identical target', all(
                all(vv[f] == ref[k][f] for f in fields) for k, vv in candidate['remote_tiles'].items()))
            ref_view = do('view_state')
            check('restored roof clipping and dungeon classification match original', all(
                candidate['remote_view'][k] == ref_view[k] for k in ('dungeon_lift', 'render_skip_lift')))
            d.execute({'cmd': 'exit'})
        except Exception as e:
            d.failures += 1
            report['reference_error'] = str(e)
        finally:
            report['reference_result'] = d.close()
    (root/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(any(v['result']['failures'] for v in report['variants'].values()) or
               report.get('reference_result', {}).get('failures', 1))


if __name__ == '__main__':
    raise SystemExit(main())
