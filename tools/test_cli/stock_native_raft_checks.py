"""Native SI raft qualification through the existing disposable CLI Driver.

Entrance teleport is fixture setup only. Voyage waypoints must be short native
raft-center targets; no teleport, quest edits or actor placement occurs in tests.
Supply a private JSON list with --route for a longer preplanned voyage returning
to the original berth. Assets, saves, captures and raw observations stay private.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

from driver import BASE, Driver
from partition_save_checks import archive_files


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--run', required=True)
    ap.add_argument('--owner-save', type=Path, required=True)
    ap.add_argument('--route', type=Path)
    ap.add_argument('--patch', type=Path, help='Optional conventional candidate patch for pre-install checks')
    ap.add_argument('--collision', action='store_true', help='Exercise retained natural ice west of the original berth')
    args = ap.parse_args()
    if not args.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run):
        ap.error('A fresh safe run name is required')
    route = json.loads(args.route.read_text()) if args.route else [[957, 632], [969, 632]]
    if not route or any(not isinstance(p, list) or len(p) != 2 or any(type(v) is not int or not 0 <= v < 3072 for v in p) for p in route):
        ap.error('Route must be a nonempty JSON list of native center XY pairs')
    source = args.owner_save.read_bytes()
    fixture = BASE/'runs'/(args.run+'-input')
    fixture.mkdir(parents=True, exist_ok=False)
    (fixture/'.exult-test-run').write_text('Disposable native raft entrance; no quest edits')
    gd = fixture/'gamedat'
    gd.mkdir()
    for name, data in archive_files(source).items():
        target = gd/name
        if not target.resolve().is_relative_to(gd.resolve()):
            raise ValueError('Unsafe archive path')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    out = BASE/'fixtures'/args.run
    out.mkdir(parents=True, exist_ok=False)
    d = Driver()
    report = {'completed': False, 'checks': [], 'events': [],
              'setup': 'Read-only same-mod save copy, party entrance at990,632 Map00; eggs disabled only for entrance teleport. No flags or actor properties assigned.',
              'source_sha256': hashlib.sha256(source).hexdigest()}

    def do(cmd, **kw):
        result = d.execute({'cmd': cmd, **kw})
        report['events'].append({'cmd': cmd, 'args': kw, 'result': result})
        return result

    def check(name, ok):
        d.assertions += 1
        d.failures += not ok
        report['checks'].append({'name': name, 'pass': bool(ok)})
        print(name, bool(ok), flush=True)
        if not ok:
            raise AssertionError(name)

    def party():
        return [a for off in (0, 128, 256) for a in do('inspect_npc_registry', offset=off, limit=128)['actors'] if a['in_party'] and not a['dead']]

    def flags():
        first = do('inspect_global_flags', offset=0, limit=256)
        return first['values'] + sum([do('inspect_global_flags', offset=i, limit=256)['values'] for i in range(256, first['total'], 256)], [])

    def aboard(name):
        b = d.state()['barge']
        check(name, b is not None and all(a['map'] == b['map'] == 0 and a['z'] == 1 and b['x']-11 <= a['x'] <= b['x'] and b['y']-11 <= a['y'] <= b['y'] for a in party()))

    def sections():
        return do('find_objects', radius=25, shape=504, limit=20)['objects']

    def board():
        candidates = sorted([o for o in sections() if o['reachable'] and o['hit_test_target']], key=lambda o: o['distance'])
        check('native raft section can be clicked', bool(candidates))
        do('interact_object', ref=candidates[0]['ref'])
        # Preserve the original approach animation and callback timing.
        end = time.monotonic()+12
        while time.monotonic() < end:
            do('wait', timeout=.25)
            s = d.state()
            if s['barge'] and s['z'] == 1 and not s['moving']:
                break
        do('wait', timeout=2)
        aboard('all living party physically boarded')

    def screen(x, y, clamp=False):
        s, v = d.state(), do('view_state')
        px, py = (x-v['scroll_x'])*8-4*s['z']+4, (y-v['scroll_y'])*8-4*s['z']+4
        if clamp:
            return max(0, min(s['view_width']-1, px)), max(0, min(s['view_height']-1, py))
        if not (0 <= px < s['view_width'] and 0 <= py < s['view_height']):
            raise ValueError('Use short visible native waypoints')
        return px, py

    def steer(x, y, expect_block=False):
        before = d.state()['barge']
        crew = party()
        px, py = screen(x, y)
        do('steer', x=px, y=py)
        end = time.monotonic()+4
        while time.monotonic() < end:
            do('wait', timeout=.1)
            if not d.state()['barge']['moving']:
                break
        do('stop_steering')
        after = d.state()['barge']
        if expect_block:
            check('native ice collision stops actual motion', (after['center_x'], after['center_y']) != (x, y) and not after['moving'] and x < after['center_x'] < before['center_x'] and after['center_y'] == y)
            edge = [do('inspect_map_tile', map=0, x=after['x']-12, y=yy, load=False) for yy in range(after['y']-11, after['y']+1)]
            check('new leading edge has native obstruction', any(t['native_swim_blocked'] for t in edge))
        else:
            check('actual native raft arrival '+str((x, y)), (after['center_x'], after['center_y']) == (x, y))
        delta = after['x']-before['x'], after['y']-before['y']
        check('physical passenger translation '+str((x, y)), all((a['npc'], a['map'], a['x']+delta[0], a['y']+delta[1], a['z']) == (b['npc'], b['map'], b['x'], b['y'], b['z']) for a, b in zip(crew, party())))

    try:
        d.init({'game': 'si', **({'patch_path': str(args.patch.resolve())} if args.patch else {'mod': 'sirnative01'}), 'run': args.run, 'gamedat_fixture': str(gd)})
        check('save directory disposable', Path(d.state()['save_path']).resolve().is_relative_to(BASE.resolve()))
        (Path(d.state()['save_path'])/'exult09si.sav').write_bytes(source)
        do('load', slot=9)
        original_flags, original_party = flags(), party()
        do('teleport', map=0, x=990, y=632, z=0, activate_eggs=False)
        board()
        b = d.state()['barge']
        check('original native dimensions and map', (b['xtiles'], b['ytiles'], b['map']) == (12, 12, 0))
        if args.collision:
            for x in (957, 945, 933, 921, 909):
                steer(x, 632)
            steer(897, 632, expect_block=True)
            while d.state()['barge']['center_x'] < 969:
                steer(min(969, d.state()['barge']['center_x']+12), 632)
        checkpoints = set()
        for x, y in route:
            steer(x, y)
            if (x, y) in ((100, 960), (100, 1200)) and (x, y) not in checkpoints:
                checkpoints.add((x, y))
                before, crew = d.state()['barge'], party()
                do('save', slot=7)
                do('load', slot=7)
                after = d.state()['barge']
                check('ocean active vessel save load '+str((x, y)), after is not None and all(before[k] == after[k] for k in ('x', 'y', 'z', 'map', 'xtiles', 'ytiles')))
                check('ocean passenger save load '+str((x, y)), [(a['npc'], a['map'], a['x'], a['y'], a['z']) for a in crew] == [(a['npc'], a['map'], a['x'], a['y'], a['z']) for a in party()])
                do('screenshot', full=True)
        check('review route returned to original berth', (d.state()['barge']['x'], d.state()['barge']['y']) == (975, 638))
        raft = sections()
        check('nine original section frames retained', sorted(o['frame'] for o in raft) == list(range(9)))
        check('original assembly coordinates retained', sorted((o['tile']['x'], o['tile']['y'], o['tile']['z']) for o in raft) == sorted((x, y, 0) for x in (967, 971, 975) for y in (630, 634, 638)))
        before = party()
        do('save', slot=5)
        do('load', slot=5)
        aboard('native afloat save load retains party')
        check('passenger saved positions retained', [(a['npc'], a['x'], a['y'], a['z']) for a in before] == [(a['npc'], a['x'], a['y'], a['z']) for a in party()])
        raft = [o for o in sections() if o['reachable'] and o['hit_test_target']]
        do('interact_object', ref=raft[0]['ref'])
        do('wait', timeout=.5)
        check('original second click releases vessel', d.state()['barge'] is None)
        for i in range(100):
            s = d.state()
            if s['x'] >= 985 and s['z'] == 0:
                break
            px, py = screen(990, 632, clamp=True)
            do('walk', x=px, y=py)
            do('wait', timeout=.15)
        do('stop_walking')
        do('wait', timeout=4)
        check('party physically disembarks to dry shore', all(a['map'] == 0 and a['x'] > 975 and a['z'] == 0 for a in party()))
        do('save', slot=6)
        before = party()
        do('load', slot=6)
        check('shore saved positions retained', [(a['npc'], a['x'], a['y'], a['z']) for a in before] == [(a['npc'], a['x'], a['y'], a['z']) for a in party()])
        check('all'+str(len(original_flags))+' quest flags retained', flags() == original_flags)
        check('living party inventory counts retained', [(a['npc'], a['shape'], a['inventory_count']) for a in party()] == [(a['npc'], a['shape'], a['inventory_count']) for a in original_party])
        board()
        steer(957, 632)
        aboard('native reboarding and steering after shore reload')
        check('owner source bytes unchanged', hashlib.sha256(args.owner_save.read_bytes()).hexdigest() == report['source_sha256'])
        report['completed'] = True
    finally:
        report['cleanup'] = d.close()
        (out/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    print('NATIVE RAFT', len(report['checks']), 'PASS')


if __name__ == '__main__':
    main()
