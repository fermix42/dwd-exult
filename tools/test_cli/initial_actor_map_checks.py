"""Initial original-NPC map placement in a private synthetic native world."""
import argparse,copy,hashlib,json,shutil,subprocess,struct
from pathlib import Path
from driver import BASE,EXE,Driver,child_environment
from partition_save_checks import flex_files,make_flex

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for key in ['run','static','metadata']:p.add_argument('--'+key,required=True)
 a=p.parse_args(); static=Path(a.static); metadata=Path(a.metadata)
 fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
 patch=fixture/'patch';patch.mkdir();(patch/'map01').mkdir()
 # Explicit no-op overrides isolate placement without changing flags or actors.
 (patch/'usecode').write_bytes(b''.join(struct.pack('<HHHHHHB',i,9,0,0,0,0,0x25) for i in range(4096)))
 for name in ['u7map','u7chunks']:shutil.copyfile(static/name,patch/name)
 shutil.copyfile(static/'u7map',patch/'map01/u7map')
 files=flex_files((static/'initgame.dat').read_bytes())
 files['map01']=make_flex([(f'u7ireg{i:02x}',bytes(512)) for i in range(144)])
 marker=(metadata/'sirpart.dat').read_bytes();files['sirpart.dat']=marker
 (patch/'initgame.dat').write_bytes(make_flex(list(files.items())))
 (patch/'sirpart.dat').write_bytes(marker)
 shutil.copyfile(metadata/'sirnpc.map',patch/'sirnpc.map')
 driver=Driver();source=Path(__file__).resolve().parents[2]
 report={'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip(),'scope':'Synthetic initial original actor placement; no campaign code or progress','checks':[],'events':[]}
 def check(name,ok):
  report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok;print(json.dumps(report['checks'][-1]),flush=True)
 def registry():
  rows=[]
  for offset in range(0,356,200):
   value=driver.execute({'cmd':'inspect_npc_registry','offset':offset,'limit':200});assert value['total']==356;rows+=value['actors']
  return rows
 try:
  report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
  rows=registry();report['initial']=rows
  maps=json.loads((metadata/'sirnpc.map').read_bytes())['npc_maps']
  check('one native registry contains all356 original IDs',len(rows)==356 and [r['npc'] for r in rows]==list(range(356)))
  check('all267 active original actors placed on validated maps',sum(not r['unused'] for r in rows)==267 and all(r['map']==maps[str(r['npc'])] for r in rows if not r['unused']))
  check('all89 original unused actors remain unused and unplaced',sum(r['unused'] for r in rows)==89 and all(r['map']==-1 for r in rows if r['unused']))
  check('Avatar and original companions begin on Map01',all(rows[i]['map']==1 for i in range(4)))
  check('native inventories loaded for original actors',sum(r['inventory_count'] for r in rows)>0)
  driver.execute({'cmd':'save','slot':4})
  driver.execute({'cmd':'teleport','x':160,'y':160,'z':0,'map':0})
  driver.execute({'cmd':'save','slot':5})
  driver.execute({'cmd':'load','slot':5})
  check('load preserves saved Avatar Map00 instead of initial Map01',driver.state()['map']==0)
  driver.execute({'cmd':'load','slot':4});after=registry()
  check('save load retains original actor maps unused state and inventory counts',all(all(x[k]==y[k] for k in ['npc','map','unused','inventory_count']) for x,y in zip(rows,after)))
  template=(driver.run/'exult.cfg').read_text()
  original_table=(patch/'sirnpc.map').read_bytes();original_archive=(patch/'initgame.dat').read_bytes()
  table=json.loads(original_table);variants={}
  for field,value in [('format_version',2),('partition_sha256','0'*64),('source_initgame_sha256','0'*64),('npc_record_count',355)]:
   changed=copy.deepcopy(table);changed[field]=value;variants[field]=json.dumps(changed).encode()
  for label,edit in [('missingID',lambda d:d['npc_maps'].pop('355')),('extraID',lambda d:d['npc_maps'].update({'356':0})),('invalidMap',lambda d:d['npc_maps'].update({'0':256})),('wrongMapType',lambda d:d['npc_maps'].update({'0':'1'}))]:
   changed=copy.deepcopy(table);edit(changed);variants[label]=json.dumps(changed).encode()
  variants.update(malformed=b'{',duplicateID=original_table.replace(b'"0":1',b'"0":1,"0":0'),oversized=b' '*131073,missing=None,changedNPC=original_table)
  for label,payload in variants.items():
   negative=BASE/'runs'/(a.run+'-'+label);negative.mkdir(parents=True,exist_ok=False)
   (negative/'.exult-test-run').write_text('isolated actor rejection fixture\n')
   if payload is None:(patch/'sirnpc.map').unlink()
   else:(patch/'sirnpc.map').write_bytes(payload)
   if label=='changedNPC':
    altered=dict(files);data=bytearray(altered['npc.dat']);data[10]^=1;altered['npc.dat']=bytes(data)
    (patch/'initgame.dat').write_bytes(make_flex(list(altered.items())))
   cfg=template.replace(driver.run.as_posix(),negative.as_posix());(negative/'exult.cfg').write_text(cfg)
   outcome=subprocess.run([str(EXE),'--test-cli','--test-run-dir',str(negative),'-p','--si','--nomenu','-c',str(negative/'exult.cfg')],cwd=negative,env=child_environment(),capture_output=True,text=True,timeout=15,creationflags=subprocess.CREATE_NO_WINDOW)
   (negative/'startup.stdout').write_text(outcome.stdout);(negative/'startup.stderr').write_text(outcome.stderr)
   check('invalid initial actor '+label+' rejects before Actor read',outcome.returncode==2 and 'partition compatibility' in (outcome.stdout+outcome.stderr).lower())
   (patch/'sirnpc.map').write_bytes(original_table);(patch/'initgame.dat').write_bytes(original_archive)
 except Exception as exc:report['error']=str(exc);driver.failures+=1
 finally:
  report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
  (fixture/'result.json').write_text(json.dumps(report,indent=2));print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
 return int(not report['pass'])
if __name__=='__main__':raise SystemExit(main())

