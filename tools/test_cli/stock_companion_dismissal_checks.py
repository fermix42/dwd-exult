"""Original Shamino dismissal/rejoin after natural reunion; synthetic map approach only."""
import argparse
import json
from pathlib import Path
import time
from driver import BASE, Driver


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('run','patch','gamedat','original-gamedat'):
        p.add_argument('--'+key,required=True)
    a=p.parse_args();report={'scope':__doc__,'checks':[],'variants':{}};failures=0
    for variant in ('original','candidate'):
        d=Driver();events=[];snapshots={};candidate=variant=='candidate'
        report['variants'][variant]={'events':events,'snapshots':snapshots}
        def do(cmd,**values):
            r=d.execute({'cmd':cmd,**values});events.append({'cmd':cmd,'values':values,'result':r});return r
        def npc():return do('inspect_npc_registry',offset=2,limit=1)['actors'][0]
        def check(name,passed):
            d.assertions+=1;d.failures+=not passed
            row={'check':variant+' '+name,'pass':bool(passed)};report['checks'].append(row);print(json.dumps(row),flush=True)
            if not passed:raise AssertionError(name)
        def flags():
            first=do('inspect_global_flags',offset=0,limit=256);values=first['values']
            for offset in range(256,first['total'],256):values+=do('inspect_global_flags',offset=offset,limit=256)['values']
            return values
        def converse(action):
            target=next(o for o in do('find_actors',radius=12,limit=100)['objects'] if o.get('npc')==2)
            do('interact_object',ref=target['ref']);deadline=time.monotonic()+45;selected=False
            while time.monotonic()<deadline:
                state=d.state()
                if state['choices_active']:
                    choices=state['choices']
                    labels={c.casefold():c for c in choices}
                    if not selected and action in labels:do('choose',text=labels[action]);selected=True
                    elif selected and 'monitor' in labels:do('choose',text=labels['monitor'])
                    elif selected and 'yes' in labels:do('choose',text=labels['yes'])
                    elif selected and 'bye' in labels:do('choose',text=labels['bye'])
                    else:raise RuntimeError('Unexpected original dialogue choices: '+json.dumps(choices))
                elif state['input_owner']=='acknowledgement':do('continue')
                elif state['input_owner']=='gameplay' and not state['in_usecode'] and not state['dont_move']:
                    if selected:return
                elif state['input_owner']!='gameplay':raise RuntimeError('Unexpected input owner '+state['input_owner'])
                time.sleep(.05)
            raise TimeoutError('Original conversation did not finish '+action)
        try:
            d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(Path(a.gamedat if candidate else a.original_gamedat).resolve()),
                    **({'patch_path':str(Path(a.patch).resolve())} if candidate else {})})
            initial=npc();check('starts with naturally reunited Shamino',initial['in_party']==1 and initial['map']==0 and not initial['position_invalid'])
            do('teleport',map=1 if candidate else 0,x=410,y=2505,z=0,activate_eggs=False)
            stage=npc();snapshots['stage']=stage
            check('native party transfer physically retains Shamino',stage['in_party']==1 and stage['map']==int(candidate) and not stage['position_invalid'])
            before=flags();converse('leave');dismissed=npc();snapshots['dismissed']=dismissed
            after_dismiss=flags()
            check('original dialogue dismisses locally without early relocation',not dismissed['in_party'] and dismissed['schedule']==12 and dismissed['map']==int(candidate) and not dismissed['position_invalid'])
            check('original ground-level dismissal captures its local loiter duty',len(dismissed['duties'])==1 and dismissed['duties'][0]['type']==12
                and abs(dismissed['duties'][0]['x']-dismissed['x'])<=4 and abs(dismissed['duties'][0]['y']-dismissed['y'])<=4)
            do('save',slot=5);do('load',slot=5);loaded=npc();snapshots['loaded']=loaded
            check('native save/load preserves dismissed identity/map and local duty',all(loaded[k]==dismissed[k] for k in ('npc','map','x','y','z','schedule','duties','in_party')))
            converse('join');joined=npc();snapshots['rejoined']=joined
            check('original join dialogue physically restores party on current map',joined['in_party']==1 and joined['map']==int(candidate) and not joined['position_invalid'] and not joined['invisible'])
            after_join=flags()
            report['variants'][variant]['flag_changes']={phase:[{'flag':i,'before':x,'after':y} for i,(x,y) in enumerate(zip(before,values)) if x!=y]
                for phase,values in [('dismiss',after_dismiss),('rejoin',after_join)]}
            do('exit')
        except Exception as exc:
            d.failures+=1;report['variants'][variant]['error']=str(exc);print(variant,str(exc),flush=True)
        finally:
            result=d.close();report['variants'][variant]['result']=result;failures+=d.failures
    if all('flag_changes' in report['variants'][v] for v in ('original','candidate')):
        passed=report['variants']['original']['flag_changes']==report['variants']['candidate']['flag_changes']
        report['checks'].append({'check':'Original dismissal/rejoin quest flag changes match','pass':passed});failures+=not passed
    fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
    (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'failures':failures}),flush=True)
    return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
