"""Focused Monitor equipment and SI victory playback checks in the existing CLI.

Inputs are private disposable fixtures. Geographic setup is synthetic; subsequent
movement, equipment, MIDI completion and save/load use normal engine behavior.
The music fixture tests playback, not victory quest/combat progression.
"""
import argparse
import json
from pathlib import Path
import time
from driver import BASE, Driver


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True)
    p.add_argument('--patch',type=Path,required=True)
    p.add_argument('--original-gamedat',type=Path,required=True)
    p.add_argument('--restoration-gamedat',type=Path,required=True)
    p.add_argument('--driver',choices=('OPL3Stereo','OriginalOPL2','FMOpl'),default='OPL3Stereo')
    a=p.parse_args();r={'scope':__doc__,'music_driver':a.driver,'checks':[],'observations':{}};failures=0
    for v in ('original','restoration'):
        d=Driver();o={'music_samples':[]};r['observations'][v]=o
        def check(name,passed):
            nonlocal failures
            c={'check':v+' '+name,'pass':bool(passed)};r['checks'].append(c);d.assertions+=1;d.failures+=not passed;failures+=not passed;print(json.dumps(c),flush=True)
        try:
            args={'game':'si','run':a.run+'-'+v,'audio':True,'music_driver':a.driver,'gamedat_fixture':str((a.original_gamedat if v=='original' else a.restoration_gamedat).resolve())}
            if v=='restoration':args['patch_path']=str(a.patch.resolve())
            d.init(args);d.execute({'cmd':'teleport','map':0,'x':850,'y':2525,'z':0,'activate_eggs':False});time.sleep(1)
            for x,y in ((865,2530),(880,2537)):
                for attempt in range(3):
                    d.execute({'cmd':'move_to','x':x,'y':y,'z':0,'timeout':6});end=time.monotonic()+7
                    while time.monotonic()<end:
                        s=d.state()
                        if s['input_owner']=='acknowledgement':d.execute({'cmd':'continue'})
                        movement=d.execute({'cmd':'movement_status'})
                        if movement['movement']!='moving':break
                        time.sleep(.1)
                    o.setdefault('moves',[]).append(movement)
                    if movement['movement']=='reached':break
                    if movement['movement']!='interrupted':raise RuntimeError('Bounded movement failed: '+str(movement))
                if movement['movement']!='reached':raise RuntimeError('Movement remained interrupted after bounded retries')
                s=d.state()
                if (x,y)==(865,2530):
                    actors=d.execute({'cmd':'find_actors','radius':32,'limit':100})['objects']
                    guards=[x for x in actors if x['shape']==228 and x['tile']['z']==12]
                    o['guard_count']=len(guards)
                    check('tower guard is present and has a weapon',bool(guards) and any(x['weapon_shape']>=0 for x in guards))
                    check('tower guard retains unreadied inventory',bool(guards) and any(x['unreadied_inventory_count']>0 for x in guards))
            check('walk reaches Monitor approach',(s['x'],s['y'],s['z'])==(880,2537,0))
            check('weather is clear',s['weather']==0)
            started=d.execute({'cmd':'test_music','logical_track':15});check('victory uses native SI track6',started['music_track']==6)
            start=time.monotonic();seen=False;natural_end=False
            while time.monotonic()-start<20:
                s=d.state();sample={'elapsed':round(time.monotonic()-start,3),'track':s['music_track'],'requested':s['music_requested_track'],'playing':s['music_playing']};o['music_samples'].append(sample)
                seen |= bool(s['music_playing'] and s['music_track']==6)
                if seen and not s['music_playing'] and s['music_track']==-1:
                    natural_end=s['music_requested_track']==6;break
                time.sleep(.1)
            active=[s['elapsed'] for s in o['music_samples'] if s['playing'] and s['track']==6]
            o['last_playing_seconds']=max(active) if active else 0
            check('victory survives background ticks for at least4 seconds',bool(active) and max(active)>=4)
            o['natural_end_state_observed']=natural_end
            d.execute({'cmd':'save','slot':4});d.execute({'cmd':'load','slot':4});time.sleep(.5)
            time.sleep(.5)
            loaded=d.execute({'cmd':'find_actors','radius':32,'limit':100})['objects'];loaded_guards=[x for x in loaded if x['shape']==228 and x['tile']['z']==12]
            check('guard and retained unreadied items persist after save/load',bool(loaded_guards) and any(x['unreadied_inventory_count']>0 for x in loaded_guards))
            d.execute({'cmd':'exit'})
        except Exception as exc:
            failures+=1;d.failures+=1;o['error']=str(exc);print(v,str(exc),flush=True)
        finally:
            o['lifecycle']=d.close()
            lifecycle_ok=o['lifecycle']['exit_code']==0 and o['lifecycle'].get('shutdown',{}).get('cleanup_complete') and o['lifecycle']['termination']=='normal'
            c={'check':v+' normal engine cleanup','pass':bool(lifecycle_ok)};r['checks'].append(c);failures+=not lifecycle_ok;print(json.dumps(c),flush=True)
        events=[]
        for line in (d.run/'engine.log').read_text(errors='replace').splitlines():
            if line.startswith('@OBS '):events.append(json.loads(line[5:]))
        stops=[e for e in events if e['event']=='music_stop' and e['requested']==6]
        o['victory_stop_events']=stops
        natural_end=o.get('natural_end_state_observed',False) or any(e['active']==-1 for e in stops)
        premature=any(e['active']==6 for e in stops)
        c={'check':v+' MIDI sequence completes without active-track stop','pass':natural_end and not premature};r['checks'].append(c);failures+=not c['pass'];print(json.dumps(c),flush=True)
        o['nonparty_spills']=[e for e in events if e['event']=='weapon_swap_drop' and e['npc']==-1]
        c={'check':v+' no dynamic NPC weapon-swap inventory spills','pass':not o['nonparty_spills']};r['checks'].append(c);failures+=not c['pass'];print(json.dumps(c),flush=True)
    out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False);r['pass']=not failures;(out/'result.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({'pass':r['pass'],'checks':len(r['checks']),'failures':failures}));return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
