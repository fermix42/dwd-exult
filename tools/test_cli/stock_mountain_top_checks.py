"""Focused native roof/presence/entry checks using the existing disposable CLI.

Parking/entrance placement is disclosed fixture setup. Only observed native
walking and authored stair arrivals count as traversal. No quest flags are set.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import time

from driver import Driver, BASE
from partition_save_checks import archive_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--registered-mod', help='Use the registered mod for the proposal run, without a patch override')
    for name in ('base', 'candidate', 'owner-save'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    if not args.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run):
        raise ValueError('Use a fresh simple run name')
    source_hash = hashlib.sha256(args.owner_save.read_bytes()).hexdigest()
    fixture = BASE/'runs'/(args.run+'-input')
    fixture.mkdir(parents=True, exist_ok=False)
    (fixture/'.exult-test-run').write_text('Read-only owner continuation copied for native roof fixtures.\n')
    gamedat = fixture/'gamedat'
    gamedat.mkdir()
    for name, payload in archive_files(args.owner_save.read_bytes()).items():
        path = gamedat/name
        if not path.resolve().is_relative_to(gamedat.resolve()):
            raise ValueError('Archive member escapes fixture')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
    output = BASE/'fixtures'/args.run
    output.mkdir(parents=True, exist_ok=False)
    roofs = json.loads((args.candidate/'private-roofs.json').read_text())
    ceilings = json.loads((args.candidate/'private-ceiling-placements.json').read_text())
    roof_samples = {}
    for row in roofs:
        roof_samples.setdefault(row[3], row)
    samples = list(roof_samples.values()) + ceilings
    caps = json.loads((args.candidate/'private-ground-cap-changes.json').read_text())
    report = {'classification': 'FOCUSED_NATIVE_ROOF_QUALIFICATION_NOT_CAMPAIGN_ACCEPTANCE',
              'setup': 'Unchanged same-mod owner save copied; egg-disabled parking/entrance placement. Native walking, original stairs, rendering and save/load are observed separately.',
              'completed': False, 'checks': [], 'variants': {}, 'not_tested': [],
              'candidate_manifest_sha256': hashlib.sha256((args.candidate/'candidate-manifest.json').read_bytes()).hexdigest()}
    references, routes = {}, {}
    initial_flags = initial_actors = None
    fields = ('dungeon_lift', 'ice_dungeon', 'dungeon_lights', 'outside_lights',
              'native_walk_blocked', 'native_swim_blocked', 'native_raft12_blocked')
    existing = [(1600,2540), (1680,2600), (1720,2500), (1880,2500),
                (1800,2660), (1970,2760), (2020,2780), (1350,2630),
                (1830,2700), (2040,654)]
    added = [(1752,1048), (1144,632), (1444,2592)]
    for variant, candidate_path in (('before', args.base), ('proposal', args.candidate)):
        d = Driver()
        events = []
        report['variants'][variant] = {'events': events, 'walks': [], 'stairs': []}

        def do(cmd, **kw):
            value = d.execute({'cmd': cmd, **kw})
            events.append({'cmd': cmd, 'args': kw, 'result': value})
            return value

        def check(name, ok):
            d.assertions += 1
            d.failures += not bool(ok)
            report['checks'].append({'check': variant+' '+name, 'pass': bool(ok)})
            if not ok:
                raise AssertionError(variant+' '+name)

        def flags():
            return sum([do('inspect_global_flags', offset=i, limit=256)['values']
                        for i in range(0, 2048, 256)], [])

        def registry():
            return [actor for i in (0,128,256)
                    for actor in do('inspect_npc_registry', offset=i, limit=128)['actors']]

        def actor_signature():
            return [(a['npc'], a['map'], a['dead'], a['in_party'], a['shape'],
                     a['inventory_count'], a['duties']) for a in registry()]

        def load_original():
            do('load', slot=9)
            check('native input control returned after load', d.state()['can_act'] == 1)

        def entry(x, y):
            for xx, yy in ((x-16,y-16), (x+16,y+16), (x+64,y+56)):
                do('teleport', map=0, x=max(0,min(3071,xx)), y=max(0,min(3071,yy)),
                   z=1, activate_eggs=False)

        def tile(x, y):
            return do('inspect_map_tile', map=0, x=x, y=y, load=False)

        def signature(t):
            return [t[k] for k in fields]

        def capture(label):
            # Recenter the comparison at the observed location, without claiming
            # this parking operation as traversal. Arrival has already been checked.
            st = d.state()
            do('teleport', map=st['map'], x=st['x'], y=st['y'], z=st['z'], activate_eggs=False)
            do('screenshot', full=True)
            shutil.copy2(d.run/'screenshot.png', output/(variant+'-'+label+'.png'))

        def walk_to(x, y, z=0, expected_map=None):
            query = do('path_query', x=x, y=y, z=z)
            check('native route is actually found', query['found'] and not query['blocked_destination'])
            do('move_to', x=x, y=y, z=z, timeout=15)
            deadline = time.monotonic()+17
            while time.monotonic() < deadline:
                movement = do('movement_status')
                st = d.state()
                if expected_map is not None and st['map'] == expected_map:
                    return st, movement
                if expected_map is None and movement['movement'] != 'moving':
                    check('native walk reached its actual destination',
                          movement['movement'] == 'reached' and (st['x'],st['y'],st['z']) == (x,y,z))
                    return st, movement
                time.sleep(.05)
            raise TimeoutError('Native arrival, not dispatch, is required')

        try:
            launch = {'game': 'si', 'run': args.run+'-'+variant,
                      'gamedat_fixture': str(gamedat)}
            if variant == 'proposal' and args.registered_mod:
                launch['mod'] = args.registered_mod
            else:
                launch['patch_path'] = str((candidate_path/'patch').resolve())
            d.init(launch)
            report['variants'][variant]['resource_selection'] = launch.get('mod', 'explicit candidate patch')
            save_path = Path(d.state()['save_path'])
            check('save directory is isolated', save_path.resolve().is_relative_to(BASE.resolve()))
            shutil.copy2(args.owner_save, save_path/'exult09si.sav')
            load_original()
            if variant == 'before':
                initial_flags, initial_actors = flags(), actor_signature()
            else:
                check('all2048 quest flags retained on load', flags() == initial_flags)
                check('all original actor identities/maps/inventories/duties retained on load', actor_signature() == initial_actors)

            for x,y,z,shape,frame,n in samples:
                entry(x,y)
                t = tile(x,y)
                check('scenery observation is on native Map00', t['map'] == t['active_map'] == 0)
                check('native nearby raft collision observation is loaded', t['native_raft12_blocked'] is not None)
                count = sum(o['shape'] == shape and o['frame'] == frame and o['z'] == z
                            and o['map'] == 0 for o in t['anchored_objects'])
                check('physical planned roof presence', count == (0 if variant == 'before' else 1))
                key = (x,y,shape)
                if variant == 'before':
                    references[key] = signature(t)
                else:
                    check('ground collision and dungeon/ice/light metadata unchanged', signature(t) == references[key])
            for x,y,old,new,*_ in caps:
                entry(x,y)
                t = tile(x,y)
                word = old if variant == 'before' else new
                check('precise plinth terrain frame loaded', t['terrain_shape'] == word & 1023 and t['terrain_frame'] == (word>>10)&31)
                if variant == 'before':
                    references[x,y,'cap'] = signature(t)
                else:
                    check('plinth physical metadata unchanged', signature(t) == references[x,y,'cap'])
            check('passive observations do not change quest flags', flags() == initial_flags)

            load_original()
            for x,y in existing+added:
                load_original()
                do('teleport', map=0, x=x, y=y, z=0, activate_eggs=False)
                if variant == 'before':
                    destination = None
                    for dx,dy in ((3,0),(0,3),(-3,0),(0,-3),(1,0),(0,1),(-1,0),(0,-1)):
                        q = do('path_query', x=x+dx, y=y+dy, z=0)
                        if q['found'] and not q['blocked_destination']:
                            destination = x+dx,y+dy
                            break
                    routes[x,y] = destination
                else:
                    destination = routes[x,y]
                check('selected cave fixture has a native walkable route', destination is not None)
                st, movement = walk_to(*destination)
                v = do('view_state')
                t = tile(st['x'],st['y'])
                if variant == 'before':
                    references[x,y,'walk'] = v,t
                else:
                    before_view,before_tile = references[x,y,'walk']
                    check('walked cave lighting/dungeon/ice metadata retained',
                          all(t[k] == before_tile[k] for k in fields[:4]))
                    check('new canopy disappears from actual cave floor', v['render_skip_lift'] <= 15)
                    if (x,y) in existing:
                        check('original cave ceiling cutoff retained', v['render_skip_lift'] == before_view['render_skip_lift'])
                    else:
                        check('demonstrated missing ceiling corrected natively',
                              before_view['render_skip_lift'] == 255 and v['render_skip_lift'] == 15)
                report['variants'][variant]['walks'].append({'setup':[x,y,0], 'actual':[st['map'],st['x'],st['y'],st['z']], 'view':v})
                if (x,y) in added or (x,y) == (1720,2500):
                    capture('inside-'+str(x)+'-'+str(y))

            # Source-reviewed mirror destinations affected by this roof envelope.
            for x,y,z in ((1478,2456,2),(2318,2185,0)):
                do('teleport', map=0, x=x, y=y, z=z, activate_eggs=False)
                v = do('view_state')
                if variant == 'before':
                    references[x,y,'mirror'] = v
                else:
                    check('native affected mirror camera cutoff retained',
                          v['render_skip_lift'] == references[x,y,'mirror']['render_skip_lift'] <= 15)
            report['not_tested'].append(variant+': mirror target mechanism observed, not random natural mirror branch replay')

            # Actual original stairs: neither a warp command nor successful
            # dispatch establishes arrival. The engine must transfer the party.
            load_original()
            do('teleport', map=1, x=2582, y=100, z=0, activate_eggs=False)
            st,m = walk_to(2579,98,3,expected_map=0)
            check('original stair physically enters Furnace', st['map'] == 0 and abs(st['x']-1905)<=2 and abs(st['y']-2407)<=2)
            v = do('view_state')
            check('Furnace is revealed after native stair entry', v['avatar_map'] == v['view_map'] == 0 and v['render_skip_lift'] <= 15)
            party = [a for a in registry() if a['in_party']]
            check('companions physically arrive on the destination map', bool(party) and all(a['map'] == 0 for a in party))
            report['variants'][variant]['stairs'].append({'direction':'entry', 'actual':[st['map'],st['x'],st['y'],st['z']], 'view':v})
            capture('native-Furnace-entry')
            do('teleport', map=0, x=1906, y=2407, z=0, activate_eggs=False)
            st,m = walk_to(1910,2407,0,expected_map=1)
            check('original stair physically exits Furnace', st['map'] == 1 and abs(st['x']-2583)<=2 and abs(st['y']-98)<=2)
            check('companions physically return on the destination map', all(a['map'] == 1 for a in registry() if a['in_party']))
            report['variants'][variant]['stairs'].append({'direction':'exit','actual':[st['map'],st['x'],st['y'],st['z']]})

            load_original()
            do('teleport', map=0, x=1752, y=1048, z=0, activate_eggs=False)
            view = do('view_state')
            do('save', slot=5)
            do('load', slot=5)
            check('native interior clipping survives save/load',
                  do('view_state')['render_skip_lift'] == view['render_skip_lift'])
            for row in (samples[:2]+ceilings[:2]):
                x,y,z,shape,frame,n = row
                entry(x,y)
                count = sum(o['shape']==shape and o['frame']==frame and o['z']==z and o['map']==0
                            for o in tile(x,y)['anchored_objects'])
                check('physical roof presence survives native reload', count == (0 if variant == 'before' else 1))
            do('teleport', map=0, x=2028, y=2540, z=1, activate_eggs=False)
            view = do('view_state')
            check('ocean-side camera remains exterior', view['render_skip_lift'] == 255)
            capture('ocean-side-exterior')
            check('no quest changes remain after original-save reload', flags() == initial_flags)
            check('original owner archive preserved', hashlib.sha256(args.owner_save.read_bytes()).hexdigest() == source_hash)
        finally:
            cleanup = d.close()
            report['variants'][variant]['cleanup'] = cleanup
            report.update(assertions=len(report['checks']), failures=sum(not c['pass'] for c in report['checks']))
            (output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        if cleanup['result'] != 'PASS' or cleanup['termination'] != 'normal':
            raise AssertionError('Native run did not finish normally: '+str(cleanup))
        print(variant, d.assertions, 'PASS', flush=True)
    report['completed'] = True
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print('TOTAL', report['assertions'], 'PASS', flush=True)


if __name__ == '__main__':
    main()
