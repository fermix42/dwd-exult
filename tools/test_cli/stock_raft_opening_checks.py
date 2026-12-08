"""Terrain-only raft enclosure qualification through the existing native CLI.

Read-only owner save; disposable party approaches, no boarding or voyage.
"""
import argparse,hashlib,json,pathlib,shutil
from driver import Driver,BASE
from partition_save_checks import archive_files

p=argparse.ArgumentParser(description=__doc__)
for k in ('run','base','candidate','owner-save','selected-roots','junctions','natural-ice'):
    p.add_argument('--'+k,required=True)
a=p.parse_args()
if not a.run or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in a.run):p.error('Fresh run name required')
load=lambda f:json.loads(pathlib.Path(f).read_text(encoding='utf-8'))
selected=load(a.selected_roots);ids={r['id']for r in selected};natural=[r for r in load(a.natural_ice)if r['id']not in ids]
junction_ids=set(load(a.junctions)['retained_root_ids']);junctions=[r for r in natural if r['id']in junction_ids]
selected=sorted(selected,key=lambda r:(r['world_xyz'][1],r['world_xyz'][0]));sample=[selected[i]for i in sorted({round(i*(len(selected)-1)/23)for i in range(24)})]
natural=sorted(natural,key=lambda r:(r['world_xyz'][1],r['world_xyz'][0]));retained=list({r['id']:r for r in junctions+[natural[i]for i in sorted({round(i*(len(natural)-1)/15)for i in range(16)})]}.values())
out=BASE/'fixtures'/a.run;out.mkdir(parents=True,exist_ok=False)
source=pathlib.Path(a.owner_save);files=archive_files(source.read_bytes());fixture=BASE/'runs'/(a.run+'-input');fixture.mkdir();(fixture/'.exult-test-run').write_text('Controlled save-copy terrain qualification\n');gamedat=fixture/'gamedat';gamedat.mkdir()
for name,data in files.items():
    dest=gamedat/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
report={'scope':__doc__,'setup':'Read-only same-mod save copied to disposable fixture. Native party teleports with eggs disabled; no quest/actor flags set, boarding or sailing.','variants':{},'checks':[],'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()}
def do(d,cmd,**kw):
    result=d.execute({'cmd':cmd,**kw});obs['events'].append({'cmd':cmd,'args':kw,'result':result});return result
def check(d,name,ok):
    d.assertions+=1;d.failures+=not ok;report['checks'].append({'name':variant+' '+name,'pass':bool(ok)});print(variant,name,bool(ok),flush=True)
    if not ok:raise AssertionError(name)
def actors(d):return sum([do(d,'inspect_npc_registry',offset=i,limit=128)['actors']for i in(0,128,256)],[])
def flags(d):return sum([do(d,'inspect_global_flags',offset=i,limit=256)['values']for i in range(0,1024,256)],[])
def tile(d,x,y):
    do(d,'teleport',map=0,x=x+2,y=y+2,z=0,activate_eggs=False)
    return do(d,'inspect_map_tile',map=0,x=x,y=y,load=False)
for variant,patch in [('before',pathlib.Path(a.base)/'patch'),('opening',pathlib.Path(a.candidate)/'patch')]:
    d=Driver();obs={'events':[]};report['variants'][variant]=obs
    try:
        obs['init']=d.init({'game':'si','run':a.run+'-'+variant,'gamedat_fixture':str(gamedat),'patch_path':str(patch.resolve())})
        savepath=pathlib.Path(d.state()['save_path']);shutil.copyfile(source,savepath/'exult09si.sav');do(d,'load',slot=9)
        obs['state']=d.state();obs['actors']=actors(d);obs['flags']=flags(d)
        if variant=='opening':
            prev=report['variants']['before'];check(d,'Avatar inventory position retained',all(obs['state'][k]==prev['state'][k]for k in('map','x','y','z','health','inventory','equipment')))
            check(d,'all356 actor maps memberships inventory counts duties retained',len(obs['actors'])==356 and all(all(x[k]==y[k]for k in('npc','map','dead','in_party','shape','inventory_count','duties'))for x,y in zip(prev['actors'],obs['actors'])))
            check(d,'all quest flags retained',obs['flags']==prev['flags'])
        for r in sample:
            x,y,z=r['world_xyz'];t=tile(d,x,y);objects=t['anchored_objects'];hits=[v for v in objects if v['shape']==234 and v['frame']==r['frame']and v['z']==0]
            check(d,'barrier '+r['id']+' physical disposition',len(hits)==(1 if variant=='before' else 0))
            if variant=='opening':
                flat=do(d,'inspect_tile',x=x,y=y,z=0);check(d,'barrier '+r['id']+' native ocean',flat['terrain_shape']==8 and flat['terrain_frame']==8)
        for r in retained:
            x,y,z=r['world_xyz'];t=tile(d,x,y)
            check(d,'retained ice '+r['id'],sum(v['shape']==234 and v['frame']==r['frame']and v['z']==0 for v in t['anchored_objects'])==1)
        raft=[]
        for y in(630,634,638):
            for x in(967,971,975):
                t=tile(d,x,y);parts=[v for v in t['anchored_objects']if v['shape']==504 and v['z']==0];check(d,'raft part '+str(x)+','+str(y),len(parts)==1);raft.extend(parts)
        t=tile(d,975,638);check(d,'original barge root present',sum(v['shape']==961 and v['z']==0 for v in t['anchored_objects'])==1)
        obs['raft_parts']=raft
        do(d,'save',slot=5);do(d,'load',slot=5)
        check(d,'quest flags survive native save/load',flags(d)==obs['flags'])
        t=tile(d,975,638);check(d,'raft root and aft part survive save/load',any(v['shape']==961 for v in t['anchored_objects'])and any(v['shape']==504 for v in t['anchored_objects']))
        if variant=='opening':
            for r in sample[::4]:
                x,y,z=r['world_xyz'];tile(d,x,y);t=do(d,'inspect_tile',x=x,y=y,z=0);check(d,'opening survives save/load '+r['id'],t['terrain_shape']==8 and t['terrain_frame']==8)
        do(d,'exit')
    finally:
        obs['cleanup']=d.close();(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest()==report['source_sha256']
print('CHECKS',len(report['checks']))
