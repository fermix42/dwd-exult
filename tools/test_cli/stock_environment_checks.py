"""Native resource/environment comparisons; synthetic entrance setup, no campaign claim."""
import argparse
import json
import time
from pathlib import Path
from driver import BASE, Driver

POINTS = [(391,1382), (647,873), (753,876), (35,1942), (2937,2727)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'patch', 'gamedat', 'original-gamedat'):
        p.add_argument('--'+key, type=Path if key != 'run' else str, required=True)
    p.add_argument('--active-map-first', action='store_true')
    p.add_argument('--operate-lever', action='store_true')
    a = p.parse_args()
    report = {'scope': __doc__, 'checks': [], 'samples': {},
              'active_map_first': a.active_map_first}
    failures = 0
    for variant in ('original', 'candidate'):
        d = Driver()
        try:
            options = {'patch_path': str(a.patch.resolve())} if variant == 'candidate' else {}
            d.init({'game': 'si', 'run': a.run+'-'+variant,
                    'gamedat_fixture': str((a.gamedat if variant == 'candidate'
                                            else a.original_gamedat).resolve()), **options})
            samples = {}
            for x, y in POINTS:
                if a.active_map_first:
                    d.execute({'cmd':'teleport','map':1 if variant=='candidate' else 0,
                               'x':x,'y':y,'z':0,'activate_eggs':False})
                samples[f'{x},{y}'] = d.execute({'cmd': 'inspect_map_tile', 'map':
                    1 if variant == 'candidate' else 0, 'x': x, 'y': y, 'load': True})
            report['samples'][variant] = samples
            if a.operate_lever:
                if not a.active_map_first:
                    raise ValueError('Lever operation requires active-map setup')
                before = [o for o in samples['2937,2727']['anchored_objects'] if o['shape']==787]
                objects = d.execute({'cmd':'find_objects','shape':787,'radius':8,'limit':50})['objects']
                lever = next(o for o in objects if o['tile']['x']==2937 and o['tile']['y']==2727)
                d.execute({'cmd':'interact_object','ref':lever['ref']})
                deadline = time.monotonic()+15
                while time.monotonic()<deadline:
                    state = d.state()
                    if state['input_owner']=='acknowledgement':
                        d.execute({'cmd':'continue'})
                    elif state['input_owner']!='gameplay':
                        raise RuntimeError('Unexpected lever input owner: '+state['input_owner'])
                    value = d.execute({'cmd':'inspect_map_tile','map':1 if variant=='candidate' else 0,
                                       'x':2937,'y':2727,'load':False})
                    after = [o for o in value['anchored_objects'] if o['shape']==787]
                    if after != before and not state['in_usecode']:
                        break
                    time.sleep(.05)
                else:
                    raise TimeoutError('Lever activation produced no native state change')
                report[variant+'_lever'] = {'before':before,'after':after}
            if variant == 'candidate':
                def check(name, passed):
                    d.assertions += 1
                    d.failures += not passed
                    report['checks'].append({'check': name, 'pass': bool(passed)})
                    print(json.dumps(report['checks'][-1]), flush=True)
                for point, value in samples.items():
                    source = report['samples']['original'][point]
                    check(point+' original terrain preserved', all(value[k] == source[k]
                          for k in ('terrain_shape', 'terrain_frame')))
                    check(point+' original dungeon/ice metadata preserved', all(value[k] == source[k]
                          for k in ('dungeon_lift', 'ice_dungeon')))
                for x,y,shape in ((35,1942,690), (35,1954,692), (60,1937,275), (406,2548,275)):
                    value = d.execute({'cmd':'inspect_map_tile','map':1,'x':x,'y':y,'load':True})
                    check(f'Native static removal at{x},{y}',
                          not any(o['shape'] == shape for o in value['anchored_objects']))
                old = d.execute({'cmd':'inspect_map_tile','map':1,'x':2936,'y':2726,'load':True})
                fixed = samples['2937,2727']
                check('Silver Seed lever at corrected native tile/lift',
                      not any(o['shape']==787 for o in old['anchored_objects']) and
                      any(o['shape']==787 and o['z']==2 for o in fixed['anchored_objects']))
                if a.operate_lever:
                    check('Silver Seed lever activation matches original native behavior',
                          report['candidate_lever']==report['original_lever'])
                d.execute({'cmd':'save','slot':3})
                d.execute({'cmd':'load','slot':3})
                fixed = d.execute({'cmd':'inspect_map_tile','map':1,'x':2937,'y':2727,'load':True})
                check('Static lever correction survives native save/load',
                      any(o['shape']==787 and o['z']==2 for o in fixed['anchored_objects']))
                check('Silver Seed dungeon metadata survives native save/load',
                      all(fixed[k]==report['samples']['original']['2937,2727'][k]
                          for k in ('dungeon_lift','ice_dungeon')))
            d.execute({'cmd':'exit'})
        except Exception as exc:
            d.failures += 1
            report.setdefault('errors', []).append({'variant':variant,'error':str(exc)})
        finally:
            result = d.close()
            failures += d.failures
            report[variant+'_result'] = result
    fixture = BASE/'fixtures'/a.run
    fixture.mkdir(parents=True, exist_ok=False)
    (fixture/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'failures':failures,'checks':len(report['checks'])}))
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
