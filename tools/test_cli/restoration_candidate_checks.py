"""Representative native candidate mechanisms, using an explicit disposable setup.

Resume a naturally completed opening. Avatar placement near a reviewed entrance
is synthetic setup; subsequent walking/egg travel is real, not campaign progress.
"""
import argparse
import json
from pathlib import Path
import time

from driver import BASE, Driver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--gamedat-fixture', required=True)
    parser.add_argument('--mod', default='sirdev')
    parser.add_argument('--patch', type=Path)
    args = parser.parse_args()
    driver = Driver(); report = {'scope': __doc__, 'checks': [], 'events': []}

    def do(cmd, **values):
        result = driver.execute({'cmd': cmd, **values})
        report['events'].append({'command': {'cmd': cmd, **values}, 'response': result})
        return result

    def check(name, ok):
        driver.assertions += 1; driver.failures += not ok
        report['checks'].append({'check': name, 'pass': bool(ok)})
        print(json.dumps(report['checks'][-1]), flush=True)

    def registry():
        return do('inspect_npc_registry', offset=0, limit=200)['actors'] + do('inspect_npc_registry', offset=200, limit=156)['actors']

    def walk_portal(x, y, z, m, destination, label):
        report[label+'_path'] = do('path_query', x=x, y=y, z=z)
        do('move_to', x=x, y=y, z=z)
        end = time.monotonic()+15
        while time.monotonic() < end:
            state = driver.state()
            if state['map'] == m and abs(state['x']-destination[0]) <= 2 and abs(state['y']-destination[1]) <= 2:
                break
            if state['input']:
                raise RuntimeError('Unexpected input owner during portal test')
            time.sleep(.03)
        check(label+' actual native arrival', state['map'] == m and abs(state['x']-destination[0]) <= 2 and abs(state['y']-destination[1]) <= 2)
        return state

    try:
        options = {'patch_path': str(args.patch.resolve())} if args.patch else {}
        do('init', game='si', mod=args.mod, run=args.run, gamedat_fixture=args.gamedat_fixture, **options)
        state = driver.state()
        check('Resumed natural opening on genuine shoreline', state['map'] == 0 and state['si_first_scene'] == 1 and not state['dont_move'])
        actors = registry()
        check('Exactly356 unique canonical NPC identities in integrated world', len(actors) == len({a['npc'] for a in actors}) == 356)
        do('teleport', x=1052, y=1732, z=0, map=0, activate_eggs=False)
        walk_portal(1052, 1729, 0, 1, [391, 1382], 'T145 Map00 to Map01')
        before = driver.state(); do('save', slot=1); do('load', slot=1); after = driver.state()
        check('Integrated Map01 save/load preserves actual arrival', before['map'] == after['map'] == 1 and all(before[k] == after[k] for k in ['map','x','y','z']))
        walk_portal(391, 1383, 1, 0, [1052, 1731], 'T107 Map01 to Map00')
        before = driver.state(); do('save', slot=2); do('load', slot=2); after = driver.state()
        check('Integrated Map00 save/load preserves return arrival', before['map'] == after['map'] == 0 and all(before[k] == after[k] for k in ['map','x','y','z']))
        actors = registry()
        check('Loading both maps and saves retains356 unique global actors', len(actors) == len({a['npc'] for a in actors}) == 356)
        do('teleport', x=753, y=876, z=0, map=1, activate_eggs=False)
        walk_portal(756, 876, 0, 1, [647, 873], 'T067 native Map01 snowy allocation return')
        do('screenshot')
        do('exit')
    except Exception as exc:
        report['error'] = str(exc); driver.failures += 1
    finally:
        report['result'] = driver.close()
        fixture = BASE/'fixtures'/args.run; fixture.mkdir(parents=True, exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result': report['result'], 'error': report.get('error')}), flush=True)
    return int(bool(driver.failures))


if __name__ == '__main__':
    raise SystemExit(main())
