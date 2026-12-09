"""Native before/after checks for a conventional maritime-artwork candidate.

Controlled same-mod save copies and egg-disabled scene entry only. This checks
physical scenery, collision, persistence and actor/quest preservation; it does
not claim a campaign or an ocean voyage. Native raft lifecycle has its own suite.
"""
import argparse,hashlib,json,shutil
from pathlib import Path
from driver import Driver,BASE
from partition_save_checks import archive_files


def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for n in('run','base','candidate','owner-save'):ap.add_argument('--'+n,required=True,type=Path if n!='run'else str)
 ap.add_argument('--installed',action='store_true');a=ap.parse_args()
 if not a.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_'for c in a.run):ap.error('Fresh safe run name required')
 source=a.owner_save;source_hash=hashlib.sha256(source.read_bytes()).hexdigest();f=BASE/'runs'/(a.run+'-input');f.mkdir(parents=True);(f/'.exult-test-run').write_text('Disposable native artwork qualification; no quest assignments');gd=f/'gamedat';gd.mkdir()
 for n,b in archive_files(source.read_bytes()).items():
  p=gd/n;assert p.resolve().is_relative_to(gd.resolve());p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False);infill=json.loads((a.candidate/'private-infill.json').read_text());water=json.loads((a.candidate/'private-water-changes.json').read_text());samples={tuple(e[:2]):e for e in water[::max(1,len(water)//96)]};samples.update({tuple(e[:2]):e for e in water if tuple(e[:2])==(2060,2513)})
 report={'completed':False,'checks':[],'variants':{},'setup':'Read-only same-mod continuation, egg-disabled native entry/parking teleports; no campaign/arrival or prerequisite claims.'};baseline_flags=None;baseline_actors=None;water_before={};rings={}
 for variant,path in [('before',a.base),('installed'if a.installed else'candidate',a.candidate)]:
  d=Driver();events=[];report['variants'][variant]={'events':events}
  def do(cmd,**kw):
   z=d.execute({'cmd':cmd,**kw});events.append({'cmd':cmd,'args':kw,'result':z});return z
  def check(name,ok):
   d.assertions+=1;d.failures+=not ok;report['checks'].append({'name':variant+' '+name,'pass':bool(ok)});assert ok,variant+' '+name
  def flags():
   z=do('inspect_global_flags',offset=0,limit=256);return z['values']+sum([do('inspect_global_flags',offset=i,limit=256)['values']for i in range(256,z['total'],256)],[])
  def actors():return[(v['npc'],v['map'],v['dead'],v['in_party'],v['shape'],v['inventory_count'],v['duties'])for off in(0,128,256)for v in do('inspect_npc_registry',offset=off,limit=128)['actors']]
  def entry(x,y):
   for xx,yy in[(max(0,x-16),max(0,y-16)),(min(3071,x+24),min(3071,y+24)),(min(3071,x+64),min(3071,y+56))]:do('teleport',map=0,x=xx,y=yy,z=1,activate_eggs=False)
  def tile(x,y):return do('inspect_map_tile',map=0,x=x,y=y,load=False)
  def sig(t):return[t[k]for k in('native_swim_blocked','native_walk_blocked','native_raft12_blocked')]
  def verify(persist=False):
   for k,h in enumerate(infill):
    x,y,z=h['anchor'];entry(x,y);t=tile(x,y);n=sum(o['shape']==h['shape']and o['frame']==h['frame']and o['z']==z and o['map']==0 for o in t['anchored_objects']);check('physical infill '+str(k)+(' persisted'if persist else''),n==(0 if variant=='before'else 1))
    for yy in range(y-3,y+1):
     for xx in range(x-3,x+1):
      t=tile(xx,yy);check('infill footprint retains sea obstruction '+str((xx,yy)),t['native_swim_blocked']==1)
    if not persist:
     for xx,yy in sorted({(xx,yy)for xx in range(x-16,x+21,4)for yy in(y-16,y+20)}|{(xx,yy)for yy in range(y-16,y+21,4)for xx in(x-16,x+20)}):
      t=tile(xx,yy);key=xx,yy;check('loaded native raft ring '+str(key),t['native_raft12_blocked']is not None)
      if variant=='before':rings[key]=sig(t)
      else:check('surrounding navigation unchanged '+str(key),sig(t)==rings[key])
    if variant!='before'and not persist:
     do('teleport',map=0,x=x-8,y=y+6,z=1,activate_eggs=False);do('screenshot',full=True);shutil.copy2(d.run/'screenshot.png',out/('infill-'+str(k)+'.png'))
   for (x,y),e in samples.items():
    entry(x,y);t=tile(x,y);expected=e[2]if variant=='before'else e[3];check('water terrain and native map '+str((x,y)),t['terrain_shape']==expected&1023 and t['terrain_frame']==(expected>>10)&31 and t['active_map']==t['map']==0)
    if not persist:
     if variant=='before':water_before[x,y]=sig(t)
     else:check('water native collision retained '+str((x,y)),sig(t)==water_before[x,y])
   entry(2207,1007)
   roofs=[]
   for x,y,sh,fr in[(2207,1007,983,3),(2207,999,969,6),(2199,1007,983,9),(2199,999,969,0)]:
    n=sum(o['shape']==sh and o['frame']==fr and o['z']==5 for o in tile(x,y)['anchored_objects']);check('decorative floating roof disposition '+str((x,y)),n==(1 if variant=='before'else 0))
   entry(536,619)
   for x,y,fr in[(532,615,1),(536,615,2),(540,615,4),(532,619,14),(540,619,7),(532,623,13),(536,623,11),(540,623,8)]:check('reported iceberg native pieces retained '+str((x,y)),any(o['shape']==234 and o['frame']==fr and o['z']==0 for o in tile(x,y)['anchored_objects']))
  try:
   kw={'mod':'sirnative01'}if variant=='installed'else{'patch_path':str((path/'patch').resolve())}
   d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(gd),**kw});check('save directory isolated',Path(d.state()['save_path']).resolve().is_relative_to(BASE.resolve()));shutil.copy2(source,Path(d.state()['save_path'])/'exult09si.sav');do('load',slot=9)
   if variant=='before':baseline_flags=flags();baseline_actors=actors()
   else:check('all2048 quest flags retained on load',flags()==baseline_flags);check('all356 actor identities maps inventories duties retained',actors()==baseline_actors)
   verify()
   if variant!='before':do('save',slot=5);do('load',slot=5);verify(persist=True)
   check('all2048 quest flags retained after observations',flags()==baseline_flags);check('source save bytes preserved',hashlib.sha256(source.read_bytes()).hexdigest()==source_hash)
  finally:
   cleanup=d.close();report['variants'][variant]['cleanup']=cleanup;report['assertions']=len(report['checks']);report['failures']=sum(not c['pass']for c in report['checks']);(out/'result.json').write_text(json.dumps(report,indent=2))
  assert cleanup['result']=='PASS'and cleanup['termination']=='normal',cleanup
  print(variant,d.assertions,'PASS',flush=True)
 report['completed']=True;(out/'result.json').write_text(json.dumps(report,indent=2));print('TOTAL',report['assertions'],'PASS',flush=True)

if __name__=='__main__':main()
