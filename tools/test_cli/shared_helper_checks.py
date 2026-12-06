"""Native execution of original shared helper and persisted return-map storage."""
import argparse,json,shutil,struct,sys,time
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['run','base-patch','restoration-source','movement-stage']:p.add_argument('--'+k,required=True)
 p.add_argument('--native-schedules',action='store_true')
 a=p.parse_args();sys.path.insert(0,str(Path(a.restoration_source)/'tools'))
 from native_usecode import Function,read_functions,intrinsic_ids,intrinsic,push,local,pop,array_set
 engine=Path(__file__).resolve().parents[2];ids=intrinsic_ids(engine)
 fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False);patch=fixture/'patch';shutil.copytree(a.base_patch,patch)
 controls=[(160,160,0,690,0),(164,160,0,692,0),(168,160,0,691,0),(172,160,0,693,0),(176,160,0,787,5),(180,160,0,694,0)]
 for directory in [patch,patch/'map01']:(directory/'u7ifix00').write_bytes(ifix(controls))
 fs={f.id:f for f in read_functions((Path(a.movement_stage)/'usecode').read_bytes())}
 store=int(json.loads((Path(a.movement_stage)/'movement-component.json').read_text())['shared_helper_closure']['saved_return_storage_function'],16)
 call=lambda f:b'\xa4'+f.to_bytes(4,'little')
 def shared(x,y,m):return push(15)+push(y)+push(x)+push(-144)+push(m)+call(0x9ac)+b'\x25'
 actions={690:shared(160,160,1),692:shared(-1,0,-1),691:shared(160,160,0),693:shared(-1,0,-1),
  787:push(-356)+intrinsic(ids['get_map_num'],1)+call(store)+b'\x25',
  694:push(0)+push(160)+push(197)+b'\x1e\x03\0'+pop(1)+array_set(1,4,push(-1)+call(store))+local(1)+push(-144)+intrinsic(ids['move_object'],2,False)+b'\x25'}
 out=[]
 for fid in range(4096):
  if fid==0x9ac:out.append(fs[fid].encode())
  else:out.append(Function(fid,b'',1 if fid<0x800 else 0,1 if fid==694 else 0,b'',actions.get(fid,b'\x25')).encode())
 out.extend(f.encode() for f in fs.values() if f.id>=0xa000);(patch/'usecode').write_bytes(b''.join(out))
 driver=Driver();report={'scope':'Original9AC helper and synthetic return-map storage; not campaign qualification','checks':[],'events':[]}
 def do(**c):
  v=driver.execute(c);report['events'].append({'request':c,'response':v});return v
 def npc():return do(cmd='inspect_npc_registry',offset=144,limit=1)['actors'][0]
 def duty_map(actor,expected):return actor['duties'][0]['map']==(-1 if a.native_schedules else expected)
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 def activate(shape,x,m=0):
  do(cmd='teleport',x=x,y=162,z=0,map=m)
  item=next(r for r in do(cmd='find_objects',shape=shape,radius=8,limit=20)['objects'] if r['tile']['x']==x and r['tile']['y']==160)
  do(cmd='interact_object',ref=item['ref']);end=time.monotonic()+10
  while driver.state()['in_usecode']:
   if time.monotonic()>end:raise TimeoutError('shared helper did not finish')
   time.sleep(.03)
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  activate(690,160);r=npc();check('original9AC positive arm actually moves and schedules on Map01',r['map']==1 and r['x']==160 and r['y']==160 and duty_map(r,1))
  before=r;activate(692,164);r=npc();check('original9AC negative-X arm retains live Map01 position and duty map',all(r[k]==before[k] for k in ['map','x','y','z']) and duty_map(r,1))
  activate(691,168);r=npc();check('original9AC positive arm crosses back at identicalXYZ to Map00',r['map']==0 and r['x']==160 and r['y']==160 and duty_map(r,0))
  before=r;activate(693,172);r=npc();check('original9AC negative-X capture preserves Map00 rather than passed sentinel',all(r[k]==before[k] for k in ['map','x','y','z']) and duty_map(r,0))
  activate(787,176,0);do(cmd='save',slot=2);activate(787,176,1);do(cmd='load',slot=2)
  activate(690,160,1);check('return fixture target moved to opposite map through original helper',npc()['map']==1)
  activate(694,180,1);r=npc();check('saved Map00 capture restores over changed Map01 state and returns target from Map01 independently of Avatar',r['map']==0 and r['x']==197 and r['y']==160 and driver.state()['map']==1)
  activate(787,176,1);do(cmd='save',slot=3);activate(787,176,0);do(cmd='load',slot=3)
  activate(691,168,0);check('reverse return fixture target now on Map00 through original helper',npc()['map']==0)
  activate(694,180,0);r=npc();check('saved Map01 capture restores over changed Map00 state and returns target from Map00 independently of Avatar',r['map']==1 and r['x']==197 and r['y']==160 and driver.state()['map']==0)
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
