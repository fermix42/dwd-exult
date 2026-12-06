"""Synthetic native camera composition boundaries; not original campaign progress."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import time
from driver import BASE, Driver
from map_loading_checks import ifix


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('run','patch','restoration-source'):p.add_argument('--'+key,required=True)
    a=p.parse_args();sys.path.insert(0,str(Path(a.restoration_source)/'tools'))
    from native_usecode import Function, read_functions, intrinsic, intrinsic_ids, local, pop, push
    engine=Path(__file__).resolve().parents[2];ids=intrinsic_ids(engine)
    fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
    patch=fixture/'patch';shutil.copytree(a.patch,patch)
    cases=[('forward',690,160,0,0,1,192,192,0,True),
           ('reverse',692,164,1,0,0,192,192,0,True),
           ('target-lift6',691,168,0,0,1,192,192,6,True),
           ('equalXYZ',693,172,0,0,1,172,162,0,True),
           ('object-target',694,176,1,0,0,192,192,0,False),
           ('origin-lift6',695,180,1,6,0,192,192,0,True)]
    for m in (0,1):
        directory=patch if m==0 else patch/'map01'
        (directory/'u7ifix00').write_bytes(ifix([(x,160,z,shape,0) for _,shape,x,origin,z,*_ in cases if origin==m]))
    fs={f.id:f for f in read_functions((patch/'usecode').read_bytes())}
    helper=fs[0xa103]
    call=b'\xa4'+(0xa103).to_bytes(4,'little')
    actions={}
    for _,shape,x,origin,z,target,tx,ty,tz,actor in cases:
        body=push(target)+push(tz)+push(ty)+push(tx)+b'\x1e\x04\0'
        body+=push(495 if actor else 690)+intrinsic(ids['create_new_object2'],2)+pop(0)
        if actor:body+=push(15)+local(0)+intrinsic(ids['set_schedule_type'],2,False)
        body+=local(0)+call+b'\x1c\0\0\x33'+push(-356)+call
        body+=local(0)+intrinsic(ids['remove_item'],1,False)+b'\x25'
        actions[shape]=Function(shape,b'*\0',0,1,b'',body)
    output=[]
    for i in range(4096):output.append(actions.get(i,Function(i,b'',0,0,b'',b'\x25')).encode())
    output.append(helper.encode());(patch/'usecode').write_bytes(b''.join(output))
    d=Driver();report={'scope':__doc__,'checks':[],'events':[]}
    def do(cmd,**values):
        result=d.execute({'cmd':cmd,**values});report['events'].append({'cmd':cmd,'values':values,'result':result});return result
    def check(name,passed):
        d.assertions+=1;d.failures+=not passed
        report['checks'].append({'check':name,'pass':bool(passed)})
        print(json.dumps(report['checks'][-1]),flush=True)
        if not passed:raise AssertionError(name)
    try:
        d.init({'game':'si','run':a.run,'patch_path':str(patch)})
        for label,shape,x,origin,z,target,tx,ty,tz,actor in cases:
            do('teleport',map=origin,x=x,y=162,z=z,activate_eggs=False)
            before=d.state();flags=do('inspect_global_flags',offset=0,limit=256)['values']
            objects=do('find_objects',shape=shape,radius=8,limit=30)['objects']
            control=next(o for o in objects if o['tile']['x']==x and o['tile']['y']==160)
            do('interact_object',ref=control['ref']);deadline=time.monotonic()+8
            while d.state()['input_owner']!='acknowledgement':
                if time.monotonic()>deadline:raise TimeoutError('Native authored pause not reached')
                time.sleep(.05)
            view=do('view_state');during=d.state()
            check(label+' selects target map',view['view_map']==target and (not actor or view['camera_map']==target))
            check(label+' restores Avatar XYZ/map before visible pause',all(during[k]==before[k] for k in ('map','x','y','z')))
            do('continue');deadline=time.monotonic()+8
            while d.state()['in_usecode']:
                if time.monotonic()>deadline:raise TimeoutError('Native return not completed')
                time.sleep(.05)
            view=do('view_state');after=d.state()
            check(label+' returns view and preserves Avatar flags',view['view_map']==view['avatar_map']==origin and view['camera_npc']==0 and after['flags']==before['flags'])
            check(label+' preserves original global flags',do('inspect_global_flags',offset=0,limit=256)['values']==flags)
        for m,slot in ((1,1),(0,2)):
            do('teleport',map=m,x=160,y=162,z=0,activate_eggs=False)
            do('save',slot=slot);do('load',slot=slot);view=do('view_state')
            check('Map'+str(m)+' native save/load retains ordinary Avatar view',view['view_map']==view['avatar_map']==view['camera_map']==m and view['camera_npc']==0)
        do('exit')
    except Exception as exc:
        d.failures+=1;report['error']=str(exc)
    finally:
        report['result']=d.close();(fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(d.failures))


if __name__=='__main__':raise SystemExit(main())
