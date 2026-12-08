"""Native physical/persistence qualification; original saves are read-only inputs."""
import os,sys,pathlib,json,shutil,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
import argparse
p=argparse.ArgumentParser(description='Qualify approved geographic cleanup using existing native CLI and disposable save copies')
for key in ('run','candidate','proposal','restoration-source','owner-save'):p.add_argument('--'+key,required=True)
a=p.parse_args()
if not a.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in a.run):p.error('Use a fresh alphanumeric run name')
base=ROOT/'test-output/restoration-cli'
base=pathlib.Path(os.environ.get('EXULT_TEST_OUTPUT',str(base)))
sys.path[:0]=[str(ROOT/'tools/test_cli'),str(pathlib.Path(a.restoration_source).resolve()/'tools')]
from driver import Driver
from partition_save_checks import archive_files
from apply_wp7_geographic_cleanup import move_trap
from refine_native_coastline import grid
from native_resources import read_flex

out=base/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False);candidate=pathlib.Path(a.candidate).resolve();static=pathlib.Path(os.environ['EXULT_TEST_SI_PATH'])/'static';report={'checks':[],'events':[],'fixture_setup':'Disposable copies only; native party teleports with eggs disabled for presence checks. No natural campaign claim.'}
def check(name,passed):
 report['checks'].append({'name':name,'pass':bool(passed)});print(name,bool(passed),flush=True)
 if 'd' in globals(): d.assertions+=1;d.failures+=not passed
 if not passed:raise AssertionError(name)
def fixture(name,files):
 run=base/'runs'/name;run.mkdir();(run/'.exult-test-run').write_text('WP7 controlled cleanup fixture\n');p=run/'gamedat';p.mkdir()
 for n,data in files.items():
  q=p/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
 return p
def do(d,cmd,**kw):
 r=d.execute({'cmd':cmd,**kw});report['events'].append({'cmd':cmd,'args':kw,'result':r});return r
def registry(d):return sum([do(d,'inspect_npc_registry',offset=i,limit=128)['actors']for i in(0,128,256)],[])
def flags(d):return sum([do(d,'inspect_global_flags',offset=i,limit=256)['values']for i in range(0,1024,256)],[])

source=pathlib.Path(a.owner_save).resolve();owner=archive_files(source.read_bytes());corrected,changed=move_trap(owner,static)
check('owner save-copy changes exactly the two trap IREG files',changed and sorted(n for n in owner if owner[n]!=corrected[n])==['map01/u7ireg47','u7ireg47'])
report['owner_source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
current_fixture=fixture(a.run+'-owner-copy',owner);corrected_fixture=fixture(a.run+'-corrected-copy',corrected)
d=Driver()
try:
 d.init({'game':'si','run':a.run+'-before','gamedat_fixture':str(current_fixture),'patch_path':str((candidate/'patch').resolve())})
 report['owner_state']=d.state();report['owner_npcs']=registry(d);report['owner_flags']=flags(d);do(d,'exit')
finally:report['before_cleanup']=d.close()
d=Driver()
try:
 d.init({'game':'si','run':a.run+'-corrected','gamedat_fixture':str(corrected_fixture),'patch_path':str((candidate/'patch').resolve())})
 after=d.state();report['corrected_state']=after
 check('corrected existing save preserves Avatar and inventory',all(after[k]==report['owner_state'][k]for k in('map','x','y','z','health','inventory','equipment')))
 reg=registry(d);check('all356 canonical actor identities maps memberships inventories duties retained',len(reg)==356 and all(all(x[k]==y[k]for k in('npc','map','dead','in_party','shape','inventory_count','duties'))for x,y in zip(report['owner_npcs'],reg)))
 check('all quest flags retained',flags(d)==report['owner_flags'])
 do(d,'save',slot=5);do(d,'load',slot=5)
 check('upgraded native save/load retains Avatar state',all(d.state()[k]==after[k]for k in('map','x','y','z','health','inventory','equipment')))
 report['upgraded_save']=str(pathlib.Path(d.state()['save_path'])/'exult05si.sav')
 proposal=json.loads(pathlib.Path(a.proposal).read_text(encoding='utf-8'))
 do(d,'teleport',map=0,x=64,y=2304,z=0,activate_eggs=False)
 water=do(d,'inspect_tile',x=64,y=2304,z=0)
 for i,a in enumerate(proposal['areas']):
  spans=a['terrain_spans'];y,x,_=spans[len(spans)//2]
  do(d,'teleport',map=0,x=x,y=y,z=0,activate_eggs=False);t=do(d,'inspect_tile',x=x,y=y,z=0)
  check('area '+str(i+1)+' matches native ocean collision',t['terrain_shape']==8 and t['terrain_frame']==8 and t['blocked']==water['blocked'] and t['resolved_tile']['z']==water['resolved_tile']['z'])
  do(d,'save',slot=4);do(d,'load',slot=4);t=do(d,'inspect_tile',x=x,y=y,z=0)
  check('area '+str(i+1)+' ocean persists through save/load',t['terrain_shape']==8 and t['terrain_frame']==8 and t['blocked']==water['blocked'] and t['resolved_tile']['z']==water['resolved_tile']['z'])
 physical=list({r['id']:dict(r,world_xyz=r['xyz']) for area in proposal['areas']for r in area['proposed_root_moves']if r['kind']!='TERRAIN_RLE'}.values())
 for m in(0,1):
  for i,r in enumerate(physical):
   x,y,z=r['world_xyz'];do(d,'teleport',map=m,x=x+1,y=y+1,z=0,activate_eggs=False)
   t=do(d,'inspect_map_tile',map=m,x=x,y=y,load=False)
   hits=[v for v in t['anchored_objects']if v['shape']==r['shape']and v['frame']==r['frame']and v['z']==z]
   check('physical '+r['id']+' Map'+str(m),len(hits)==(1 if m else 0))
 do(d,'teleport',map=0,x=2896,y=1434,z=0,activate_eggs=False)
 t=do(d,'inspect_tile',x=2896,y=1434,z=0)
 check('painted water-TFA visual fragment is native8/8 ocean',t['terrain_shape']==8 and t['terrain_frame']==8)
 # Cold native reload verifies the migrated trap after serialization.
 do(d,'save',slot=3);do(d,'load',slot=3)
 do(d,'teleport',map=1,x=2936,y=1427,z=0,activate_eggs=False)
 trap=do(d,'inspect_map_tile',map=1,x=2935,y=1426,load=False)
 check('one physical Map01 missile trap survives native save/load',sum(v['shape']==200 and v['frame']==4 and v['z']==1 for v in trap['anchored_objects'])==1)
 do(d,'exit')
finally:
 report['runtime_cleanup']=d.close();(out/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print('ASSERTIONS',len(report['checks']),flush=True)
