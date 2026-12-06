"""Native fixup ownership tests; duplicate test objects are synthetic fixtures."""
import argparse,json,shutil,subprocess
from pathlib import Path
from driver import BASE,Driver
from map_loading_checks import ifix
from partition_save_checks import archive_files,encode,flex_files

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['run','checkpoint','base-patch','static','metadata']:p.add_argument('--'+key,required=True)
 a=p.parse_args();fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
 patch=fixture/'patch';patch.mkdir();(patch/'map01').mkdir()
 for name in ['u7map','u7chunks','usecode']:shutil.copyfile(Path(a.base_patch)/name,patch/name)
 shutil.copyfile(patch/'u7map',patch/'map01/u7map')
 for directory in [patch,patch/'map01']:
  (directory/'u7ifix54').write_bytes(ifix([(35,1942,0,690,0),(35,1954,0,692,0)]))
 files=archive_files(Path(a.checkpoint).read_bytes())
 original=flex_files((Path(a.static)/'initgame.dat').read_bytes())
 for i in range(144):files[f'map01/u7ireg{i:02x}']=bytes(512)
 files['u7ireg83']=files['map01/u7ireg83']=original['u7ireg83']
 files['sirpart.dat']=(Path(a.metadata)/'sirpart.dat').read_bytes()
 (patch/'sirpart.dat').write_bytes(files['sirpart.dat']);(patch/'initgame.dat').write_bytes(encode(files,'flex'))
 source=Path(__file__).resolve().parents[2];driver=Driver()
 report={'scope':'Synthetic native fixup ownership; not original campaign','checks':[],'events':[],
 'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),
 'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip()}
 def do(**command):
  response=driver.execute(command);report['events'].append({'request':command,'response':response});return response
 def sample(m,x,y):return do(cmd='inspect_map_tile',x=x,y=y,map=m,load=True)
 def has(value,shape,z=None):return any(r['shape']==shape and (z is None or r['z']==z) for r in value['anchored_objects'])
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  before=driver.state()
  check('Map00 control instrument remains outside relocated fixup registration',has(sample(0,35,1942),690))
  check('inactive Map01 original instrument removal uses owning map',not has(sample(1,35,1942),690))
  check('second inactive Map01 instrument removed',not has(sample(1,35,1954),692))
  check('remote removal leaves Map00 control instrument intact',has(sample(0,35,1942),690))
  sample(0,2936,2726)
  check('Map00 duplicate lever stays at original lift and tile',has(sample(0,2936,2726),787,0))
  check('inactive Map01 lever leaves original tile',not has(sample(1,2936,2726),787))
  check('inactive Map01 lever moves to native destination and lift',has(sample(1,2937,2727),787,2))
  check('remote lever fixup leaves Map00 duplicate unchanged',has(sample(0,2936,2726),787,0) and not has(sample(0,2937,2727),787,2))
  after=driver.state();check('inactive fixups preserve active map Avatar and control',all(before[k]==after[k] for k in ['map','x','y','z','input_owner']))
  do(cmd='save',slot=3);do(cmd='load',slot=3)
  check('native save load preserves fixed Map01 lever',has(sample(1,2937,2727),787,2) and not has(sample(1,2936,2726),787))
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())
