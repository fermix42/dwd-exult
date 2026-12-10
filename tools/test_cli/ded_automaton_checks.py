"""Native same-XYZ Ded_Automaton staging, legacy callback and duty boundaries.

Fixture parking and copied calendar prerequisites are disclosed setup, never
owner-save edits or campaign progress. Uses ordinary native events and save/load.
"""
import argparse,json,shutil,struct,time
from pathlib import Path
from driver import Driver,BASE
from partition_save_checks import archive_files


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('run','candidate','gamedat'):p.add_argument('--'+n,required=True)
 p.add_argument('--registered-mod')
 a=p.parse_args();root=BASE/'fixtures'/a.run;root.mkdir(parents=True,exist_ok=False)
 report={'checks':[],'events':[],'setup':'Egg-disabled Avatar parking; boundary fixtures change only copied gamewin calendar fields6/8. No owner state rewritten.','runs':[]};saved=None
 def check(name,ok):
  d.assertions+=1;d.failures+=not bool(ok);report['checks'].append({'check':name,'pass':bool(ok)})
  if not ok:raise AssertionError(name)
 for kind in ('initial','legacy','boundary0','boundary9','boundary21'):
  d=Driver();events=[];report['events'].append({'kind':kind,'events':events})
  def do(cmd,**kw):
   v=d.execute({'cmd':cmd,**kw});events.append({'cmd':cmd,'args':kw,'result':v});return v
  def actor():return do('inspect_npc_registry',offset=185,limit=1)['actors'][0]
  def flags():return sum([do('inspect_global_flags',offset=i,limit=256)['values'] for i in range(0,2048,256)],[])
  try:
   c={'game':'si','run':a.run+'-'+kind}
   if a.registered_mod:c['mod']=a.registered_mod
   else:c['patch_path']=str((Path(a.candidate)/'patch').resolve())
   if kind=='legacy':c['gamedat_fixture']=str(Path(a.gamedat).resolve())
   if kind.startswith('boundary'):
    inp=BASE/'runs'/(a.run+'-'+kind+'-input');inp.mkdir();(inp/'.exult-test-run').write_text('Copied native repaired save; calendar prerequisite only')
    gd=inp/'gamedat';gd.mkdir()
    for name,payload in archive_files(saved.read_bytes()).items():
     target=(gd/name).resolve();assert target.is_relative_to(gd.resolve());target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(payload)
    hour=int(kind[8:]);data=bytearray((gd/'gamewin.dat').read_bytes());struct.pack_into('<HH',data,6,(hour-1)%24,59);(gd/'gamewin.dat').write_bytes(data);c['gamedat_fixture']=str(gd)
   d.init(c);check('isolated save directory',Path(d.state()['save_path']).resolve().is_relative_to(BASE))
   before=actor();original_flags=flags()
   if kind=='legacy':
    check('legacy starts on Map00',before['map']==0)
    do('teleport',map=0,x=before['x'],y=before['y']-40,z=1,activate_eggs=False)
    deadline=time.monotonic()+45
    while actor()['map']!=1 and time.monotonic()<deadline:do('wait',timeout=1)
   after=actor();check(kind+' native owner is Map01',after['map']==1)
   check('original identity and duties retained',all(before[k]==after[k] for k in ('npc','unused','dead','shape','in_party','invisible','inventory_count','duties')))
   check('ordinary duties retain native current-owner map semantics',all(v['map']==-1 for v in after['duties']))
   if kind=='legacy':
    check('legacy repair preserves exact live XYZ',all(before[k]==after[k] for k in ('x','y','z')))
    check('repair occurs with actor outside native view',abs(d.state()['y']-after['y'])>=35)
    do('teleport',map=1,x=after['x'],y=after['y']-16,z=1,activate_eggs=False)
    tile=do('inspect_map_tile',map=1,x=after['x'],y=after['y'],load=False)
    check('physical actor anchored in Map01 chunk',any(v.get('npc')==185 for v in tile['anchored_objects']))
    check('repair preserves quest flags',flags()==original_flags)
    do('teleport',map=0,x=after['x'],y=after['y']-40,z=1,activate_eggs=False)
    do('save',slot=1);do('load',slot=1);loaded=actor()
    check('native save/load retains Map01 XYZ and duties',all(loaded[k]==after[k] for k in ('map','x','y','z','duties','schedule')))
    saved=root/'repaired-disposable.sav';shutil.copy2(Path(d.state()['save_path'])/'exult01si.sav',saved)
   if kind.startswith('boundary'):
    hour=int(kind[8:]);deadline=time.monotonic()+15
    while d.state()['hour']!=hour and time.monotonic()<deadline:do('wait',timeout=1)
    check('normal clock crosses authored duty boundary',d.state()['hour']==hour)
    do('wait',timeout=1)
    v=actor();check('native duty activation stays Map01',v['map']==1)
    expected={0:(14,),9:(11,),21:(28,11)}[hour]
    check('original duty or native no-podium loiter fallback activates',v['schedule'] in expected)
    do('save',slot=2);do('load',slot=2);check('activated duty ownership persists',actor()['map']==1)
   report['runs'].append({'kind':kind,'before':before,'after':actor(),'state':d.state()})
  finally:
   cleanup=d.close();events.append({'cleanup':cleanup});report.update(assertions=len(report['checks']),failures=sum(not v['pass'] for v in report['checks']));(root/'result.json').write_text(json.dumps(report,indent=2)+'\n')
  if cleanup['result']!='PASS' or cleanup['termination']!='normal':raise AssertionError(str(cleanup))
 report['completed']=True;(root/'result.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',report['assertions'])

if __name__=='__main__':main()
