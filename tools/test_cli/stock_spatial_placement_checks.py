"""Exercise native placement emitters with disposable controls, not quest progress."""
import argparse,json,shutil,sys,time
from collections import defaultdict
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('run','patch','restoration_source','engine_source','original_usecode'):p.add_argument('--'+k.replace('_','-'),required=True)
 a=p.parse_args();sys.path.insert(0,str(Path(a.restoration_source)/'tools'))
 from native_usecode import Function,read_functions,descriptors,instructions,intrinsic,intrinsic_ids,local,pop,push
 from convert_movement_component import owner_capture
 from usecode_spatial_placements import provenance,apply
 engine=Path(a.engine_source);ids=intrinsic_ids(engine);desc=descriptors(engine)
 original={f.id:f for f in read_functions(Path(a.original_usecode).read_bytes())};ops={fid:{o:(p,d)for o,p,d in instructions(f.code,desc)}for fid,f in original.items()}
 observations,_=provenance(original,ops,engine);patches=defaultdict(dict);captures=defaultdict(set);prefix={};allocated=defaultdict(int)
 def slot(fid):
  v=original[fid].args+original[fid].locals+allocated[fid];allocated[fid]+=1;return v
 apply(observations,original,ops,ids,patches,captures,prefix,slot)
 fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False);patch=fixture/'patch';shutil.copytree(a.patch,patch)
 compiled={f.id:f for f in read_functions((patch/'usecode').read_bytes())}
 # The only running campaign functions are the actual native constructor helper.
 actions={};cases=[('authored-create','207:0BE',0,1,'create',None,(200,151,6)),
 ('captured-create','6D9:22F',0,1,'create',16,None),
 ('captured-placement','422:31D',0,1,'place',16,None),
 ('click-context','7E9:107',0,0,'place',None,(204,151,0)),
 ('two-coordinate-placement','780:1D7',0,1,'place',None,(205,151)),
 ('forwarded-constructor','2E4:19A',1,0,'forward',None,(2178,1876,0))]
 for i,(label,sid,origin,target,kind,npc,xyz) in enumerate(cases):
  fid,off=(int(v,16)for v in sid.split(':'));shape=690+i;body=prefix.get(fid,b'');scratch=original[fid].args+original[fid].locals+allocated[fid]+4
  if npc is not None:
   map_slots=set().union(*(v for (cf,co),v in captures.items()if cf==fid))
   body+=push(-npc)+owner_capture(intrinsic(ids['get_object_position'],1),scratch+1,scratch+2,sorted(map_slots),ids)+pop(scratch)
   pos=local(scratch)
  else:pos=b''.join(push(v)for v in reversed(xyz))+b'\x1e'+len(xyz).to_bytes(2,'little')
  if kind=='create':body+=pos+push(381)+patches[fid][off]+pop(scratch+3)
  elif kind=='place':body+=push(381)+intrinsic(ids['create_new_object'],1)+pop(scratch+3)+pos+patches[fid][off]+pop(scratch+3)
  else:body+=pos+push(0)+push(0)+push(0)+push(381)+patches[fid][off]+pop(scratch+3)
  body+=b'\x25';actions[shape]=Function(shape,b'',0,scratch+4,original[fid].externs,body)
 for m in(0,1):
  directory=patch if m==0 else patch/'map01';directory.mkdir(exist_ok=True)
  (directory/'u7ifix00').write_bytes(ifix([(160+i*4,160,0,690+i,0)for i,c in enumerate(cases)if c[2]==m]))
 payload=[]
 for fid in range(4096):payload.append(actions.get(fid,compiled[0x9ab]if fid==0x9ab else Function(fid,b'',0,0,b'',b'\x25')).encode())
 payload.append(compiled[0xa101].encode());(patch/'usecode').write_bytes(b''.join(payload))
 d=Driver();report={'scope':__doc__,'checks':[],'cases':[],'campaign_overrides':'no-op except original9AB; synthetic placement controls','events':[]}
 def do(cmd,**kw):
  r=d.execute({'cmd':cmd,**kw});report['events'].append({'cmd':cmd,'values':kw,'result':r});return r
 def check(name,ok):
  d.assertions+=1;d.failures+=not ok;report['checks'].append({'check':name,'pass':bool(ok)});print(json.dumps(report['checks'][-1]),flush=True)
  if not ok:raise AssertionError(name)
 try:
  d.init({'game':'si','run':a.run,'patch_path':str(patch)})
  for i,(label,sid,origin,target,kind,npc,xyz) in enumerate(cases):
   do('teleport',map=origin,x=160+i*4,y=162,z=0,activate_eggs=False)
   point=do('inspect_npc_registry',offset=npc,limit=1)['actors'][0] if npc else dict(zip(('x','y','z'),list(xyz)+([0]if len(xyz)==2 else [])))
   x,y,z=(point[k]for k in('x','y','z'))
   # Preload observation only; no Avatar/camera change or fabricated placement.
   before=do('inspect_map_tile',map=target,x=x,y=y,load=True);old=sum(o['shape']==381 for o in before['anchored_objects'])
   opposite=do('inspect_map_tile',map=1-target,x=x,y=y,load=True)
   control=next(o for o in do('find_objects',shape=690+i,radius=8,limit=30)['objects']if o['tile']['x']==160+i*4 and o['tile']['y']==160)
   do('interact_object',ref=control['ref']);time.sleep(.15)
   after=do('inspect_map_tile',map=target,x=x,y=y,load=False);objects=[o for o in after['anchored_objects']if o['shape']==381]
   check(label+' actual object on intended map with unchanged XYZ',len(objects)==old+1 and all(o['z']==z and o['map']==target for o in objects))
   other=do('inspect_map_tile',map=1-target,x=x,y=y,load=False)
   check(label+' does not create an equal-XYZ opposite-map duplicate',other['anchored_objects']==opposite['anchored_objects'])
   state=d.state();check(label+' retains Avatar owning map and releases input',state['map']==origin and state['input_owner']=='gameplay'and not state['dont_move'])
   do('save',slot=3);do('load',slot=3);restored=do('inspect_map_tile',map=target,x=x,y=y,load=True)
   check(label+' persists through native save/load',sum(o['shape']==381 for o in restored['anchored_objects'])==len(objects))
   report['cases'].append({'site':sid,'kind':label,'before':before,'after':after,'restored':restored})
  do('exit')
 except Exception as ex:report['error']=str(ex);d.failures+=1;print('ERROR',str(ex),flush=True)
 finally:report['result']=d.close();(fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
 return int(bool(d.failures))

if __name__=='__main__':raise SystemExit(main())
