"""Authored camera intrinsics exercised by native item activation and text input."""
import argparse,json,shutil,struct,time,hashlib,subprocess
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['run','base-patch']:p.add_argument('--'+key,required=True)
 a=p.parse_args();fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
 patch=fixture/'patch';shutil.copytree(a.base_patch,patch)
 (patch/'u7ifix00').write_bytes(ifix([(160,160,0,690,0),(164,160,0,692,0),(168,160,0,787,5)]))
 target=json.loads((Path(a.base_patch).parent/'result.json').read_text())['initial'][100]
 equal_x,equal_y=target['x'],target['y']
 sc=(equal_y//256)*12+equal_x//256
 (patch/f'u7ifix{sc:02x}').write_bytes(ifix([(equal_x+2,equal_y,0,690,0)]))
 push=lambda n:b'\x1f'+struct.pack('<h',n)
 call=lambda n:b'\x39'+struct.pack('<HB',n,1)
 pause=b'\x1c\0\0\x33'
 actions={690:push(-100)+call(0xae),692:push(-100)+call(0xcf),787:push(1)+push(0)+push(160)+push(160)+b'\x1e\x04\0'+call(0xb0)}
 functions=[]
 for i in range(4096):
  text=b'*\0' if i in actions else b''
  code=actions[i]+pause+push(-356)+call(0xae)+b'\x25' if i in actions else b'\x25'
  body=struct.pack('<H',len(text))+text+struct.pack('<HHH',0,0,0)+code
  functions.append(struct.pack('<HH',i,len(body))+body)
 (patch/'usecode').write_bytes(b''.join(functions))
 driver=Driver();source=Path(__file__).resolve().parents[2]
 report={'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip(),'scope':'Authored synthetic camera Usecode, not original campaign','checks':[],'events':[]}
 def do(**command):
  response=driver.execute(command);report['events'].append({'request':command,'response':response});return response
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  for shape,x in [(690,160),(692,164),(787,168)]:
   do(cmd='teleport',x=x,y=162,z=0,map=0);before=driver.state()
   objects=do(cmd='find_objects',shape=shape,radius=8,limit=20)['objects'];item=next(r for r in objects if r['tile']['x']==x and r['tile']['y']==160)
   do(cmd='interact_object',ref=item['ref'])
   end=time.monotonic()+10
   while not driver.state()['input']:
    if time.monotonic()>end:raise TimeoutError('authored camera pause not reached')
    time.sleep(.03)
   view=do(cmd='view_state');av=do(cmd='inspect_npc_registry',offset=0,limit=1)['actors'][0]
   check(str(shape)+' authored intrinsic selects actual target Map01',view['view_map']==1)
   check(str(shape)+' remote view preserves actual Avatar Map00 XYZ',av['map']==0 and all(av[k]==before[k] for k in ['x','y','z']))
   if shape==690:check('set_camera follows target actor on Map01',view['camera_npc']==100 and view['camera_map']==1)
   do(cmd='screenshot');shutil.copyfile(driver.run/'screenshot.png',fixture/(str(shape)+'-remote.png'))
   while driver.state()['input']:do(cmd='continue')
   end=time.monotonic()+10
   while driver.state()['in_usecode']:
    if time.monotonic()>end:raise TimeoutError('authored camera return not reached')
    time.sleep(.03)
   view=do(cmd='view_state')
   check(str(shape)+' authored return restores live Avatar map and camera',view['view_map']==view['avatar_map']==0 and view['camera_npc']==0)
  do(cmd='teleport',x=equal_x,y=equal_y,z=target['z'],map=0)
  objects=do(cmd='find_objects',shape=690,radius=8,limit=20)['objects'];item=next(r for r in objects if r['tile']['x']==equal_x+2 and r['tile']['y']==equal_y)
  do(cmd='interact_object',ref=item['ref'])
  end=time.monotonic()+10
  while not driver.state()['input']:
   if time.monotonic()>end:raise TimeoutError('equalXY camera pause not reached')
   time.sleep(.03)
  view=do(cmd='view_state');av=do(cmd='inspect_npc_registry',offset=0,limit=1)['actors'][0]
  check('equalXYZ remote actor uses Map01 while Avatar remains Map00',view['view_map']==1 and view['camera_npc']==100 and av['map']==0 and av['x']==equal_x and av['y']==equal_y)
  while driver.state()['input']:do(cmd='continue')
  view=do(cmd='view_state');check('equalXYZ return selects Avatar map despite identical chunk coordinates',view['view_map']==view['avatar_map']==0 and view['camera_npc']==0)
  do(cmd='save',slot=2);do(cmd='load',slot=2);view=do(cmd='view_state')
  check('native load restores Avatar camera and owning map',view['view_map']==view['avatar_map']==view['camera_map']==0 and view['camera_npc']==0)
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
