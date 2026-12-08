"""Target native Silver Seed lift branches with disposable approach fixtures."""
import argparse,json,time
from pathlib import Path
from driver import Driver,BASE


def main():
 p=argparse.ArgumentParser(description=__doc__)
 for k in('run','patch','gamedat','original-gamedat'):p.add_argument('--'+k,required=True)
 a=p.parse_args();report={'scope':__doc__,'setup':'Synthetic entrance positions; supplied disposable inputs have Silver Seed access flag 767 enabled. No items or party edits.','checks':[],'variants':{}}
 for variant in('original','candidate'):
  d=Driver();candidate=variant=='candidate';o={'events':[],'cases':[]};report['variants'][variant]=o
  def do(cmd,**kw):
   r=d.execute({'cmd':cmd,**kw});o['events'].append({'cmd':cmd,'values':kw,'result':r});return r
  def check(label,ok):
   d.assertions+=1;d.failures+=not ok;row={'check':variant+' '+label,'pass':bool(ok)};report['checks'].append(row);print(json.dumps(row),flush=True)
   if not ok:raise AssertionError(label)
  try:
   d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':a.gamedat if candidate else a.original_gamedat,**({'patch_path':str(Path(a.patch).resolve())}if candidate else {})})
   m=int(candidate)
   cases=[('upper descent',(2351,2927),(2335,2977),None),('middle up',(2335,2975),(2349,2929),'up'),('middle down',(2335,2975),(2381,3009),'down'),('lower ascent',(2383,3007),(2335,2977),None)]
   for label,(x,y),(tx,ty),choice in cases:
    do('teleport',map=m,x=x,y=y+2,z=0,activate_eggs=False)
    objs=do('find_objects',shape=958,radius=8,limit=50)['objects'];lift=next(v for v in objs if v['tile']['x']==x and v['tile']['y']==y)
    before=d.state();before_party=do('inspect_npc_registry',offset=0,limit=4)['actors'];start=time.monotonic();do('interact_object',ref=lift['ref']);selected=False;end=time.monotonic()+25
    while time.monotonic()<end:
     s=d.state()
     if s['choices_active']:
      options={t.casefold():t for t in s['choices']}
      if choice and choice in options and not selected:do('choose',text=options[choice]);selected=True
      else:raise RuntimeError('Unexpected lift choices '+str(s['choices']))
     elif s['input_owner']in('acknowledgement','speech_acknowledgement'):do('continue')
     elif s['input_owner']!='gameplay':raise RuntimeError('Unsupported lift input '+s['input_owner'])
     if (s['x'],s['y'],s['map'])==(tx,ty,m)and not s['in_usecode']and not s['dont_move']and s['input_owner']=='gameplay':break
     time.sleep(.05)
    check(label+' actual native destination and control return',(s['x'],s['y'],s['map'])==(tx,ty,m)and not s['dont_move']and s['input_owner']=='gameplay')
    check(label+' original Up/Down choice activated',selected if choice else not selected)
    party=do('inspect_npc_registry',offset=0,limit=4)['actors'];eligible=[n for n in party[1:]if n['in_party']and not n['dead']and n['schedule']!=15]
    check(label+' eligible party physically shares destination map',bool(eligible)and all(n['map']==m and not n['position_invalid']and not n['invisible']and max(abs(n['x']-tx),abs(n['y']-ty))<16 for n in eligible))
    check(label+' memberships and inventories preserved',[(n['npc'],n['in_party'],n['inventory_count'])for n in party]==[(n['npc'],n['in_party'],n['inventory_count'])for n in before_party])
    do('save',slot=4);do('load',slot=4);loaded=d.state();check(label+' native save/load persists arrival',all(loaded[k]==s[k]for k in('map','x','y','z')))
    o['cases'].append({'label':label,'lift':lift,'elapsed':round(time.monotonic()-start,3),'arrival':{k:loaded[k]for k in('map','x','y','z','input_owner')}})
   do('exit')
  except Exception as ex:o['error']=str(ex);d.failures+=1;print(variant,str(ex),flush=True)
  finally:o['result']=d.close()
 out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
 return int(any(v['result']['failures']for v in report['variants'].values()))

if __name__=='__main__':raise SystemExit(main())
