"""Exercise an original crystal ball using separately disclosed disposable prerequisites."""
import argparse
import json
from pathlib import Path
import time
import hashlib
import shutil
from driver import BASE, Driver


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'patch', 'gamedat', 'original-gamedat'):
        p.add_argument('--'+key, type=Path if key!='run' else str, required=True)
    p.add_argument('--native-viewer', action='store_true')
    p.add_argument('--observe-seconds', type=float, default=0)
    p.add_argument('--require-return', action='store_true')
    p.add_argument('--no-input-probe', action='store_true')
    p.add_argument('--watch-npcs', type=int, nargs='*', default=[])
    p.add_argument('--preload-tile', type=int, nargs=3, metavar=('MAP','X','Y'))
    p.add_argument('--audit-flags', action='store_true')
    p.add_argument('--audit-actors', action='store_true', help='Observe native registry duties before/after scene and save roundtrip')
    p.add_argument('--repeat-after-load', action='store_true')
    p.add_argument('--save-after-return', action='store_true')
    p.add_argument('--menu-interruption', action='store_true')
    p.add_argument('--object-shape', type=int, default=519)
    p.add_argument('--object-x', type=int, default=851)
    p.add_argument('--object-y', type=int, default=2691)
    p.add_argument('--origin-map', type=int, default=0,
                   help='Candidate allocation; original SI uses Map00')
    p.add_argument('--approach-x', type=int, default=853)
    p.add_argument('--approach-y', type=int, default=2693)
    p.add_argument('--approach-z', type=int, default=0)
    p.add_argument('--seek-foreign-target', action='store_true',
                   help='Try up to four additional natural random views on the candidate')
    p.add_argument('--candidate-target-map', type=int,
                   help='Assert approved destination ownership, not just camera/view agreement')
    a = p.parse_args()
    report = {'scope':__doc__, 'checks':[], 'observations':{}}
    failures = 0
    for variant in ('original', 'candidate'):
        d = Driver()
        try:
            options = {'patch_path':str(a.patch.resolve())} if variant=='candidate' else {}
            d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(
                (a.gamedat if variant=='candidate' else a.original_gamedat).resolve()), **options})
            origin_map = a.origin_map if variant=='candidate' else 0
            setup = d.execute({'cmd':'teleport','map':origin_map,'x':a.approach_x,'y':a.approach_y,'z':a.approach_z,'activate_eggs':False})
            objects = d.execute({'cmd':'find_objects','shape':a.object_shape,'radius':8,'limit':30})['objects']
            ball = next(o for o in objects if o['tile']['x']==a.object_x and o['tile']['y']==a.object_y)
            before = d.state()
            party_before=d.execute({'cmd':'inspect_npc_registry','offset':0,'limit':4})['actors']
            report['observations'][variant] = {'setup':setup,'ball':ball,'before':before}
            def flags():
                first=d.execute({'cmd':'inspect_global_flags','offset':0,'limit':256})
                values=first['values']
                for offset in range(256,first['total'],256):
                    values+=d.execute({'cmd':'inspect_global_flags','offset':offset,'limit':256})['values']
                return values
            flag_before=flags() if a.audit_flags else None
            def registry():
                first=d.execute({'cmd':'inspect_npc_registry','offset':0,'limit':128})
                actors=first['actors']
                for offset in range(128,356,128):
                    actors+=d.execute({'cmd':'inspect_npc_registry','offset':offset,'limit':128})['actors']
                return actors
            actors_before=registry() if a.audit_actors else None
            avatar_before=d.execute({'cmd':'inspect_actor','ref':d.execute({'cmd':'inspect_world'})['avatar']}) if a.audit_actors else None
            if a.preload_tile:
                m,x,y=a.preload_tile
                d.execute({'cmd':'inspect_map_tile','map':m,'x':x,'y':y,'load':True})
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
            passed = view['view_map']==view['camera_map'] and (variant!='candidate'
                or a.candidate_target_map is None or view['camera_map']==a.candidate_target_map)
            d.assertions += 1
            d.failures += not passed
            check = {'check':variant+' original crystal-ball view follows actual target map','pass':passed,
                     'avatar_map':state['map'],'camera_map':view['camera_map'],'view_map':view['view_map']}
            report['checks'].append(check)
            print(json.dumps(check),flush=True)
            if a.observe_seconds:
                start = time.monotonic()
                observation = []
                images = []
                next_capture = 0
                click_checked = False
                menu_checked = False
                while time.monotonic()-start < min(a.observe_seconds,180):
                    elapsed = time.monotonic()-start
                    state, current = d.state(), d.execute({'cmd':'view_state'})
                    if a.watch_npcs and (not observation or int(elapsed)//2 > int(observation[-1]['elapsed'])//2):
                        watched=[d.execute({'cmd':'inspect_npc_registry','offset':n,'limit':1})['actors'][0] for n in a.watch_npcs]
                        report['observations'][variant].setdefault('watched_actors',[]).append({'elapsed':round(elapsed,3),'actors':watched})
                    observation.append({'elapsed':round(elapsed,3),'view':current,
                        'state':{k:state[k] for k in ('map','x','y','z','input_owner','dont_move',
                                'in_usecode','scripts','game_time_tick','queue_pause_depth')}})
                    if elapsed >= next_capture:
                        capture = d.execute({'cmd':'screenshot'})
                        file = d.run/capture['file']
                        saved = d.run/f'vision-{len(images):03d}.png'
                        shutil.copyfile(file,saved)
                        images.append({'elapsed':round(elapsed,3),'file':saved.name,
                                       'sha256':hashlib.sha256(saved.read_bytes()).hexdigest(),'view':current})
                        next_capture = elapsed+2
                    if a.require_return and not a.no_input_probe and elapsed>=5 and not click_checked:
                        d.execute({'cmd':'key','key':'right'})
                        click_checked=True
                    if a.menu_interruption and elapsed>=10 and not menu_checked:
                        d.execute({'cmd':'key','key':'escape'})
                        deadline_menu=time.monotonic()+4
                        while time.monotonic()<deadline_menu:
                            menu=d.state()
                            if menu['gumps'] or menu['input_owner']!='gameplay':break
                            time.sleep(.05)
                        else:raise TimeoutError('Native Escape did not open menu')
                        time.sleep(1)
                        menu_after=d.state()
                        report['observations'][variant]['menu_interruption']={
                            'owner':menu['input_owner'],'gumps':[g['type'] for g in menu['gumps']],
                            'clock_advance':menu_after['game_time_tick']-menu['game_time_tick']}
                        d.execute({'cmd':'key','key':'escape'})
                        deadline_menu=time.monotonic()+4
                        while time.monotonic()<deadline_menu:
                            resumed=d.state()
                            if resumed['input_owner']=='gameplay' and not resumed['gumps']:break
                            time.sleep(.05)
                        else:raise TimeoutError('Native Escape did not resume view')
                        resumed_view=d.execute({'cmd':'view_state'})
                        passed=resumed_view['camera_npc']!=0 and resumed_view['view_map']==resumed_view['camera_map']
                        d.assertions+=1;d.failures+=not passed
                        check={'check':variant+' native menu interruption resumes live scene','pass':passed}
                        report['checks'].append(check);print(json.dumps(check),flush=True)
                        menu_checked=True
                    if current['camera_npc']==0 and not state['dont_move']:
                        break
                    time.sleep(.1)
                report['observations'][variant]['experience'] = observation
                report['observations'][variant]['images'] = images
                if a.require_return:
                    passed=current['camera_npc']==0 and current['view_map']==state['map'] and not state['dont_move']
                    d.assertions+=1;d.failures+=not passed
                    check={'check':variant+' native timed scene returns view and control','pass':passed,
                           'elapsed':round(time.monotonic()-start,3)}
                    report['checks'].append(check);print(json.dumps(check),flush=True)
                    first_state=trace[-1]['state']
                    passed=all(all(s['state'][k]==first_state[k] for k in ('map','x','y','z')) for s in observation)
                    d.assertions+=1;d.failures+=not passed
                    check={'check':variant+' Avatar position/map stays fixed throughout visible scene','pass':passed}
                    report['checks'].append(check);print(json.dumps(check),flush=True)
                print(json.dumps({'variant':variant,'observed_seconds':round(time.monotonic()-start,2),
                                  'captures':len(images),'camera_npc':current['camera_npc'],
                                  'input_owner':state['input_owner']}),flush=True)
            if a.audit_flags:
                after=flags()
                report['observations'][variant]['flag_changes']=[{'flag':i,'before':x,'after':y}
                    for i,(x,y) in enumerate(zip(flag_before,after)) if x!=y]
            if a.require_return:
                end_state=d.state()
                party_after=d.execute({'cmd':'inspect_npc_registry','offset':0,'limit':4})['actors']
                report['observations'][variant]['after_state']=end_state
                passed=before['flags']==end_state['flags'] and all(
                    all(x[k]==y[k] for k in ('npc','map','in_party','invisible','position_invalid'))
                    for x,y in zip(party_before,party_after))
                d.assertions+=1;d.failures+=not passed
                check={'check':variant+' Avatar flags and companion membership/maps preserved','pass':passed}
                report['checks'].append(check);print(json.dumps(check),flush=True)
            if a.audit_actors:
                actors_after=registry()
                fields=('npc','map','schedule','in_party','invisible','position_invalid')
                changes=[{'npc':x['npc'],'fields':[k for k in fields if x[k]!=y[k]]} for x,y in zip(actors_before,actors_after) if any(x[k]!=y[k] for k in fields)]
                moved=[x['npc'] for x,y in zip(actors_before,actors_after) if any(x[k]!=y[k] for k in ('x','y','z'))]
                report['observations'][variant]['actor_audit']={'registry_count':len(actors_after),'duty_changes':changes,'physically_moved_npcs':moved,'avatar_action_before':avatar_before['object']['action']}
                passed=len(actors_after)==356 and not changes
                d.assertions+=1;d.failures+=not passed
                report['checks'].append({'check':variant+' scene preserves all356 actor duty/map/membership states','pass':passed})
                d.execute({'cmd':'save','slot':6});d.execute({'cmd':'load','slot':6})
                restored=registry()
                restore_changes=[{'npc':x['npc'],'fields':[k for k in fields if x[k]!=y[k]]} for x,y in zip(actors_after,restored) if any(x[k]!=y[k] for k in fields)]
                report['observations'][variant]['actor_audit']['restore_duty_changes']=restore_changes
                report['observations'][variant]['actor_audit']['restore_position_changes']=[x['npc'] for x,y in zip(actors_after,restored) if any(x[k]!=y[k] for k in ('x','y','z'))]
                passed=len(restored)==356 and not restore_changes
                d.assertions+=1;d.failures+=not passed
                report['checks'].append({'check':variant+' post-scene actor duty/map/membership persists through native save/load','pass':passed})
            if a.save_after_return:
                actor_state=[d.execute({'cmd':'inspect_npc_registry','offset':n,'limit':1})['actors'][0] for n in a.watch_npcs]
                d.execute({'cmd':'save','slot':5});d.execute({'cmd':'load','slot':5})
                loaded=[d.execute({'cmd':'inspect_npc_registry','offset':n,'limit':1})['actors'][0] for n in a.watch_npcs]
                fields=('npc','shape','schedule','in_party','invisible','position_invalid','unused')
                passed=all(all(x[k]==y[k] for k in fields) and (x['position_invalid'] or x['map']==y['map']) for x,y in zip(actor_state,loaded))
                d.assertions+=1;d.failures+=not passed
                report['checks'].append({'check':variant+' post-vision actor placement/duty state persists','pass':passed})
                report['observations'][variant]['post_return_save']={'before':actor_state,'after':loaded}
            if a.seek_foreign_target and variant=='candidate':
                cycles=[]
                for attempt in range(4):
                    objects=d.execute({'cmd':'find_objects','shape':a.object_shape,'radius':8,'limit':30})['objects']
                    ball=next(o for o in objects if o['tile']['x']==a.object_x and o['tile']['y']==a.object_y)
                    position=d.state()
                    d.execute({'cmd':'interact_object','ref':ball['ref']})
                    deadline=time.monotonic()+35;seen=False;remote=None;fixed=True
                    while time.monotonic()<deadline:
                        current=d.execute({'cmd':'view_state'});state=d.state()
                        if current['camera_npc']!=0:
                            seen=True;remote=current
                            fixed &= all(state[k]==position[k] for k in ('map','x','y','z'))
                            if current['view_map']!=current['camera_map']:
                                raise AssertionError('Natural random camera uses wrong viewing map')
                            if a.candidate_target_map is not None and current['camera_map']!=a.candidate_target_map:
                                raise AssertionError('Natural random camera has wrong destination ownership')
                        elif seen and not state['dont_move']:
                            break
                        if state['input_owner']=='acknowledgement':d.execute({'cmd':'continue'})
                        time.sleep(.1)
                    else:raise TimeoutError('Natural random view failed to return')
                    passed=fixed and current['view_map']==current['camera_map']==origin_map
                    d.assertions+=1;d.failures+=not passed
                    check={'check':'Natural random view returns and preserves Avatar position','pass':passed,
                           'attempt':attempt,'remote':remote,'origin_map':origin_map}
                    report['checks'].append(check);cycles.append(check);print(json.dumps(check),flush=True)
                    if remote['camera_map']!=origin_map:break
                report['observations'][variant]['random_foreign_coverage']={
                    'tested':any(c['remote']['camera_map']!=origin_map for c in cycles),'cycles':len(cycles)}
            if a.repeat_after_load and variant=='candidate':
                d.execute({'cmd':'save','slot':7});d.execute({'cmd':'load','slot':7})
                objects=d.execute({'cmd':'find_objects','shape':a.object_shape,'radius':8,'limit':30})['objects']
                ball=next(o for o in objects if o['tile']['x']==a.object_x and o['tile']['y']==a.object_y)
                d.execute({'cmd':'interact_object','ref':ball['ref']})
                deadline=time.monotonic()+60;seen=False;start_repeat=time.monotonic()
                while time.monotonic()<deadline:
                    repeated=d.state();repeat_view=d.execute({'cmd':'view_state'})
                    if repeat_view['camera_npc']!=0:
                        seen=True
                        if repeat_view['view_map']!=repeat_view['camera_map'] or repeated['map']!=origin_map:
                            raise AssertionError('Repeated native view lost target/Avatar map')
                    elif seen and not repeated['dont_move']:
                        break
                    time.sleep(.1)
                else:raise TimeoutError('Repeated native scene failed to return')
                passed=seen and repeat_view['view_map']==repeated['map']==origin_map
                d.assertions+=1;d.failures+=not passed
                check={'check':'Native camera repeat after save/load returns normally','pass':passed,
                       'elapsed':round(time.monotonic()-start_repeat,3)}
                report['checks'].append(check);print(json.dumps(check),flush=True)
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
    if a.audit_flags and all(v in report['observations'] and 'flag_changes' in report['observations'][v]
                             for v in ('original','candidate')):
        passed=report['observations']['original']['flag_changes']==report['observations']['candidate']['flag_changes']
        report['checks'].append({'check':'Original quest flag changes match native candidate','pass':passed})
        failures+=not passed
    if a.menu_interruption and all('menu_interruption' in report['observations'].get(v,{}) for v in ('original','candidate')):
        passed=report['observations']['original']['menu_interruption']==report['observations']['candidate']['menu_interruption']
        report['checks'].append({'check':'Original menu ownership and pause behavior match candidate','pass':passed})
        failures+=not passed
    fixture.mkdir(parents=True,exist_ok=False)
    (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'failures':failures,'errors':report.get('errors')}))
    return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
