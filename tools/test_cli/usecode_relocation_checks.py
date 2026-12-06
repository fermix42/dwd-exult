"""Native execution of Usecode relocation/capture mechanisms in a synthetic world."""
import argparse,json,shutil,struct,sys,time
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['run','base-patch','restoration-source','movement-stage']:p.add_argument('--'+k,required=True)
 a=p.parse_args();sys.path.insert(0,str(Path(a.restoration_source)/'tools'))
 from native_usecode import Function,Assembler,descriptors,instructions,intrinsic,intrinsic_ids,local,pop,push,array_set,read_functions
 from convert_movement_component import owner_capture
 engine=Path(__file__).resolve().parents[2];desc=descriptors(engine);ids=intrinsic_ids(engine)
 fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False);patch=fixture/'patch';shutil.copytree(a.base_patch,patch)
 (patch/'u7ifix00').write_bytes(ifix([(160,160,0,690,0),(164,160,0,692,0),(168,160,0,787,5),(172,160,3,693,0),(176,160,3,691,0)]))
 source_npc=20
 code=push(-359)+push(-359)+push(-359)+push(-source_npc)+intrinsic(ids['get_cont_items'],4)+pop(0)+push(1)+b'\x26\0\0'
 capture=len(code);code+=intrinsic(ids['get_object_position'],1)+pop(0)
 code+=local(0)+push(-144);move=len(code);code+=intrinsic(ids['move_object'],2,False)
 code+=local(0)+intrinsic(ids['get_array_size'],1)+b'\x3e'+intrinsic(ids['set_lift'],2,False)+b'\x25'
 original=Function(0xa010,b'',0,1,b'',code)
 changed,proof=original.rewrite(desc,{capture:owner_capture(code[capture:capture+4],1,2,[3],ids),
  move:pop(4)+pop(5)+array_set(5,4,local(3))+local(5)+local(4)+code[move:move+4]},5)
 literal=push(0)+push(160)+push(160)+b'\x1e\x03\0'+push(-144);move2=len(literal);literal+=intrinsic(ids['move_object'],2,False)+b'\x25'
 literal_fn,literal_proof=Function(0xa011,b'',0,0,b'',literal).rewrite(desc,{move2:pop(0)+pop(1)+array_set(1,4,push(1))+local(1)+local(0)+literal[move2:move2+4]},2)
 # False branch jumps over an expanded move. A bad relocation would execute it
 # or land in its operands. The expected actor map remains1.
 asm=Assembler();asm.emit(b'\x14');asm.jump(0x05,'end');branch_move=len(asm.code)
 branch=push(0)+push(197)+push(197)+b'\x1e\x03\0'+push(-144)+intrinsic(ids['move_object'],2,False)
 asm.emit(branch);asm.label('end');asm.emit(b'\x25');branch_code=asm.finish();branch_call=branch_move+len(branch)-4
 branch_fn,branch_proof=Function(0xa012,b'',0,0,b'',branch_code).rewrite(desc,{branch_call:pop(0)+pop(1)+array_set(1,4,push(0))+local(1)+local(0)+branch_code[branch_call:branch_call+4]},2)
 mapping=json.loads((Path(a.movement_stage)/'movement-component.json').read_text())
 lookup=int(next(r['lookup_function'] for r in mapping['sites'] if r['id']=='7E0:2EA'),16)
 lookup_actions={}
 for shape,xyz in [(693,(1679,271,6)),(691,(1431,959,1))]:
  lookup_actions[shape]=b''.join(push(v) for v in reversed(xyz))+b'\x1e\x03\0'+b'\xa4'+lookup.to_bytes(4,'little')+b'\x3e'+intrinsic(ids['set_lift'],2,False)+b'\x25'
 funcs=[]
 for fid in range(4096):
  code=b'\xa4'+{690:0xa010,692:0xa011,787:0xa012}[fid].to_bytes(4,'little')+b'\x25' if fid in [690,692,787] else b'\x25'
  if fid in lookup_actions:code=lookup_actions[fid]
  funcs.append(Function(fid,b'',1 if fid<0x800 else 0,0,b'',code).encode())
 helpers=[f for f in read_functions((Path(a.movement_stage)/'usecode').read_bytes()) if f.id>=0xa000]
 (patch/'usecode').write_bytes(b''.join(funcs)+b''.join(f.encode() for f in helpers+[changed,literal_fn,branch_fn]))
 driver=Driver();report={'scope':'Synthetic native bytecode relocation and contained-owner capture; not campaign','checks':[],'events':[],'proofs':[proof,literal_proof,branch_proof]}
 def do(**c):
  v=driver.execute(c);report['events'].append({'request':c,'response':v});return v
 def npc(i):return do(cmd='inspect_npc_registry',offset=i,limit=1)['actors'][0]
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 def activate(shape,x):
  do(cmd='teleport',x=x,y=162,z=0,map=0)
  item=next(r for r in do(cmd='find_objects',shape=shape,radius=8,limit=20)['objects'] if r['tile']['x']==x and r['tile']['y']==160)
  do(cmd='interact_object',ref=item['ref']);end=time.monotonic()+10
  while driver.state()['in_usecode']:
   if time.monotonic()>end:raise TimeoutError('relocation fixture did not finish')
   time.sleep(.03)
  return do(cmd='inspect_object',ref=item['ref'])['object']
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  source=npc(source_npc);check('source is a native Map01 actor with contained inventory',source['map']==1 and source['inventory_count']>0)
  item=activate(690,160);moved=npc(144)
  check('contained-source paired capture moves original target identity to captured Map01 XYZ',moved['map']==1 and all(moved[k]==source[k] for k in ['x','y','z']))
  check('movement appender leaves original captured XYZ array length3',item['tile']['z']==3)
  activate(692,164);moved=npc(144);check('authored literal appender executes native Map01 movement',moved['map']==1 and moved['x']==160 and moved['y']==160)
  activate(787,168);after=npc(144);check('relocated original false branch skips expanded movement exactly',all(after[k]==moved[k] for k in ['map','x','y','z']))
  item=activate(693,172);check('authored branch-table helper returns Map01 for its original exact XYZ',item['tile']['z']==1)
  item=activate(691,176);check('same authored table helper returns Map00 for its other exact XYZ',item['tile']['z']==0)
  check('native global registry identity remains unique',do(cmd='inspect_npc_registry',offset=0,limit=1)['total']==356)
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
