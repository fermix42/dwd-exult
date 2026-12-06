"""Exercise opt-in partition preflight through real native load/save operations.

All saves/patches are private synthetic derivatives of a disposable checkpoint.
This is compatibility/regression validation, never campaign progress evidence.
"""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import time
import zipfile

from driver import BASE, EXE, Driver, EngineRefusal, child_environment


def flex_files(data,prefix=''):
    if len(data)<128 or struct.unpack_from('<I',data,80)[0]!=0xffff1a00:
        raise ValueError('Expected native FLEX')
    files={}
    for i in range(struct.unpack_from('<I',data,84)[0]):
        offset,size=struct.unpack_from('<II',data,128+i*8)
        if size<=13:continue
        name=data[offset:offset+13].split(b'\0')[0].decode('ascii').rstrip('.')
        payload=data[offset+13:offset+size]
        if name.startswith('map'):files.update(flex_files(payload,name+'/'))
        else:files[prefix+name]=payload
    return files


def level2_files(data,prefix=''):
    files={};pos=0
    while pos+12<=len(data):
        name=data[pos:pos+12].split(b'\0')[0].decode('ascii');pos+=12
        if not name:break
        size=struct.unpack_from('<I',data,pos)[0];pos+=4
        files[prefix+name]=data[pos:pos+size];pos+=size
    return files


def archive_files(data):
    if data[80:84]==struct.pack('<I',0xffff1a00):return flex_files(data)
    files={}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            name=name.rstrip('\0')
            payload=archive.read(name)
            if name=='GAMEDAT':files.update(level2_files(payload))
            elif name.startswith('map') and '/' not in name:files.update(level2_files(payload,name+'/'))
            else:files[name]=payload
    return files


def make_flex(members):
    out=bytearray(128+8*len(members));title=b'Partition compatibility fixture\0';out[:len(title)]=title
    struct.pack_into('<III',out,80,0xffff1a00,len(members),0xcc)
    for i,(name,data) in enumerate(members):
        member=name.encode().ljust(13,b'\0')+data
        struct.pack_into('<II',out,128+i*8,len(out),len(member));out.extend(member)
    return bytes(out)


def encode(files,kind,duplicate=False):
    entries=list(files.items())
    if duplicate and 'sirpart.dat' in files:entries.append(('SIRPART.DAT',files['sirpart.dat']))
    groups={}
    for name,data in entries:
        group,leaf=name.split('/',1) if '/' in name else ('',name)
        groups.setdefault(group,[]).append((leaf,data))
    if kind=='flex':
        members=list(groups.pop('',[]))
        members.extend((name,make_flex(values)) for name,values in groups.items())
        return make_flex(members)
    out=io.BytesIO(b'Partition compatibility fixture'.ljust(80,b'\0'))
    with zipfile.ZipFile(out,'a',compression=zipfile.ZIP_DEFLATED) as archive:
        if kind=='zip':
            for name,data in entries:archive.writestr(name,data)
        else:
            # Native level2 saves always retain root identity as a level1 member.
            for group,values in groups.items():
                stream=bytearray()
                for name,data in values:
                    if not group and name.lower()=='identity':
                        archive.writestr(name,data);continue
                    stream.extend(name.encode().ljust(12,b'\0')+struct.pack('<I',len(data))+data)
                stream.extend(bytes(12));archive.writestr(group or 'GAMEDAT',stream)
    return out.getvalue()


def tree(path):
    return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else '<DIR>' for p in path.rglob('*')}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True)
    p.add_argument('--checkpoint',type=Path,required=True)
    p.add_argument('--base-patch',type=Path,required=True)
    p.add_argument('--manifest',type=Path,required=True)
    a=p.parse_args()
    fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
    patch=fixture/'patch';shutil.copytree(a.base_patch,patch)
    manifest=json.loads(a.manifest.read_text(encoding='utf-8'))
    canonical=lambda d:(json.dumps(d,sort_keys=True,separators=(',',':'))+'\n').encode()
    marker=canonical(manifest)
    files=archive_files(a.checkpoint.read_bytes());files['sirpart.dat']=marker
    (patch/'sirpart.dat').write_bytes(marker)
    (patch/'initgame.dat').write_bytes(encode(files,'flex'))
    driver=Driver();source=Path(__file__).resolve().parents[2]
    report={'scope':'Synthetic native save compatibility, not campaign qualification','checks':[],'events':[],
            'engine_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip(),
            'tracked_source_clean':not subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=source,text=True).strip()}
    def check(name,ok):
        report['checks'].append({'name':name,'pass':bool(ok)});driver.assertions+=1;driver.failures+=not ok
        print(json.dumps(report['checks'][-1]),flush=True)
    def do(**command):
        response=driver.execute(command);report['events'].append({'request':command,'response':response});return response
    def load(payload):
        target=Path(driver.state()['save_path'])/'exult07si.sav';target.write_bytes(payload)
        return do(cmd='load',slot=7)
    def rejected(name,payload):
        target=Path(driver.state()['save_path'])/'exult07si.sav';target.write_bytes(payload)
        before=tree(driver.run/'gamedat');state=driver.state();refused=False
        try:do(cmd='load',slot=7)
        except EngineRefusal as exc:
            report['events'].append({'refusal':exc.detail});refused='partition compatibility' in str(exc)
        check(name+' rejects before files/directories change',refused and tree(driver.run/'gamedat')==before and target.read_bytes()==payload)
        after=driver.state();check(name+' preserves Avatar map/position',all(state[k]==after[k] for k in ['map','x','y','z']))
    try:
        report['init']=driver.init({'game':'si','run':a.run,'patch_path':str(patch)})
        end=time.monotonic()+15
        while time.monotonic()<end:
            state=driver.state()
            if state['input_owner']=='acknowledgement':do(cmd='continue')
            elif state['input_owner']=='gameplay' and not state['dont_move']:break
            else:time.sleep(.05)
        check('marked native initgame loads', (driver.run/'gamedat/sirpart.dat').read_bytes()==marker)
        for kind in ['flex','zip','level2']:
            load(encode(files,kind));check(kind+' matching partition loads',driver.state()['input_owner']=='gameplay')
            missing=dict(files);missing.pop('sirpart.dat');rejected(kind+' missing marker',encode(missing,kind))
            rejected(kind+' duplicate marker',encode(files,kind,True))
        variants={}
        for field in ['partition_sha256','inputs_sha256','generator_rules_sha256']:
            value=copy.deepcopy(manifest);value[field]='0'*64;variants[field]=canonical(value)
        for field,value in [('format_version',2),('project','another-project'),('usecode_abi',999)]:
            changed=copy.deepcopy(manifest);changed[field]=value;variants[field]=canonical(changed)
        variants['malformed JSON']=b'{broken'
        variants['duplicate JSON keys']=marker.rstrip()[:-1]+b',"usecode_abi":1}\n'
        variants['oversized marker']=b' '*4097
        for name,value in variants.items():
            changed=dict(files);changed['sirpart.dat']=value;rejected(name,encode(changed,'flex'))
        do(cmd='save',slot=8)
        saved=Path(driver.state()['save_path'])/'exult08si.sav'
        check('native save writer explicitly retains partition member',archive_files(saved.read_bytes())['sirpart.dat']==marker)
        do(cmd='load',slot=8);check('native round trip loads marked state',driver.state()['input_owner']=='gameplay')
        working=driver.run/'gamedat/sirpart.dat';working.unlink();before=tree(driver.run/'gamedat')
        refused=False
        try:do(cmd='save',slot=9)
        except EngineRefusal as exc:refused='partition compatibility' in str(exc)
        check('missing working marker is not silently synthesized on save',refused and tree(driver.run/'gamedat')==before and not working.exists())
        working.write_bytes(marker)
        for compression in (0,1,2):
            resumed=Driver()
            try:
                info=resumed.init({'game':'si','run':a.run+'-compression-'+str(compression),
                                   'patch_path':str(patch),'gamedat_fixture':str(driver.run/'gamedat'),
                                   'save_compression':compression})
                resumed.execute({'cmd':'save','slot':8})
                path=Path(resumed.state()['save_path'])/'exult08si.sav';payload=path.read_bytes()
                check('compression'+str(compression)+' native writer retains marker',archive_files(payload)['sirpart.dat']==marker)
                if compression==0:check('compression0 uses native FLEX',payload[80:84]==struct.pack('<I',0xffff1a00))
                else:
                    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                        check('compression'+str(compression)+' uses expected ZIP layout',('GAMEDAT' in archive.namelist())==(compression==2))
                resumed.execute({'cmd':'load','slot':8})
                check('compression'+str(compression)+' native round trip and working resume',resumed.state()['input_owner']=='gameplay')
            finally:
                report['events'].append({'compression':compression,'close':resumed.close()})
        negative=BASE/'runs'/(a.run+'-bad-resume');negative.mkdir(parents=True,exist_ok=False)
        (negative/'.exult-test-run').write_text('isolated negative startup validation\n')
        shutil.copytree(driver.run/'gamedat',negative/'gamedat')
        (negative/'gamedat/sirpart.dat').unlink()
        config=(driver.run/'exult.cfg').read_text().replace(driver.run.as_posix(),negative.as_posix())
        (negative/'exult.cfg').write_text(config)
        before=tree(negative/'gamedat')
        result=subprocess.run([str(EXE),'--test-cli','--test-run-dir',str(negative),'-p','--si','--nomenu','-c',str(negative/'exult.cfg')],
                              cwd=negative,env=child_environment(),capture_output=True,text=True,timeout=15,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        (negative/'startup.stdout').write_text(result.stdout);(negative/'startup.stderr').write_text(result.stderr)
        check('unmarked working resume rejects without new-game replacement',result.returncode!=0 and 'partition compatibility' in result.stdout+result.stderr and tree(negative/'gamedat')==before)
    except Exception as exc:
        report['error']=str(exc);driver.failures+=1
    finally:
        report['result']=driver.close();report['pass']=bool(report['checks']) and not driver.failures
        (fixture/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(json.dumps({'pass':report['pass'],'checks':len(report['checks']),'error':report.get('error'),'result':report['result']}),flush=True)
    return int(not report['pass'])


if __name__=='__main__':raise SystemExit(main())
