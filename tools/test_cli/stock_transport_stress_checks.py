"""Repeat native Fawn crossings, save/load and subsequent north-road trigger activation."""
import sys,json,time,argparse
from pathlib import Path
sys.path.insert(0,'tools/test_cli');from driver import Driver

p=argparse.ArgumentParser(description=__doc__)
for key in ('run','patch','gamedat'):p.add_argument('--'+key,required=True)
a=p.parse_args()
x=Driver();out={'scope':'Synthetic geographic setup of copied owner state, then native walking across crash boundary','moves':[]}
try:
 x.init({'game':'si','patch_path':str(Path(a.patch).resolve()),'run':a.run,'gamedat_fixture':str(Path(a.gamedat).resolve())})

 out['setup']=x.execute({'cmd':'teleport','map':0,'x':996,'y':2093,'z':0,'activate_eggs':False});print(out['setup'],flush=True)
 for trip in range(2):
  for target,expected_map in [((1004,2092,0),1),((2758,220,4),0)]:
   x.execute({'cmd':'move_to','x':target[0],'y':target[1],'z':target[2],'timeout':12});end=time.monotonic()+14
   while time.monotonic()<end:
    s=x.state()
    if s['input_owner']=='acknowledgement':x.execute({'cmd':'continue'})
    if s['map']==expected_map:break
    r=x.execute({'cmd':'movement_status'})
    if r['movement']not in ('moving','interrupted'):pass
    time.sleep(.1)
   transition={k:s[k]for k in ['map','x','y','z','input_owner']};out.setdefault('transitions',[]).append(transition);print('transition',transition,flush=True)
   if s['map']!=expected_map:raise RuntimeError('Tower transition did not occur')
 x.execute({'cmd':'save','slot':5});x.execute({'cmd':'load','slot':5})
 for a,b in [(1008,2084),(1020,2070),(1030,2055),(1030,2048),(1030,2047),(1030,2038)]:
  for attempt in range(3):
   r=x.execute({'cmd':'move_to','x':a,'y':b,'z':0,'timeout':12});print('move',r,flush=True);end=time.monotonic()+13
   while time.monotonic()<end:
    s=x.state()
    if s['input_owner']=='acknowledgement':x.execute({'cmd':'continue'})
    r=x.execute({'cmd':'movement_status'})
    if r['movement']!='moving':break
    time.sleep(.1)
   if r['movement']=='reached':break
   if r['movement']!='interrupted':raise RuntimeError(str(r))
  if r['movement']!='reached':raise RuntimeError('did not arrive')
 out['checks']=[{'check':'Four actual native transport destinations observed','pass':len(out.get('transitions',[]))==4},{'check':'North-road destination and subsequent trigger region reached after save/load','pass':(s['map'],s['x'],s['y'],s['z'])==(0,1030,2038,0)},{'check':'Gameplay input returned','pass':s['input_owner']=='gameplay' and not s['dont_move']}];x.assertions+=len(out['checks']);x.failures+=sum(not c['pass']for c in out['checks']);print(out['checks'],flush=True)
 out['final']={k:s[k]for k in ['map','x','y','z','input_owner']};x.execute({'cmd':'exit'})
except Exception as e:out['error']=str(e);print(str(e),flush=True)
finally:
 out['lifecycle']=x.close();(x.run/'transport-stress-result.json').write_text(json.dumps(out,indent=2)+'\n');print(out['lifecycle'],flush=True)


raise SystemExit(int(bool(out.get('error') or out['lifecycle']['failures'])))
