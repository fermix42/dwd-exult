"""Compare original and converted companion reunion through real opening/walking.

No checkpoint, teleport, inventory fabrication, flag or party mutation is used.
"""
import argparse
import json
from pathlib import Path
import time
import traceback

from driver import BASE, Driver


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True)
    parser.add_argument('--variant',choices=['original','candidate'],required=True)
    parser.add_argument('--patch',type=Path)
    parser.add_argument('--mod',default='')
    args=parser.parse_args()
    driver=Driver();report={'scope':__doc__,'variant':args.variant,'checks':[],'events':[],'snapshots':{}}

    def do(cmd,**values):
        result=driver.execute({'cmd':cmd,**values})
        report['events'].append({'command':{'cmd':cmd,**values},'response':result})
        return result

    def check(name,ok):
        driver.assertions+=1;driver.failures+=not ok
        row={'check':name,'pass':bool(ok)};report['checks'].append(row);print(json.dumps(row),flush=True)
        if not ok:raise AssertionError(name)

    def actors():return do('inspect_npc_registry',offset=0,limit=4)['actors']

    def input_step(state):
        if state['choices_active']:
            choices=state['choices']
            if 'join' in choices:do('choose',text='join')
            elif 'bye' in choices:do('choose',text='bye')
            else:do('choose',index=0)
        elif state['input_owner']=='acknowledgement':do('continue')
        elif state['input_owner']=='modal' and any('Slider_gump' in g['type'] for g in state['gumps']):
            # Accepted quiz helper already selects its correct numeric default.
            # Confirm through the current native modal; no quiz/flag override.
            controls=do('controls')['controls']
            confirm=next(c for c in controls if c['available'] and (c['action']=='confirm'
                or (c['checkmark'] and c['action']=='close')))
            do('activate_control',id=confirm['id'])
        else:raise RuntimeError('Unsupported native input owner: '+state['input_owner'])

    def idle(timeout=120):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            state=driver.state()
            if state['input_owner']!='gameplay':input_step(state)
            elif not state['in_usecode'] and not state['dont_move'] and not state['moving']:
                return state
            time.sleep(.05)
        raise TimeoutError('Native control did not return')

    def walk(x,y,z=0,scene_arrival=None):
        state=idle();route=do('path_query',x=x,y=y,z=z)
        if not route['found'] and not scene_arrival:
            requested=[x,y,z]
            for dx,dy in [(4,0),(8,0),(12,0),(-4,0),(-8,0),(0,-4),(4,-4),(8,-4),(0,4)]:
                nx,ny=requested[0]+dx,requested[1]+dy
                if max(abs(nx-state['x']),abs(ny-state['y']))>32:continue
                candidate=do('path_query',x=nx,y=ny,z=z)
                if candidate['found']:
                    x,y=nx,ny;route=candidate
                    report.setdefault('native_route_adjustments',[]).append({'requested':requested,'walked':[x,y,z]})
                    break
        if not route['found']:raise RuntimeError('Native route unavailable '+str((x,y,z))+': '+json.dumps(route))
        do('move_to',x=x,y=y,z=z)
        end=time.monotonic()+180
        while time.monotonic()<end:
            state=driver.state()
            if state['input_owner']!='gameplay':input_step(state)
            elif not state['dont_move'] and not state['in_usecode']:
                if scene_arrival and state['map']==0 and 560<=state['x']<=640 and 2496<=state['y']<=2540:return state
                if abs(state['x']-x)<=1 and abs(state['y']-y)<=1 and not state['moving']:return state
                status=do('movement_status')
                if not state['moving'] or status['movement'] in ['blocked','cancelled','timed_out']:
                    # A native scene may cancel walking. Resume only through
                    # another real route after that scene returns control.
                    idle();do('move_to',x=x,y=y,z=z)
            time.sleep(.08)
        raise TimeoutError('Native walking arrival '+str((x,y,z)))

    try:
        options={'mod':args.mod} if args.mod else {'patch_path':str(args.patch.resolve())} if args.patch else {}
        do('init',game='si',run=args.run,**options)
        report['snapshots']['initial']=actors()
        initial_map=0 if args.variant=='original' else 1
        check('All original initial companions share the opening stage map',all(a['map']==initial_map for a in report['snapshots']['initial']))
        idle(100)
        walk(410,2505);walk(416,2527,scene_arrival=[592,2527,0])
        end=time.monotonic()+100
        while time.monotonic()<end:
            state=driver.state()
            if state['input_owner']!='gameplay':input_step(state)
            elif not state['in_usecode'] and not state['dont_move'] and state['map']==0 and state['x']>=560:break
            time.sleep(.1)
        else:raise TimeoutError('Original storm and genuine-shore arrival')
        report['snapshots']['after_storm']=actors()
        a=report['snapshots']['after_storm']
        check('Natural storm reaches genuine Map00 shoreline',state['map']==0 and 560<=state['x']<=640 and 2496<=state['y']<=2540)
        check('Original storm removes Dupre without placing him at a fake landing',a[1]['position_invalid']==1 and a[1]['map']==-1 and not a[1]['in_party'] and a[1]['schedule']==15)
        duty=a[2]['duties'][0]
        check('Shamino storm duty targets the genuine Map00 reunion location',
              [duty['x'],duty['y'],duty['z']]==[607,2611,0] and duty['map'] in [-1,0]
              and (a[2]['map']==0 or (a[2]['schedule']==32 and a[2]['pending_schedule_map']==0)))
        check('Iolo storm placement and authored duty belong on Map00',a[3]['map']==0 and [a[3]['x'],a[3]['y'],a[3]['z']]==[1064,2503,0] and a[3]['duties'][0]['map'] in [-1,0])
        # Same original southbound route, including the original wizard scene
        # and bear-skeleton/bow area. All movement uses normal native pathfinding.
        for x,y in [(592,2548),(590,2570),(590,2590),(607,2611),(628,2630),(644,2650),(644,2670),(644,2678)]:
            walk(x,y)
            report['snapshots'][f'walk_{x}_{y}']=actors()
        end=time.monotonic()+35;interacted=False
        while time.monotonic()<end:
            state=driver.state();a=actors();shamino=a[2]
            if state['input_owner']!='gameplay':input_step(state)
            elif shamino['in_party'] and shamino['map']==state['map'] and max(abs(shamino['x']-state['x']),abs(shamino['y']-state['y']))<=8:break
            elif not state['in_usecode'] and not state['dont_move']:
                nearby=do('find_actors',radius=12,limit=100)['objects']
                visible=next((o for o in nearby if o.get('npc')==2 and o.get('interactable')),None)
                if visible and not interacted:
                    do('interact_object',ref=visible['ref']);interacted=True
            time.sleep(.12)
        else:raise TimeoutError('Physical original Shamino reunion/party invitation')
        idle();a=actors();shamino=a[2];state=driver.state();report['snapshots']['reunited']=a
        check('Shamino physically reunites through original dialogue and party logic',shamino['in_party']==1 and shamino['map']==state['map']==0 and not shamino['invisible'] and not shamino['position_invalid'] and max(abs(shamino['x']-state['x']),abs(shamino['y']-state['y']))<=8)
        walk(644,2678)
        a=actors();report['snapshots']['bear_skeleton_bow_area']=a
        check('Shamino remains physically present at owner-reported bow area',a[2]['map']==a[0]['map']==0 and a[2]['in_party'] and max(abs(a[2]['x']-a[0]['x']),abs(a[2]['y']-a[0]['y']))<=12)
        do('save',slot=0);do('load',slot=0);a=actors();report['snapshots']['reloaded']=a
        check('Reunion party/map/visibility persist through native save load',a[2]['in_party']==1 and a[2]['map']==0 and not a[2]['invisible'] and not a[2]['position_invalid'])
        do('exit')
    except Exception:
        driver.failures+=1;report['error']=traceback.format_exc();print(report['error'],flush=True)
    finally:
        report['result']=driver.close()
        fixture=BASE/'fixtures'/args.run;fixture.mkdir(parents=True,exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(driver.failures))


if __name__=='__main__':raise SystemExit(main())
