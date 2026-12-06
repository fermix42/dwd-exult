"""Exercise an original crystal ball; native entrance setup, no quest overrides."""
import argparse
import json
from pathlib import Path
import time
from driver import BASE, Driver


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'patch', 'gamedat', 'original-gamedat'):
        p.add_argument('--'+key, type=Path if key!='run' else str, required=True)
    p.add_argument('--native-viewer', action='store_true')
    a = p.parse_args()
    report = {'scope':__doc__, 'checks':[], 'observations':{}}
    failures = 0
    for variant in ('original', 'candidate'):
        d = Driver()
        try:
            options = {'patch_path':str(a.patch.resolve())} if variant=='candidate' else {}
            d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(
                (a.gamedat if variant=='candidate' else a.original_gamedat).resolve()), **options})
            setup = d.execute({'cmd':'teleport','map':0,'x':853,'y':2693,'z':0,'activate_eggs':False})
            objects = d.execute({'cmd':'find_objects','shape':519,'radius':8,'limit':30})['objects']
            ball = next(o for o in objects if o['tile']['x']==851 and o['tile']['y']==2691)
            before = d.state()
            report['observations'][variant] = {'setup':setup,'ball':ball,'before':before}
            d.execute({'cmd':'interact_object','ref':ball['ref']})
            deadline = time.monotonic()+25
            trace = []
            report['observations'][variant]['trace'] = trace
            while time.monotonic()<deadline:
                state, view = d.state(), d.execute({'cmd':'view_state'})
                trace.append({'state':{k:state[k] for k in ('map','x','y','z','input_owner','dont_move')},'view':view})
                if view['camera_npc'] != 0:
                    break
                if state['input_owner']=='acknowledgement':d.execute({'cmd':'continue'})
                elif state['input_owner']!='gameplay':raise RuntimeError('Unexpected scene input owner: '+state['input_owner'])
                time.sleep(.05)
            else:raise TimeoutError('Original crystal-ball remote camera not reached')
            report['observations'][variant] = {'setup':setup,'ball':ball,'before':before,'trace':trace}
            passed = view['view_map']==view['camera_map']
            d.assertions += 1
            d.failures += not passed
            check = {'check':variant+' original crystal-ball view follows actual target map','pass':passed,
                     'avatar_map':state['map'],'camera_map':view['camera_map'],'view_map':view['view_map']}
            report['checks'].append(check)
            print(json.dumps(check),flush=True)
            if a.native_viewer and variant=='candidate':
                report['viewer_capture'] = d.execute({'cmd':'screenshot'})
                d.execute({'cmd':'key','key':'escape'})
                deadline = time.monotonic()+5
                while time.monotonic()<deadline and d.state()['in_usecode']:
                    time.sleep(.05)
                after = d.execute({'cmd':'view_state'})
                report['viewer_after_escape'] = after
                passed = after['view_map']==after['camera_map']
                d.assertions += 1
                d.failures += not passed
                check = {'check':'native viewer preserves original live target view after modal close',
                         'pass':passed,'view_map':after['view_map'],'camera_map':after['camera_map']}
                report['checks'].append(check)
                print(json.dumps(check),flush=True)
            d.execute({'cmd':'exit'})
        except Exception as exc:
            d.failures += 1
            report.setdefault('errors',[]).append({'variant':variant,'error':str(exc)})
        finally:
            result = d.close()
            failures += d.failures
            report[variant+'_result'] = result
    fixture = BASE/'fixtures'/a.run
    fixture.mkdir(parents=True,exist_ok=False)
    (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'failures':failures,'errors':report.get('errors')}))
    return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
