"""Execute original and map-qualified geographic predicates in native Usecode."""
import argparse,json,shutil,sys,time
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ['run','base-patch','restoration-source','movement-stage','original-usecode']:p.add_argument('--'+k,required=True)
 a=p.parse_args();rest=Path(a.restoration_source);sys.path.insert(0,str(rest/'tools'))
 from native_usecode import Function,Assembler,read_functions,intrinsic_ids,intrinsic,push,local,pop
 engine=Path(__file__).resolve().parents[2];ids=intrinsic_ids(engine)
 fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False);patch=fixture/'patch';shutil.copytree(a.base_patch,patch)
 fs={f.id:f for f in read_functions((Path(a.movement_stage)/'usecode').read_bytes())}
 original=next(f for f in read_functions(Path(a.original_usecode).read_bytes()) if f.id==0x993)
 oracle=Function(0xb993,original.data,original.args,original.locals,original.externs,original.code,original.extended)
 probes=json.loads((rest/'inventory/owner-directed-classifier-probes.json').read_text())['rows'];cases=[]
 for p in probes:
  for opposite in [False,True]:
   m=1-p['owning_map'] if opposite else p['owning_map'];expected=(8 if p['xy'][1] in [496,512] else -1) if opposite else p['preserve_original_return']
   cases.append({'label':p['id']+('-opposite' if opposite else '-owner'),'xy':p['xy'],'map':m,'expected':expected,'original':p['preserve_original_return'],'opposite':opposite,'x':160+4*len(cases)})
 controls=[(c['x'],160,0,690,0) for c in cases];wrapper_points=[([1392,496],0,21),([384,1920],1,30)]
 groups={0:{0:controls},1:{}}
 for (x,y),m,expected in wrapper_points:
  sc=(y//256)*12+x//256;groups[m].setdefault(sc,[]).append((x+2,y+2,0,692,0))
 for m,archives in groups.items():
  directory=patch if m==0 else patch/'map01'
  for sc,records in archives.items():(directory/f'u7ifix{sc:02x}').write_bytes(ifix(records))
 def arr(values):return b''.join(push(v) for v in reversed(values))+b'\x1e'+len(values).to_bytes(2,'little')
 def call(fid):return b'\xa4'+fid.to_bytes(4,'little')
 def result_key(x,y):
  return pop(2)+arr([x,y,0,0])+push(641)+intrinsic(ids['create_new_object2'],2)+pop(3)+local(2)+local(3)+intrinsic(ids['set_item_quality'],2,False)
 body=Assembler();body.emit(b'\x3e'+intrinsic(ids['get_object_position'],1)+pop(0)+push(1)+b'\x26\0\0'+pop(1))
 for i,c in enumerate(cases):
  body.emit(local(1)+push(c['x'])+b'\x22');body.jump(0x05,'next'+str(i))
  body.emit(arr(c['xy']+[0])+call(0xb993)+result_key(c['x']+2,164))
  body.emit(arr(c['xy']+[0])+push(c['map'])+call(0x993)+result_key(c['x']+1,164)+b'\x25');body.label('next'+str(i))
 body.emit(b'\x25')
 wrapper=b'\x3e'+intrinsic(ids['get_object_position'],1)+pop(0)+call(0x994)+pop(2)
 # Wrapper result is placed at the control itself; native key quality exposes
 # all original signed return codes, including native unknown-1.
 wrapper+=local(0)+push(641)+intrinsic(ids['create_new_object2'],2)+pop(3)+local(2)+local(3)+intrinsic(ids['set_item_quality'],2,False)+b'\x25'
 out=[]
 for fid in range(4096):
  if fid in [0x993,0x994]:out.append(fs[fid].encode())
  else:
   code=body.finish() if fid==690 else wrapper if fid==692 else b'\x25'
   out.append(Function(fid,b'',1 if fid<0x800 else 0,3 if fid in [690,692] else 0,b'',code).encode())
 out.extend(f.encode() for f in fs.values() if f.id>=0xa000);out.append(oracle.encode());(patch/'usecode').write_bytes(b''.join(out))
 driver=Driver();report={'scope':'Native geographic predicate and captured Avatar wrapper checks; not campaign','checks':[],'events':[]}
 def do(**c):
  v=driver.execute(c);report['events'].append({'request':c,'response':v});return v
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 def activate(x,y,shape,m):
  do(cmd='teleport',x=x if shape==690 else x-2,y=y+2 if shape==690 else y-2,z=0,map=m)
  item=next(r for r in do(cmd='find_objects',shape=shape,radius=6,limit=50)['objects'] if r['tile']['x']==x and r['tile']['y']==y)
  do(cmd='interact_object',ref=item['ref']);end=time.monotonic()+10
  while driver.state()['in_usecode']:
   if time.monotonic()>end:raise TimeoutError('classifier fixture did not finish')
   time.sleep(.02)
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  for c in cases:
   activate(c['x'],160,690,0)
   keys=do(cmd='find_objects',shape=641,radius=6,limit=50)['objects'];actual=next(r['quality'] for r in keys if r['tile']['x']==c['x']+1 and r['tile']['y']==164);reference=next(r['quality'] for r in keys if r['tile']['x']==c['x']+2 and r['tile']['y']==164)
   check(c['label']+' retains native code or original geographic fallback',actual==c['expected'] and reference==c['original'])
  for (x,y),m,expected in wrapper_points:
   activate(x+2,y+2,692,m)
   keys=do(cmd='find_objects',shape=641,radius=8,limit=50)['objects'];actual=next(r['quality'] for r in keys if r['tile']['x']==x+2 and r['tile']['y']==y+2)
   check('original994 wrapper captures actual Avatar Map'+str(m),actual==expected)
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
