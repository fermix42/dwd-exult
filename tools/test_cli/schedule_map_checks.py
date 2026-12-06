"""Native authored schedule maps, reversion, arrival and save preflight checks."""
import argparse,copy,json,shutil,struct,subprocess,time
from pathlib import Path
from driver import BASE,EXE,Driver,EngineRefusal,child_environment
from map_loading_checks import ifix
from partition_save_checks import archive_files,encode,tree

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['run','base-patch','metadata']:p.add_argument('--'+key,required=True)
 a=p.parse_args();fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
 patch=fixture/'patch';shutil.copytree(a.base_patch,patch);shutil.copyfile(Path(a.metadata)/'sirsch.map',patch/'sirsch.map')
 marker=json.loads((patch/'sirpart.dat').read_bytes());marker['usecode_abi']=2
 marker_bytes=(json.dumps(marker,sort_keys=True,separators=(',',':'))+'\n').encode()
 files=archive_files((patch/'initgame.dat').read_bytes());files['sirpart.dat']=marker_bytes
 (patch/'sirpart.dat').write_bytes(marker_bytes);(patch/'initgame.dat').write_bytes(encode(files,'flex'))
 (patch/'u7ifix00').write_bytes(ifix([(160,160,0,690,0),(164,160,0,691,0),(168,160,0,692,0),(172,160,0,787,5),(176,160,0,693,0)]))
 def value(v):
  if isinstance(v,list):return b''.join(value(x) for x in reversed(v))+b'\x1e'+struct.pack('<H',len(v))
  return b'\x1f'+struct.pack('<h',v)
 def call(n,args):return b''.join(value(v) for v in reversed(args))+b'\x39'+struct.pack('<HB',n,len(args))
 replacement=[-144,[1,3,6],[15,15,15],[160,160,160,160,160,160],0,[1,1,1]]
 bad=copy.deepcopy(replacement);bad[5]=[0,0]
 actions={690:call(0xb6,replacement)+call(0xb7,[-144]),691:call(0xb6,bad),
  692:b''.join(call(0xb5,[-144,i,15,[160,160,0,0]]) for i in range(8))+call(0xb7,[-144]),787:call(0xb4,[-144]),693:call(0xb6,[-144,0,10,[197,160],0,1])+call(0xb7,[-144])}
 funcs=[]
 for i in range(4096):
  body=bytes(8)+actions.get(i,b'')+b'\x25';funcs.append(struct.pack('<HH',i,len(body))+body)
 (patch/'usecode').write_bytes(b''.join(funcs))
 driver=Driver();source=Path(__file__).resolve().parents[2]
 report={'scope':'Authored synthetic native schedule behavior, not campaign qualification','checks':[],'events':[],
  'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),
  'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip()}
 def do(**c):
  response=driver.execute(c);report['events'].append({'request':c,'response':response});return response
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 def npc():return do(cmd='inspect_npc_registry',offset=144,limit=1)['actors'][0]
 def activate(shape,x):
  do(cmd='teleport',x=x,y=162,z=0,map=0)
  item=next(r for r in do(cmd='find_objects',shape=shape,radius=8,limit=20)['objects'] if r['tile']['x']==x and r['tile']['y']==160)
  do(cmd='interact_object',ref=item['ref']);end=time.monotonic()+10
  while driver.state()['in_usecode']:
   if time.monotonic()>end:raise TimeoutError('schedule script did not finish')
   time.sleep(.03)
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  rows=[]
  for offset in range(0,356,200):rows+=do(cmd='inspect_npc_registry',offset=offset,limit=200)['actors']
  expected=json.loads((patch/'sirsch.map').read_bytes())['rows'];duties=[(r['npc'],d['map']) for r in rows for d in r['duties']]
  check('all581 original duties retain original NPC associations and validated maps',duties==[(r['npc'],r['map']) for r in expected])
  check('all77 original Map01 duty assignments applied',sum(m==1 for _,m in duties)==77)
  initial=npc()['duties'];report['original_bwundiai']=initial
  activate(690,160);replaced=npc();report['replacement']=replaced
  check('six-argument authored replacement pairs all three maps and duties',len(replaced['duties'])==3 and all(d['map']==1 and d['type']==15 and d['x']==160 and d['y']==160 for d in replaced['duties']))
  check('native run_schedule reaches actual inactive Map01 target',replaced['map']==1 and replaced['x']==160 and replaced['y']==160 and replaced['schedule']==15)
  check('runtime target comparison records destination map',replaced['old_schedule_map']==1)
  activate(691,164);check('bad sixth-argument cardinality leaves duties unchanged atomically',npc()['duties']==replaced['duties'])
  do(cmd='save',slot=6);files=archive_files((Path(driver.state()['save_path'])/'exult06si.sav').read_bytes())
  state=json.loads(files['sirsched.dat']);check('native save explicitly contains partition-bound runtime duty maps',state['actors'][144]['duties']==[1,1,1] and state['actors'][144]['old']==1)
  do(cmd='load',slot=6);check('native load preserves live replacement maps and actual actor Map01',npc()['duties']==replaced['duties'] and npc()['map']==1)
  for compression in [0,1,2]:
   resumed=Driver()
   try:
    resumed.init({'game':'si','run':a.run+'-compression-'+str(compression),'patch_path':str(patch),'gamedat_fixture':str(driver.run/'gamedat'),'save_compression':compression})
    resumed.execute({'cmd':'save','slot':1});payload=(Path(resumed.state()['save_path'])/'exult01si.sav').read_bytes()
    check('compression'+str(compression)+' native writer retains exact runtime schedule metadata',archive_files(payload)['sirsched.dat']==files['sirsched.dat'])
    resumed.execute({'cmd':'load','slot':1});row=resumed.execute({'cmd':'inspect_npc_registry','offset':144,'limit':1})['actors'][0]
    check('compression'+str(compression)+' resume roundtrip retains actual map and duties',row['map']==1 and row['duties']==replaced['duties'])
   finally:
    resumed.assertions+=2
    cleanup=resumed.close();report['events'].append({'compression':compression,'result':cleanup})
    check('compression'+str(compression)+' native cleanup completes normally',cleanup['termination']=='normal' and cleanup['shutdown']['cleanup_complete'] and cleanup['exit_code']==0)
  for kind in ['flex','zip','zip2']:
   for label in ['missing','partition','duty_count']:
    changed=dict(files)
    if label=='missing':changed.pop('sirsched.dat')
    else:
     meta=copy.deepcopy(state)
     if label=='partition':meta['partition_sha256']='0'*64
     else:meta['actors'][144]['duties'].pop()
     changed['sirsched.dat']=json.dumps(meta).encode()
    payload=encode(changed,kind);target=Path(driver.state()['save_path'])/'exult07si.sav';target.write_bytes(payload)
    before=tree(driver.run/'gamedat');before_av=driver.state();refused=False
    try:do(cmd='load',slot=7)
    except EngineRefusal as error:refused='partition compatibility' in str(error).lower()
    after=driver.state()
    check(kind+' '+label+' runtime state refuses before world replacement',refused and tree(driver.run/'gamedat')==before and target.read_bytes()==payload and all(before_av[k]==after[k] for k in ['map','x','y','z']))
  activate(692,168);modified=npc();report['modified']=modified
  check('mapped modify_schedule updates all eight slots atomically',len(modified['duties'])==8 and all(d['map']==0 and d['type']==15 for d in modified['duties']))
  check('sameXYZ differentMap native scheduling actually arrives on Map00',modified['map']==0 and modified['x']==160 and modified['y']==160 and modified['old_schedule_map']==0)
  activate(693,176);pending=npc()
  check('visible native route retains explicit pending Map01 target',pending['pending_schedule_map']==1 and pending['old_schedule_map']==1)
  do(cmd='save',slot=9);pending_files=archive_files((Path(driver.state()['save_path'])/'exult09si.sav').read_bytes())
  check('mid-route native save persists pending and old target maps',json.loads(pending_files['sirsched.dat'])['actors'][144]['pending']==1 and json.loads(pending_files['sirsched.dat'])['actors'][144]['old']==1)
  do(cmd='load',slot=9)
  end=time.monotonic()+20
  while True:
   arrived=npc()
   if arrived['map']==1 and abs(arrived['x']-197)<=3 and abs(arrived['y']-160)<=3 and arrived['schedule']==10:break
   if time.monotonic()>end:raise TimeoutError('native restored schedule route did not arrive')
   time.sleep(.1)
  check('restored native route actually arrives on target map and starts requested duty',arrived['map']==1 and arrived['schedule']==10)
  activate(787,172);check('revert_schedule restores exact original duties and original maps',npc()['duties']==initial)
  do(cmd='save',slot=8);do(cmd='load',slot=8);check('reverted original duty maps persist across native save load',npc()['duties']==initial)
  template=(driver.run/'exult.cfg').read_text()
  for label in ['missing-state','wrong-state-partition']:
   negative=BASE/'runs'/(a.run+'-'+label);negative.mkdir(parents=True,exist_ok=False)
   (negative/'.exult-test-run').write_text('isolated schedule resume rejection\n')
   shutil.copytree(driver.run/'gamedat',negative/'gamedat')
   state_path=negative/'gamedat/sirsched.dat'
   if label=='missing-state':state_path.unlink()
   else:
    bad_state=json.loads(state_path.read_bytes());bad_state['partition_sha256']='0'*64;state_path.write_text(json.dumps(bad_state))
   (negative/'exult.cfg').write_text(template.replace(driver.run.as_posix(),negative.as_posix()))
   before=tree(negative/'gamedat')
   outcome=subprocess.run([str(EXE),'--test-cli','--test-run-dir',str(negative),'-p','--si','--nomenu','-c',str(negative/'exult.cfg')],cwd=negative,env=child_environment(),capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
   (negative/'startup.stderr').write_text(outcome.stderr);(negative/'startup.stdout').write_text(outcome.stdout)
   check(label+' working resume refuses without replacing files/directories',outcome.returncode==2 and 'partition compatibility' in (outcome.stdout+outcome.stderr).lower() and tree(negative/'gamedat')==before)
  table=(patch/'sirsch.map').read_bytes();(patch/'sirsch.map').unlink()
  try:
   negative=BASE/'runs'/(a.run+'-missing-table');negative.mkdir(parents=True,exist_ok=False)
   (negative/'.exult-test-run').write_text('isolated ABI2 metadata rejection\n')
   (negative/'exult.cfg').write_text(template.replace(driver.run.as_posix(),negative.as_posix()))
   outcome=subprocess.run([str(EXE),'--test-cli','--test-run-dir',str(negative),'-p','--si','--nomenu','-c',str(negative/'exult.cfg')],cwd=negative,env=child_environment(),capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
   (negative/'startup.stderr').write_text(outcome.stderr);(negative/'startup.stdout').write_text(outcome.stdout)
   check('ABI2 missing original schedule table refuses before Actor read',outcome.returncode==2 and 'partition compatibility' in (outcome.stdout+outcome.stderr).lower())
  finally:(patch/'sirsch.map').write_bytes(table)

 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
