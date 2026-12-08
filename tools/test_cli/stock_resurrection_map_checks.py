"""Native corpse/resurrection callback across map separation, with controlled death/transport."""
import argparse,json,shutil,time,sys
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in('run','patch','gamedat','original-gamedat','restoration-source','engine-source'):p.add_argument('--'+k,required=True)
 a=p.parse_args();sys.path.insert(0,str(Path(a.restoration_source)/'tools'))
 from native_usecode import Assembler,Function,intrinsic_ids,intrinsic,local,pop,array_set,push,read_functions
 ids=intrinsic_ids(Path(a.engine_source));root=BASE/'fixtures'/a.run;root.mkdir(parents=True,exist_ok=False);report={'scope':__doc__,'setup':'Native kill_npc in a disposable party; native corpse-only move is direct transport setup, not campaign progress','checks':[],'cases':[]}
 kill=push(-2)+intrinsic(ids['kill_npc'],1,False)+b'\x25'
 finder=Assembler();finder.emit(push(0)+push(12)+push(-1)+push(-356)+intrinsic(ids['find_nearby'],4)+pop(0)+push(1)+pop(1))
 finder.label('loop');finder.emit(local(1)+local(0)+intrinsic(ids['get_array_size'],1)+b'\x16');finder.jump(0x05,'inspect');finder.jump(0x06,'none')
 finder.label('inspect');finder.emit(local(1)+b'\x26\0\0'+pop(2)+local(2)+intrinsic(ids['get_body_npc'],1)+push(-2)+b'\x22');finder.jump(0x05,'next');finder.emit(local(2)+b'\x2d')
 finder.label('next');finder.emit(local(1)+push(1)+b'\x09'+pop(1));finder.jump(0x06,'loop');finder.label('none');finder.emit(push(0)+b'\x2d')
 bodies=b'\xa4'+(0xafff).to_bytes(4,'little')
 resurrect=push(0)+push(0)+bodies+b'\xa4'+(0x96b).to_bytes(4,'little')+b'\x25'
 carry=bodies+pop(0)+local(0)+intrinsic(ids['get_object_position'],1)+pop(1)+array_set(1,4,push(1))+local(1)+local(0)+intrinsic(ids['move_object'],2,False)+b'\x25'
 for label,origin,target,candidate in [('original-local',0,0,False),('candidate-local',1,1,True),('candidate-carried',0,1,True)]:
  stage=root/label;patch=stage/'patch';stage.mkdir()
  if candidate:shutil.copytree(a.patch,patch)
  else:patch.mkdir()
  fs={f.id:f for f in read_functions((patch/'usecode').read_bytes())}if candidate else {}
  for fid,body,slots in((690,kill,0),(691,resurrect,0),(692,carry,2)):fs[fid]=Function(fid,b'',0,slots,b'',body)
  if 0xafff in fs:raise ValueError('Fixture helper collision')
  fs[0xafff]=Function(0xafff,b'',0,3,b'',finder.finish())
  (patch/'usecode').write_bytes(b''.join(fs[n].encode()for n in sorted(fs)))
  for m in(0,1):
   directory=patch if m==0 else patch/'map01';directory.mkdir(exist_ok=True);(directory/'u7ifix00').write_bytes(ifix([(160,160,0,690,0),(164,160,0,691,0),(168,160,0,692,0)]))
  d=Driver();o={'label':label,'events':[]};report['cases'].append(o)
  def do(cmd,**kw):
   r=d.execute({'cmd':cmd,**kw});o['events'].append({'cmd':cmd,'values':kw,'result':r});return r
  def npc():return do('inspect_npc_registry',offset=2,limit=1)['actors'][0]
  def check(name,ok):
   d.assertions+=1;d.failures+=not ok;r={'check':label+' '+name,'pass':bool(ok)};report['checks'].append(r);print(json.dumps(r),flush=True)
   if not ok:raise AssertionError(name)
  def activate(shape):
   control=next(x for x in do('find_objects',shape=shape,radius=12,limit=30)['objects']if x['tile']['y']==160);return do('interact_object',ref=control['ref'])
  try:
   d.init({'game':'si','run':a.run+'-'+label,'patch_path':str(patch),'gamedat_fixture':a.gamedat if candidate else a.original_gamedat})
   do('teleport',map=origin,x=162,y=162,z=0,activate_eggs=False);before=npc();o['before']=before;activate(690);time.sleep(.8);dead=npc();o['dead']=dead
   check('native death creates a dead canonical party actor',dead['dead']==1 and before['in_party']==1)
   if origin!=target:activate(692);do('teleport',map=target,x=166,y=162,z=0,activate_eggs=False)
   else:do('move_to',x=166,y=162,z=0,timeout=5);time.sleep(.5)
   do('save',slot=4);do('load',slot=4);o['dead_loaded']=npc();check('dead actor persists before resurrection',o['dead_loaded']['dead']==1)
   activate(691);end=time.monotonic()+6
   while time.monotonic()<end:
    state=d.state()
    if state['input_owner'] in ('acknowledgement','speech_acknowledgement'):do('continue')
    elif state['input_owner']!='gameplay':raise RuntimeError('Unexpected resurrection owner '+state['input_owner'])
    alive=npc()
    if not alive['dead']and not state['in_usecode']:break
    time.sleep(.05)
   time.sleep(.7);alive=npc();o['alive']=alive
   check('original96B callback actually revives actor',not alive['dead']and not alive['position_invalid'])
   check('revived actor physically owns corpse destination map',alive['map']==target and not alive['invisible'])
   tile=do('inspect_map_tile',map=target,x=alive['x'],y=alive['y'],load=False);check('native chunk contains the actual revived actor',any(x.get('npc')==2 for x in tile['anchored_objects']))
   check('original callback restores inventory and leaves party rejoin pending',alive['in_party']==0 and alive['inventory_count']==before['inventory_count'])
   do('save',slot=5);do('load',slot=5);after=npc();check('revival identity map party persist',all(after[k]==alive[k]for k in('npc','map','dead','in_party','inventory_count')))
   do('exit')
  except Exception as ex:o['error']=str(ex);d.failures+=1;print(label,str(ex),flush=True)
  finally:o['result']=d.close()
 (root/'result.json').write_text(json.dumps(report,indent=2)+'\n');return int(any(x['result']['failures']for x in report['cases']))

if __name__=='__main__':raise SystemExit(main())
