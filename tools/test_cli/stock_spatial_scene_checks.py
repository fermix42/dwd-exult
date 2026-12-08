"""Compare original spatial scenes using disclosed disposable prerequisites."""
import sys,time,json,argparse,shutil
from pathlib import Path
from driver import Driver,BASE,EngineRefusal
from stock_fixture_flags import prepare, actionable_anti_sham
from map_loading_checks import ifix

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--cold-metadata',action='store_true');p.add_argument('--patch',type=Path,required=True);p.add_argument('--gamedat',type=Path,required=True);p.add_argument('--original-gamedat',type=Path,required=True);p.add_argument('--restoration-source',type=Path,required=True);p.add_argument('--scene',choices=('cantra','default','reverse','hounds'),default='cantra');a=p.parse_args();report={'scene':a.scene,'variants':{}}
 for v in ('original','candidate'):
  flags={149:1,738:0,42:0,139:0,140:0} if a.scene=='cantra' else ({4:1,557:0,211:0,212:0,213:0,42:0} if a.scene=='hounds' else {4:0,591:0,592:0,42:0})
  src=a.original_gamedat if v=='original' else a.gamedat
  fixture=prepare(src,a.run+'-input-'+v,flags)
  if a.scene=='hounds':actionable_anti_sham(fixture)
  d=Driver();o={'samples':[],'dialogue':[],'checks':[]};report['variants'][v]=o
  def do(cmd,**kw):return d.execute({'cmd':cmd,**kw})
  def check(name,passed):
   d.assertions+=1;d.failures+=not passed;o['checks'].append({'check':name,'pass':bool(passed)});print(v,name,bool(passed),flush=True)
  try:
   options={'patch_path':str(a.patch.resolve())} if v=='candidate' else {}
   if a.scene=='reverse':
    sys.path.insert(0,str(a.restoration_source/'tools'));from native_usecode import Function
    stage=BASE/'fixtures'/(a.run+'-origin-'+v);stage.mkdir(parents=True);patch=stage/'patch'
    if v=='candidate':shutil.copytree(a.patch,patch)
    else:patch.mkdir();(patch/'usecode').write_bytes(Function(0xafff,b'',0,0,b'',b'\x25').encode())
    directory=patch/'map01' if v=='candidate' else patch;directory.mkdir(exist_ok=True)
    (directory/'u7ifix00').write_bytes(ifix([(160,160,0,784,4)]));options={'patch_path':str(patch)}
   d.init({'game':'si','run':a.run+'-'+v,'gamedat_fixture':str(fixture),**options})
   bx,by=(851,2691) if a.scene=='cantra' else ((160,160) if a.scene=='reverse' else ((1365,490) if a.scene=='hounds' else (1464,994)))
   do('teleport',map=int(a.scene=='reverse' and v=='candidate'),x=bx+2,y=by+2,z=0,activate_eggs=False)
   ball=next(x for x in do('find_objects',shape=(784 if a.scene in ('reverse','hounds') else 519),radius=8,limit=30)['objects'] if x['tile']['x']==bx and x['tile']['y']==by)
   o['ball']=ball;o['before']=d.state()
   if a.cold_metadata:
    tx,ty=(200,151) if a.scene=='cantra' else ((2476,110) if a.scene=='hounds' else (2337,374))
    try:
     do('inspect_map_tile',map=(1 if v=='candidate' and a.scene in ('cantra','hounds') else 0),x=tx,y=ty,load=False);cold=False
    except EngineRefusal as ex:
     if 'world_region_not_loaded' not in str(ex):raise
     cold=True;o['cold_refusal']=str(ex)
    check('remote IFIX initially cold without diagnostic preloading',cold)
   do('interact_object',ref=ball['ref']);start=time.monotonic();seen=False;returned=False;physical=[]
   while time.monotonic()-start<180:
    s=d.state();view=do('view_state');watch=do('inspect_npc_registry',offset=(64 if a.scene=='cantra' else 262 if a.scene=='hounds' else 127),limit=(3 if a.scene=='hounds' else 2))['actors'];tile=None
    if view['camera_npc']!=0:
     seen=True
     tx,ty=(200,151) if a.scene=='cantra' else ((2476,110) if a.scene=='hounds' else (2337,374))
     tile=do('inspect_map_tile',map=view['view_map'],x=tx,y=ty,load=False)
     physical+=[x for x in tile['anchored_objects'] if x['shape']==(318 if a.scene=='cantra' else (880 if a.scene=='hounds' else 883))]
    o['samples'].append({'elapsed':round(time.monotonic()-start,3),'state':s,'view':view,'actors':watch,'tile':tile,'scene_actor_tiles':([do('inspect_map_tile',map=w['map'],x=w['x'],y=w['y'],load=False)for w in watch if w['map']>=0 and not w['position_invalid']]if a.scene=='hounds' and view['camera_npc']!=0 else []),'actor_tile':(do('inspect_map_tile',map=watch[0]['map'],x=watch[0]['x'],y=watch[0]['y'],load=False) if view['camera_npc']==64 and watch[0]['map']>=0 and not watch[0]['position_invalid'] else None)})
    if s.get('dialogue_text') and (not o['dialogue'] or o['dialogue'][-1]!=s['dialogue_text']):o['dialogue'].append(s['dialogue_text'])
    if s['input_owner'] in ('acknowledgement','speech_acknowledgement'):do('continue')
    elif s['input_owner']!='gameplay':raise RuntimeError('Unexpected owner '+s['input_owner'])
    if seen and view['camera_npc']==0 and not s['dont_move'] and not s['in_usecode']:
     returned=True;break
    time.sleep(.2)
   o['elapsed']=time.monotonic()-start;o['physical']=physical
   check('remote scene reached',seen);check('scene actor physically shares approved scene map and lift',bool(physical) and all(x.get('map',view['view_map'])==(1 if v=='candidate' and a.scene in ('cantra','hounds') else 0) and x['z']==(6 if a.scene=='cantra' else 0) for x in physical))
   check('original scene returns control without replacement timer',returned)
   during=[x['state']for x in o['samples']if x['view']['camera_npc']!=0]
   check('Avatar XYZ and owning map remain fixed during remote view',bool(during) and all(all(x[k]==during[0][k]for k in ('map','x','y','z'))for x in during))
   if a.scene=='cantra':
    frames={obj['frame'] for x in o['samples'] if x['actor_tile'] for obj in x['actor_tile']['anchored_objects'] if obj['shape']==299}
    o['Cantra_frames']=sorted(frames);check('Cantra physically animates on approved map',len(frames)>1)
   o['after']=d.state();o['view_after']=do('view_state');o['registry_before_save']=[do('inspect_npc_registry',offset=n,limit=1)['actors'][0] for n in (16,37,64,127,128,203,204,205,262,263,264,293)]
   if returned:
    do('save',slot=4);do('load',slot=4);o['loaded']=d.state();o['registry_loaded']=[do('inspect_npc_registry',offset=n,limit=1)['actors'][0] for n in (16,37,64,127,128,203,204,205,262,263,264,293)]
    check('post-scene actor maps XYZ duties persist',all(all(x[k]==y[k]for k in ('npc','map','dead','in_party','shape','duties'))for x,y in zip(o['registry_before_save'],o['registry_loaded'])))
   do('exit')
  except Exception as ex:o['error']=str(ex);d.failures+=1;print(v,'ERROR',str(ex),flush=True)
  finally:o['result']=d.close()
 p=BASE/'fixtures'/a.run;p.mkdir();
 if all('elapsed'in report['variants'].get(v,{})for v in ('original','candidate')):
  orig,changed=(report['variants'][v]for v in ('original','candidate'));report['comparison']={'dialogue_equal':orig['dialogue']==changed['dialogue'],'elapsed_seconds':{v:report['variants'][v]['elapsed']for v in ('original','candidate')},'original_timing_tolerance_pass':abs(orig['elapsed']-changed['elapsed'])<=max(3,orig['elapsed']*.25)}
 (p/'result.json').write_text(json.dumps(report,indent=2))
 
 return int(any(o.get('result',{}).get('failures',1) for o in report['variants'].values()) or not report.get('comparison',{}).get('dialogue_equal',False) or not report.get('comparison',{}).get('original_timing_tolerance_pass',False))

if __name__=='__main__':raise SystemExit(main())
