"""Controlled native Sunrise Isle/Balance/Eye tests, not campaign progression."""
import argparse
import json
from pathlib import Path
import time
from driver import BASE, Driver, EngineRefusal
from stock_fixture_flags import prepare


def fixture(source, name, candidate, case):
    flags={7:0,8:0,9:0,10:0,689:int(case=='missing-eye')}
    result=prepare(source,name,flags)
    items=[(640,0,2364,29,8),(616,0,2363,29,8) if case=='missing-crown' else (616,0,2365,30,6),(638,0,2365,29,8)]
    if case!='missing-crown':items.append((1004,2,2366,29,8))
    if case=='missing-eye':items.append((209,19,2365,27,8))
    target=result/('map01' if candidate else '')/'u7ireg09'
    # Explicit ordinary native world objects in a private, copied fixture only.
    data=b''.join(bytes((6,x%256,y%256,shape&255,((shape>>8)&3)|(frame<<2),z<<4,0))
                  for shape,frame,x,y,z in items)
    target.write_bytes(data+target.read_bytes())
    (result.parent/'mechanism-objects.json').write_text(json.dumps({'case':case,'items':items,'synthetic_setup':True})+'\n')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True)
    for name in ('patch','gamedat','original-gamedat'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--case',choices=('complete','missing-eye','missing-crown'),default='complete')
    a=p.parse_args();report={'scope':__doc__,'case':a.case,'checks':[],'observations':{}};failures=0
    def check(name,passed):
        nonlocal failures
        report['checks'].append({'check':name,'pass':bool(passed)});failures+=not passed
        print(json.dumps(report['checks'][-1]),flush=True)
    for v in ('original','candidate'):
        d=Driver();o={'samples':[]};report['observations'][v]=o;c=v=='candidate'
        try:
            source=fixture(a.gamedat if c else a.original_gamedat,a.run+'-setup-'+v,c,a.case)
            d.init({'game':'si','run':a.run+'-'+v,'gamedat_fixture':str(source),**({'patch_path':str(a.patch.resolve())} if c else {})})
            d.execute({'cmd':'teleport','map':int(c),'x':2367,'y':32,'z':6,'activate_eggs':False})
            # Moving an ordinary physical world object runs the original
            # something-on egg. Offerings themselves remain untouched by setup actions.
            bottle=next(x for x in d.execute({'cmd':'find_objects','shape':616,'radius':8,'limit':20})['objects']
                        if (x['tile']['x'],x['tile']['y'])==((2363,29) if a.case=='missing-crown' else (2365,30)))
            ava=d.execute({'cmd':'inspect_world','radius':8,'limit':100})['avatar']
            d.execute({'cmd':'interact_object','ref':ava});time.sleep(.3)
            d.execute({'cmd':'move_gump','ref':ava,'x':200,'y':100})
            d.execute({'cmd':'transfer_item','ref':bottle['ref'],'destination':ava})
            start=time.monotonic();seen=False;speech_guard_checked=False
            while time.monotonic()-start<45:
                s=d.state();o['samples'].append(s)
                seen |= bool(s['dont_move'] or s['scripts'])
                if s['input_owner'] in ('acknowledgement','speech_acknowledgement'):
                    if s['input_owner']=='speech_acknowledgement' and not speech_guard_checked:
                        refused=False
                        try:d.execute({'cmd':'dismiss'})
                        except EngineRefusal as exc:refused='speech_requires_continue' in str(exc)
                        check(v+' speech rejects unrelated dismissal',refused)
                        speech_guard_checked=True
                    d.execute({'cmd':'continue'})
                elif s['gumps']:
                    close=next(x for x in d.execute({'cmd':'controls'})['controls'] if x['action']=='close' and x['available'])
                    d.execute({'cmd':'activate_control','id':close['id']})
                elif s['input_owner']!='gameplay':raise RuntimeError('Unsupported owner '+s['input_owner'])
                elif not s['dont_move'] and not s['in_usecode'] and not s['scripts']:
                    if a.case=='missing-crown' and time.monotonic()-start>=5:break
                    if seen and s['x']==1671 and s['y']==114:break
                time.sleep(.1)
            o['after']=d.state();inventory=d.execute({'cmd':'inspect_inventory'})['objects']
            o['offerings_held']=[(x['shape'],x['frame']) for x in inventory if x['shape'] in (638,640) or (x['shape']==1004 and x['frame']==2)]
            o['order_eyes_held']=sum(x['shape']==209 and x['frame']==20 for x in inventory)
            o['speech_prompts']=sum(s['input_owner']=='speech_acknowledgement' for s in o['samples'])
            if a.case=='missing-crown':
                check(v+' incomplete offerings do not transfer or lock control',all(o['after'][k]==val for k,val in {'map':int(c),'x':2367,'y':32,'z':6,'dont_move':0}.items()))
                remaining=d.execute({'cmd':'find_objects','radius':8,'limit':200})['objects']
                check(v+' incomplete offerings remain in world',all(any(x['shape']==shape for x in remaining) for shape in (638,640)))
            else:
                check(v+' native scripted transfer and control release',all(o['after'][k]==val for k,val in {'map':int(c),'x':1671,'y':114,'z':0,'dont_move':0}.items()))
                check(v+' all three offerings restored',set(map(tuple,o['offerings_held']))=={(638,0),(640,0),(1004,2)})
                check(v+' Eye of Order branch matches fixture',o['order_eyes_held']==int(a.case=='complete'))
                check(v+' native Serpent speech acknowledged',o['speech_prompts']>0)
            d.execute({'cmd':'save','slot':4});d.execute({'cmd':'load','slot':4});restored=d.state()
            check(v+' native save/load preserves arrival and control',all(o['after'][k]==restored[k] for k in ('map','x','y','z','dont_move')))
            d.execute({'cmd':'exit'})
        except Exception as exc:
            failures+=1;o['error']=str(exc);print(v,str(exc),flush=True)
        finally:o['lifecycle']=d.close()
    target=BASE/'fixtures'/a.run;target.mkdir(parents=True,exist_ok=False)
    report['pass']=not failures;(target/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'checks':len(report['checks']),'failures':failures}));return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
