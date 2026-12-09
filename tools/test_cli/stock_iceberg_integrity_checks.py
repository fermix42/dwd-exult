"""Qualify native iceberg core repairs and cliff cap with disposable save copies."""
import argparse, hashlib, json, shutil
from pathlib import Path
from driver import Driver, BASE
from partition_save_checks import archive_files

ap=argparse.ArgumentParser(description=__doc__)
for n in ('run','base','prior','candidate','owner-save'):
    ap.add_argument('--'+n,required=True)
a=ap.parse_args()
if not a.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_'for c in a.run):ap.error('Fresh safe run name required')
base,prior,candidate=map(Path,(a.base,a.prior,a.candidate))
groups=json.loads((candidate/'private-affected-assemblies.json').read_text())
source=Path(a.owner_save);source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
f=BASE/'runs'/(a.run+'-input');f.mkdir(parents=True,exist_ok=False);(f/'.exult-test-run').write_text('Disposable iceberg qualification; entrance teleports only, no flags assigned');gd=f/'gamedat';gd.mkdir()
for n,b in archive_files(source.read_bytes()).items():p=gd/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False)
report={'completed':False,'checks':[],'variants':{},'setup':'Read-only same-mod continuation copied into fresh fixtures. Native party entry/parking teleports disable eggs; no quest flags assigned. No campaign/voyage claimed.'}
reference={};outer={};baseline_flags=None;baseline_actors=None

def do(cmd,**kw):
    z=d.execute({'cmd':cmd,**kw});obs['events'].append({'cmd':cmd,'args':kw,'result':z});return z

def check(name,value):
    d.assertions+=1;d.failures+=not value;report['checks'].append({'name':variant+' '+name,'pass':bool(value)})
    if not value:raise AssertionError(variant+' '+name)

def flags():
    first=do('inspect_global_flags',offset=0,limit=256)
    return first['values']+sum([do('inspect_global_flags',offset=i,limit=256)['values']for i in range(256,first['total'],256)],[])

def actors():
    return [(v['npc'],v['map'],v['dead'],v['in_party'],v['shape'],v['inventory_count'],v['duties'])for off in(0,128,256)for v in do('inspect_npc_registry',offset=off,limit=128)['actors']]

def warm(bounds):
    x0,y0,x1,y1=bounds
    for x,y in ((max(0,x0-16),max(0,y0-16)),(min(3071,x1+20),min(3071,y1+20))):do('teleport',map=0,x=x,y=y,z=0,activate_eggs=False)
    do('teleport',map=0,x=min(3071,x1+52),y=min(3071,y1+44),z=0,activate_eggs=False)

def tile(x,y):return do('inspect_map_tile',map=0,x=x,y=y,load=False)
def sig(t):return[t[k]for k in('native_swim_blocked','native_walk_blocked','native_raft12_blocked')]

def core(group):
    for e in group['edits']:
        x,y=e['xy'];t=tile(x,y);key=x,y
        if variant=='before':check('demonstrated water core '+str(key),t['native_swim_blocked']==0)
        else:
            word=e['after'];check('original floor and owning map '+str(key),t['active_map']==t['map']==0 and t['terrain_shape']==word&1023 and t['terrain_frame']==(word>>10)&31)
            check('restored ice blocks swim '+str(key),t['native_swim_blocked']==1)
            if variant=='prior':reference[key]=sig(t)
            else:check('native original collision retained '+str(key),sig(t)==reference[key])

def ring(bounds):
    x0,y0,x1,y1=bounds
    pts=set((x,y)for x in range(max(12,x0-16),min(3071,x1+28)+1,4)for y in(max(12,y0-16),min(3071,y1+28)))
    pts.update((x,y)for y in range(max(12,y0-16),min(3071,y1+28)+1,4)for x in(max(12,x0-16),min(3071,x1+28)))
    return sorted(pts)

for variant,path in [('before',base),('prior',prior),('fixed',candidate)]:
    d=Driver();obs={'events':[]};report['variants'][variant]=obs
    try:
        d.init({'game':'si','run':a.run+'-'+variant,'patch_path':str((path/'patch').resolve()),'gamedat_fixture':str(gd)})
        sp=Path(d.state()['save_path']);check('isolated save directory',sp.resolve().is_relative_to(BASE.resolve()));shutil.copyfile(source,sp/'exult09si.sav');do('load',slot=9)
        if variant=='before':baseline_flags=flags();baseline_actors=actors()
        else:check('all quest flags retained on load',flags()==baseline_flags);check('all356 actor ownership and inventories retained',actors()==baseline_actors)
        for n,g in enumerate(groups):
            warm(g['bounds']);core(g)
            if variant!='prior':
                for xy in ring(g['bounds']):
                    t=tile(*xy);check('loaded native raft observation '+str(xy),t['native_raft12_blocked']is not None)
                    if variant=='before':outer[xy]=sig(t)
                    else:check('outer navigation unchanged '+str(xy),sig(t)==outer[xy])
            if variant=='fixed':
                e=g['edits'][0]['xy'];x,y=e
                do('teleport',map=0,x=min(3071,x+12),y=max(0,y-6),z=1,activate_eggs=False);do('wait',timeout=.15);do('screenshot',full=True);shutil.copyfile(BASE/('runs/'+a.run+'-'+variant+'/screenshot.png'),out/('assembly-'+str(n)+'.png'))
        warm([831,1179,839,1191]);t=tile(835,1183)
        if variant!='prior':
            check('cap physical disposition',sum(o['shape']==195 and o['frame']==2 and o['z']==0 and o['map']==0 for o in t['anchored_objects'])==(1 if variant=='fixed'else 0))
            check('original low ice retained',any(o['shape']==234 and o['frame']==12 and o['z']==0 for o in t['anchored_objects']))
        if variant=='fixed':
            for x in range(832,836):
                for y in range(1180,1184):check('native cliff cap blocks swim '+str((x,y)),tile(x,y)['native_swim_blocked']==1)
            do('teleport',map=0,x=817,y=1178,z=1,activate_eggs=False);do('screenshot',full=True);shutil.copyfile(BASE/('runs/'+a.run+'-'+variant+'/screenshot.png'),out/'cliff-cap.png')
            do('save',slot=5);do('load',slot=5)
            for g in groups:warm(g['bounds']);core(g)
            warm([831,1179,839,1191]);check('cap survives native save load',any(o['shape']==195 and o['frame']==2 for o in tile(835,1183)['anchored_objects']))
        check('all2048 quest flags retained after observations',flags()==baseline_flags)
        check('read-only source save retained',hashlib.sha256(source.read_bytes()).hexdigest()==source_hash)
        print(variant,'checks',d.assertions,'PASS',flush=True)
    finally:
        obs['cleanup']=d.close();(out/'result.json').write_text(json.dumps(report,indent=2))
    assert obs['cleanup']['result']=='PASS'and obs['cleanup']['termination']=='normal'
report['completed']=True;(out/'result.json').write_text(json.dumps(report,indent=2));print('TOTAL',len(report['checks']),'PASS')
