"""Exercise Hawk's original assignment/activation block; not quest progression."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time
from driver import BASE, Driver
from map_loading_checks import ifix


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'patch', 'gamedat', 'original-usecode', 'restoration-source'):
        p.add_argument('--'+key, required=True)
    p.add_argument('--native-handoff', action='store_true')
    a = p.parse_args()
    sys.path.insert(0, str(Path(a.restoration_source)/'tools'))
    from native_usecode import Function, read_functions, intrinsic_ids
    from usecode_runtime_schedules import native_activation
    ids = intrinsic_ids(Path(__file__).resolve().parents[2])
    original = {f.id:f for f in read_functions(Path(a.original_usecode).read_bytes())}
    fixture = BASE/'fixtures'/a.run
    fixture.mkdir(parents=True, exist_ok=False)
    patch = fixture/'patch'
    shutil.copytree(a.patch, patch)
    (patch/'u7ifix00').write_bytes(ifix([(160,160,0,690,0)]))
    # Original428:285..297 evaluates and assigns Hawk's later duty. Insert an
    # authored acknowledgement before its original29E activation, so assignment
    # and activation are independently observed without touching quest flags.
    body = original[0x428].code[0x285:0x29b] + b'\x1c\0\0\x33'
    body += original[0x428].code[0x29b:0x29e]
    if a.native_handoff:
        body += native_activation(ids,0,1,0,0x39,original[0x428].code[0x29f:0x2a2])
    else:
        body += original[0x428].code[0x29e:0x2a2]
    body += b'\x25'
    # Retain native helper statics referenced by the natural opening save.
    candidate=read_functions((patch/'usecode').read_bytes())
    candidate=[f for f in candidate if f.id!=690]
    candidate.append(Function(690,b'*\0',0,2,b'',body))
    (patch/'usecode').write_bytes(b''.join(f.encode() for f in candidate))
    d=Driver();report={'scope':__doc__,'native_handoff':a.native_handoff,'checks':[],'events':[]}
    def do(cmd,**values):
        r=d.execute({'cmd':cmd,**values});report['events'].append({'cmd':cmd,'values':values,'result':r});return r
    def actor():return do('inspect_npc_registry',offset=40,limit=1)['actors'][0]
    def check(name,passed):
        d.assertions+=1;d.failures+=not passed
        report['checks'].append({'check':name,'pass':bool(passed)})
        print(json.dumps(report['checks'][-1]),flush=True)
    try:
        d.init({'game':'si','run':a.run,'patch_path':str(patch),'gamedat_fixture':str(Path(a.gamedat).resolve())})
        do('teleport',x=160,y=162,z=0,map=0,activate_eggs=False)
        before=actor();check('Natural opening fixture has Hawk on Map01',before['map']==1)
        control=next(o for o in do('find_objects',shape=690,radius=8,limit=20)['objects'] if o['tile']['x']==160)
        do('interact_object',ref=control['ref'])
        end=time.monotonic()+8
        while d.state()['input_owner']!='acknowledgement':
            if time.monotonic()>end:raise TimeoutError('Assignment pause not reached')
            time.sleep(.05)
        assigned=actor()
        check('Original future assignment preserves current XYZ/map and activity',all(before[k]==assigned[k] for k in ('map','x','y','z','schedule')))
        check('Original native assignment retains ordinary Map00 duty coordinates',len(assigned['duties'])==1 and assigned['duties'][0]['x']==1283 and assigned['duties'][0]['y']==2247 and assigned['duties'][0]['type']==26)
        do('continue');end=time.monotonic()+8
        while d.state()['in_usecode']:
            if time.monotonic()>end:raise TimeoutError('Original activation not completed')
            time.sleep(.05)
        after=actor();report['before']=before;report['assigned']=assigned;report['after']=after
        check('Original activation reaches Map00 duty at original XYZ',after['map']==0 and after['x']==1283 and after['y']==2247 and after['schedule']==26)
        do('save',slot=1);do('load',slot=1)
        loaded=actor();check('Native save/load preserves actual duty map and state',all(loaded[k]==after[k] for k in ('map','x','y','z','schedule','duties')))
        do('exit')
    except Exception as exc:
        d.failures+=1;report['error']=str(exc)
    finally:
        report['result']=d.close();(fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(d.failures))


if __name__=='__main__':raise SystemExit(main())
