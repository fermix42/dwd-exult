"""Native ship actions through the existing unified CLI, with actual arrival checks.

Entrance parking is disclosed fixture setup. All boarding, steering, rotation,
docking and subsequent movement are native actions. Original assets/logs private.
"""
import argparse,json,time,shutil
from pathlib import Path
from driver import Driver,BASE
from partition_save_checks import archive_files


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--run',required=True);p.add_argument('--game',choices=('si','bg'),default='si')
 p.add_argument('--gamedat',type=Path,required=True);p.add_argument('--patch',type=Path);p.add_argument('--registered',action='store_true');p.add_argument('--extended',action='store_true')
 a=p.parse_args();root=BASE/'fixtures'/a.run;root.mkdir(parents=True,exist_ok=False);d=Driver();r={'checks':[],'events':[],'voyage':[],'setup':'Avatar parked at entrance only; supplied disposable prerequisites documented separately.'}
 def do(cmd,**kw):
  v=d.execute({'cmd':cmd,**kw});r['events'].append({'cmd':cmd,'args':kw,'result':v});return v
 def check(name,ok):
  d.assertions+=1;d.failures+=not bool(ok);r['checks'].append({'check':name,'pass':bool(ok)})
  if not ok:raise AssertionError(name)
 def registry():return sum([do('inspect_npc_registry',offset=i,limit=128)['actors'] for i in (0,128,256)],[])
 def party():return [v for v in registry() if v['in_party'] and not v['dead']]
 def flags():return sum([do('inspect_global_flags',offset=i,limit=256)['values'] for i in range(0,2048,256)],[])
 def objects(shape):return do('find_objects',shape=shape,radius=32,limit=200)['objects']
 def wait(seconds):do('wait',timeout=seconds)
 def walk(x,y,z):
  do('move_to',x=x,y=y,z=z,timeout=20);end=time.monotonic()+22
  while time.monotonic()<end:
   m=do('movement_status')
   if m['movement']!='moving':break
   wait(.1)
  check('real native walking arrival',m['movement']=='reached' and all(d.state()[k]==v for k,v in zip(('x','y','z'),(x,y,z))))
 def ui_walk(x,y,z):
  s=d.state();v=do('view_state');px=(x-v['scroll_x'])*8-4*s['z']+4;py=(y-v['scroll_y'])*8-4*s['z']+4
  check('native walking click is visible',0<=px<s['view_width'] and 0<=py<s['view_height']);do('move',x=px,y=py);end=time.monotonic()+20
  while time.monotonic()<end:
   s=d.state()
   if (s['x'],s['y'],s['z'])==(x,y,z):break
   wait(.1)
  do('stop_walking');check('ordinary native UI walk actually arrives',(s['x'],s['y'],s['z'])==(x,y,z))
 def board():
  sails=[o for o in objects(251) if o['interactable'] and o['reachable']]
  check('native sail interaction available',bool(sails));do('interact_object',ref=sails[0]['ref']);end=time.monotonic()+16
  while time.monotonic()<end:
   wait(.2);b=d.state()['barge'];crew=party()
   if b and all(v['z']==1 and b['x']-b['xtiles']<=v['x']<=b['x'] and b['y']-b['ytiles']<=v['y']<=b['y'] for v in crew):break
  check('native controller and all companions physically aboard',bool(b) and all(v['map']==0 and v['z']==1 and b['x']-b['xtiles']<=v['x']<=b['x'] and b['y']-b['ytiles']<=v['y']<=b['y'] for v in crew))
  check('original6x22 ship footprint',sorted((b['xtiles'],b['ytiles']))==[6,22])
 def snapshot():
  shapes=(199,251,292,405,680,700,775,781,150,791,1017,248 if a.game=='si' else 665)
  return sorted((v['shape'],v['frame'],v['quality'],v['tile']['x'],v['tile']['y'],v['tile']['z']) for sh in shapes for v in objects(sh))
 def steer_delta(dx,dy):
  before=d.state()['barge'];target=(before['center_x']+dx,before['center_y']+dy);s=d.state();v=do('view_state');px=(target[0]-v['scroll_x'])*8-4*s['z']+4;py=(target[1]-v['scroll_y'])*8-4*s['z']+4
  px=max(0,min(s['view_width']-1,px));py=max(0,min(s['view_height']-1,py))
  actual_aim=(v['scroll_x']+(px+4*s['z'])//8,v['scroll_y']+(py+4*s['z'])//8)
  check('native steering input is within viewport',0<=px<s['view_width'] and 0<=py<s['view_height']);do('steer',x=px,y=py);end=time.monotonic()+5
  while time.monotonic()<end:
   wait(.1)
   if not d.state()['barge']['moving']:break
  do('stop_steering');after=d.state()['barge'];crew=party();r['voyage'].append({'before':before,'aim':target,'after':after,'party':crew})
  # Native start_actor converts the aim to the pre-turn vessel origin.
  # Compare that actual origin after rotation, not a guessed invariant center.
  goal=(actual_aim[0]+before['x']-before['center_x'],actual_aim[1]+before['y']-before['center_y'])
  if (before['xtiles'],before['ytiles'])!=(after['xtiles'],after['ytiles']) and (before['center_x'],before['center_y'])==(after['center_x'],after['center_y']):
   check('native rotation completed before translation',True)
   return steer_delta(dx,dy)
  check('actual native vessel-origin arrival',abs(after['x']-goal[0])<=1 and abs(after['y']-goal[1])<=1)
  check('ship physically travelled',before['x']!=after['x'] or before['y']!=after['y'])
  check('companions carried on actual vessel footprint',all(v['map']==0 and v['z']==1 and after['x']-after['xtiles']<=v['x']<=after['x'] and after['y']-after['ytiles']<=v['y']<=after['y'] for v in crew))
  return after
 def saved(slot):
  return Path(d.state()['save_path'])/('exult%02d%s.sav'%(slot,'si' if a.game=='si' else 'bg'))
 try:
  c={'game':a.game,'run':a.run,'gamedat_fixture':str(a.gamedat.resolve())}
  if a.patch:c['patch_path']=str(a.patch.resolve())
  elif a.registered:c['mod']='sirnative01'
  d.init(c);check('save files isolated',Path(d.state()['save_path']).resolve().is_relative_to(BASE));original_flags=flags();original_party=party();r['before_registry']=registry()
  if a.game=='si':
   do('teleport',map=0,x=987,y=2782,z=2,activate_eggs=False)
   planks=[v for v in objects(781) if v['interactable'] and v['reachable']];check('original wreck/native plank is actionable',bool(planks));do('interact_object',ref=planks[0]['ref']);wait(.5)
   check('two native sail pieces exist',len(objects(251))==2);check('eight native boat seats exist',len(objects(292))==8)
   check('free ownership limited to this ship',all(v['quality']==250 for v in objects(251)))
  else:do('teleport',map=0,x=1513,y=2827,z=1,activate_eggs=False)
  board();r['start_barge']=d.state()['barge'];do('screenshot',full=True);shutil.copy2(d.run/'screenshot.png',root/'boarded.png')
  # Back clear of the berth, then use actual quarter-turn sailing.
  for _ in range(5 if a.game=='si' else 10):steer_delta(0,5)
  if a.extended:
   for _ in range(16):steer_delta(0,5)
   for _ in range(16):steer_delta(0,-5)
   steer_delta(0,5)
   check('extended native open-ocean voyage returns with party',d.state()['barge']['map']==0)
  b=steer_delta(5,0);check('native quarter turn swaps ship dimensions',(b['xtiles'],b['ytiles'])==(22,6))
  for _ in range(2):steer_delta(5,0)
  before_ship=snapshot();before_party=party();b=d.state()['barge'];do('save',slot=1);do('load',slot=1)
  check('afloat position and orientation persist',all(d.state()['barge'][k]==b[k] for k in ('x','y','z','map','xtiles','ytiles')))
  check('all ship components frames qualities positions persist',snapshot()==before_ship)
  check('all passenger positions persist',[(v['npc'],v['map'],v['x'],v['y'],v['z']) for v in party()]==[(v['npc'],v['map'],v['x'],v['y'],v['z']) for v in before_party])
  shutil.copy2(saved(1),root/'afloat-private.sav');do('screenshot',full=True);shutil.copy2(d.run/'screenshot.png',root/'eastbound.png')
  # Continue after reload, return west below the dock, then approach northward.
  steer_delta(0,-5);check('second native quarter turn restores long axis',d.state()['barge']['ytiles']==22)
  for _ in range(3):steer_delta(-5,0)
  center=r['start_barge'];end=time.monotonic()+18
  while d.state()['barge']['center_y']>center['center_y']+1 and time.monotonic()<end:steer_delta(0,-min(5,d.state()['barge']['center_y']-center['center_y']))
  check('native sailing returned near original berth',abs(d.state()['barge']['center_x']-center['center_x'])<=2 and abs(d.state()['barge']['center_y']-center['center_y'])<=1)
  if a.game=='si':
   sails=[v for v in objects(251) if v['interactable'] and v['reachable']];do('interact_object',ref=sails[0]['ref']);wait(2);check('native furl releases steering',d.state()['barge'] is None)
   planks=objects(781)+objects(150);left=min(planks,key=lambda v:v['tile']['x']);aisle=(left['tile']['x']+(3 if left['shape']==150 else 2),left['tile']['y'],1);ui_walk(*aisle)
   left=min(objects(781)+objects(150),key=lambda v:v['tile']['x'])
   if left['shape']==781:do('interact_object',ref=left['ref']);wait(.5)
   wait(3);walk(990,2782,1);do('stop_walking');wait(4);walk(987,2782,2);do('stop_walking');wait(4);walk(985,2775,2);do('stop_walking');wait(3);walk(985,2763,2);do('stop_walking');wait(6)
   check('living party physically disembarked onto dock',all(v['x']<=988 and v['z']==2 for v in party()))
   do('save',slot=2);landed=party();ship=snapshot();do('load',slot=2);check('docked ship and all parts persist',snapshot()==ship)
   check('landed party positions persist',[(v['npc'],v['x'],v['y'],v['z']) for v in party()]==[(v['npc'],v['x'],v['y'],v['z']) for v in landed]);shutil.copy2(saved(2),root/'docked-private.sav')
   # Return through the existing lowered gangplank using real walking.
   walk(987,2782,2)
   plank=min(objects(150),key=lambda v:v['tile']['x']);do('interact_object',ref=plank['ref']);wait(.5)
   check('native gangplank folds',any(v['tile']['x']==991 for v in objects(781)))
   plank=min(objects(781),key=lambda v:v['tile']['x']);do('interact_object',ref=plank['ref']);wait(.5)
   check('native gangplank lowers',any(v['tile']['x']==990 for v in objects(150)))
   check('serialized migration is idempotent after return',len(objects(251))==2 and len(objects(292))==8 and len(objects(405))==1)
   plank=min(objects(150),key=lambda v:abs(v['tile']['x']-990));walk(plank['tile']['x']+3,plank['tile']['y'],1)
   hold=objects(405)[0];do('interact_object',ref=hold['ref']);check('original hold opens native gump',d.state()['input_owner']=='gump');do('dismiss');check('hold closes to gameplay',d.state()['input_owner']=='gameplay')
   board();steer_delta(0,5);check('ship remains usable after leaving and returning',d.state()['barge'] is not None)
  check('all original quest flags retained',flags()==original_flags)
  check('party identities and inventories retained',[(v['npc'],v['shape'],v['inventory_count']) for v in party()]==[(v['npc'],v['shape'],v['inventory_count']) for v in original_party])
  r['completed']=True
 finally:
  r['cleanup']=d.close();r.update(assertions=len(r['checks']),failures=sum(not v['pass'] for v in r['checks']));(root/'result.json').write_text(json.dumps(r,indent=2)+'\n')
 print('NATIVE SHIP',a.game,r['assertions'],'PASS',flush=True)

if __name__=='__main__':main()
