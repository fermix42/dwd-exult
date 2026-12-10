"""Native qualification of background ice-floe seam repairs in disposable runs."""
import argparse,hashlib,json,shutil
from pathlib import Path
from driver import Driver,BASE
from partition_save_checks import archive_files


def main():
 ap=argparse.ArgumentParser(description=__doc__)
 for n in('run','base','candidate','owner-save'):ap.add_argument('--'+n,required=True,type=str if n=='run'else Path)
 ap.add_argument('--installed',action='store_true');a=ap.parse_args();assert a.run and all(c in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_'for c in a.run)
 source=a.owner_save;source_hash=hashlib.sha256(source.read_bytes()).hexdigest();f=BASE/'runs'/(a.run+'-input');f.mkdir(parents=True,exist_ok=False);(f/'.exult-test-run').write_text('Disposable original continuation; egg-disabled entry only, no quest assignments');gd=f/'gamedat';gd.mkdir()
 for n,b in archive_files(source.read_bytes()).items():
  p=gd/n;assert p.resolve().is_relative_to(gd.resolve());p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
 edits=json.loads((a.candidate/'private-floe-changes.json').read_text());valid=[e for e in edits if 16<e[0]<3055 and 16<e[1]<1384];samples={tuple(e[:2]):e for e in valid[::max(1,len(valid)//96)]};samples.update({tuple(e[:2]):e for e in edits if e[0]<=16 or e[0]>=3055 or e[1]<=16});focus=next(e for e in edits if e[:2]==[533,611]);samples[533,611]=focus
 out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False);report={'completed':False,'checks':[],'variants':{},'setup':'Read-only same-mod save copy; egg-disabled native entry/parking. No quest changes or voyage claims.'};references={};original_flags=None;original_actors=None
 for variant,path in [('before',a.base),('installed'if a.installed else'candidate',a.candidate)]:
  d=Driver();events=[];report['variants'][variant]={'events':events}
  def do(cmd,**kw):
   v=d.execute({'cmd':cmd,**kw});events.append({'cmd':cmd,'args':kw,'result':v});return v
  def check(name,ok):
   d.assertions+=1;d.failures+=not ok;report['checks'].append({'name':variant+' '+name,'pass':bool(ok)});assert ok,variant+' '+name
  def flags():
   v=do('inspect_global_flags',offset=0,limit=256);return v['values']+sum([do('inspect_global_flags',offset=i,limit=256)['values']for i in range(256,v['total'],256)],[])
  def actors():return[(v['npc'],v['map'],v['dead'],v['in_party'],v['shape'],v['inventory_count'],v['duties'])for off in(0,128,256)for v in do('inspect_npc_registry',offset=off,limit=128)['actors']]
  def entry(x,y):
   for xx,yy in[(max(0,x-16),max(0,y-16)),(min(3071,x+16),min(3071,y+16)),(x-64 if x>3000 else min(3071,x+64),min(3071,y+56))]:do('teleport',map=0,x=xx,y=yy,z=1,activate_eggs=False)
  def tile(x,y):return do('inspect_map_tile',map=0,x=x,y=y,load=False)
  def verify(persist=False):
   for (x,y),e in samples.items():
    entry(x,y);v=tile(x,y);expected=e[2]if variant=='before'else e[3];check('native map and exact water word '+str((x,y)),v['active_map']==v['map']==0 and v['terrain_shape']==expected&1023 and v['terrain_frame']==(expected>>10)&31)
    if not persist:
     sig=[v[k]for k in('native_swim_blocked','native_walk_blocked','native_raft12_blocked')];check('loaded native raft collision observation '+str((x,y)),sig[2]is not None or x<11 or y<11)
     if variant=='before':references[x,y]=sig
     else:check('native water and raft collision identical '+str((x,y)),sig==references[x,y])
   entry(536,619)
   for x,y,fr in[(532,615,1),(536,615,2),(540,615,4),(532,619,14),(540,619,7),(532,623,13),(536,623,11),(540,623,8)]:check('solid iceberg piece retained '+str((x,y)),any(o['shape']==234 and o['frame']==fr and o['z']==0 for o in tile(x,y)['anchored_objects']))
  try:
   kw={'mod':'sirnative01'}if variant=='installed'else{'patch_path':str((path/'patch').resolve())}
   d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(gd),**kw});check('isolated save path',Path(d.state()['save_path']).resolve().is_relative_to(BASE.resolve()));shutil.copy2(source,Path(d.state()['save_path'])/'exult09si.sav');do('load',slot=9)
   if variant=='before':original_flags=flags();original_actors=actors()
   else:check('all quest flags preserved on load',flags()==original_flags);check('all actor identity map inventory duties preserved',actors()==original_actors)
   verify();do('teleport',map=0,x=529,y=620,z=1,activate_eggs=False);do('screenshot',full=True);shutil.copy2(d.run/'screenshot.png',out/(variant+'-reported-piece.png'))
   if variant!='before':do('save',slot=5);do('load',slot=5);verify(persist=True)
   do('teleport',map=0,x=990,y=632,z=0,activate_eggs=False);raft=do('find_objects',shape=504,radius=32,limit=20)['objects'];check('all nine original raft sections retained',sorted(o['frame']for o in raft)==list(range(9)))
   check('all quest flags retained after observations',flags()==original_flags);check('source save bytes unchanged',hashlib.sha256(source.read_bytes()).hexdigest()==source_hash)
  finally:
   cleanup=d.close();report['variants'][variant]['cleanup']=cleanup;report['assertions']=len(report['checks']);report['failures']=sum(not c['pass']for c in report['checks']);(out/'result.json').write_text(json.dumps(report,indent=2))
  assert cleanup['result']=='PASS'and cleanup['termination']=='normal';print(variant,d.assertions,'PASS',flush=True)
 report['completed']=True;(out/'result.json').write_text(json.dumps(report,indent=2));print('TOTAL',report['assertions'],'PASS',flush=True)

if __name__=='__main__':main()
