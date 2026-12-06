"""Demonstrate native same-game save-identity limits in a disposable conventional mod."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
from driver import BASE, Driver
from partition_save_checks import archive_files, encode, tree


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('run','mods-path','gamedat','foreign-save'):
        p.add_argument('--'+key,type=Path if key!='run' else str,required=True)
    a=p.parse_args();os.environ['EXULT_TEST_MODS_PATH']=str(a.mods_path.resolve())
    foreign=a.foreign_save.resolve();original_digest=hashlib.sha256(foreign.read_bytes()).hexdigest()
    files=archive_files(foreign.read_bytes())
    if any(k in files for k in ('sirpart.dat','sirnpc.map','sirsch.map','sirsched.dat')):
        raise ValueError('Expected unpartitioned original SI save fixture')
    d=Driver();report={'scope':__doc__,'classification':'SAVE_PROTECTION_LIMITATION_TEST_NOT_GAMEPLAY_PASS',
        'checks':[],'events':[],'foreign_save_sha256':original_digest}
    def do(cmd,**values):
        r=d.execute({'cmd':cmd,**values});report['events'].append({'cmd':cmd,'values':values,'result':r});return r
    def check(name,passed):
        d.assertions+=1;d.failures+=not passed
        row={'check':name,'pass':bool(passed)};report['checks'].append(row);print(json.dumps(row),flush=True)
        if not passed:raise AssertionError(name)
    try:
        d.init({'game':'si','mod':'sirnative01','run':a.run,'gamedat_fixture':str(a.gamedat.resolve())})
        before=d.state();save_path=Path(before['save_path']).resolve();gamedat=Path(before['gamedat_path']).resolve()
        check('Conventional native mod save/gamedat stay inside fresh CLI run',save_path.is_relative_to(d.run.resolve()) and gamedat.is_relative_to(d.run.resolve()))
        check('Runtime writes stay outside installed mod resources',not save_path.is_relative_to(a.mods_path.resolve()) and not gamedat.is_relative_to(a.mods_path.resolve()))
        native_identity=(gamedat/'identity').read_bytes()
        report['native_identity']=native_identity.decode('latin1').strip('\r\n\x1a\0')
        report['foreign_identity']=files['identity'].decode('latin1').strip('\r\n\x1a\0')
        check('Native and original SI saves share the base-game IDENTITY',report['native_identity']==report['foreign_identity'])
        hawk_before=do('inspect_npc_registry',offset=40,limit=1)['actors'][0]
        check('Before negative import, native Hawk belongs to Map01',hawk_before['map']==1)
        do('save',slot=1)
        target=save_path/'exult06si.sav';shutil.copyfile(foreign,target)
        do('load',slot=6);after=d.state();hawk_after=do('inspect_npc_registry',offset=40,limit=1)['actors'][0]
        report['before_Hawk']=hawk_before;report['after_Hawk']=hawk_after
        check('Copied same-identity foreign save actually replaces native world without mismatch prompt',hawk_after['map']==0 and after['input_owner']=='gameplay' and not after['gumps'])
        check('Negative test preserves foreign source save bytes',hashlib.sha256(foreign.read_bytes()).hexdigest()==original_digest)
        do('load',slot=1)
        check('Native checkpoint restores the disposable restored-world state',do('inspect_npc_registry',offset=40,limit=1)['actors'][0]['map']==1)
        changed=dict(files);changed['identity']=b'SIRNATIVE01-ID-PROBE\r\n\x1a'
        (save_path/'exult07si.sav').write_bytes(encode(changed,'zip'))
        preserved=tree(gamedat)
        # Existing load is synchronous; its original Yes/No modal may keep the
        # request pending past the transport observation timeout. Poll that live
        # modal, rather than treating the timeout as completion or restarting.
        try:
            do('load',slot=7)
        except TimeoutError:
            report['mismatched_load_observation']='Load still pending; native modal inspected and cancelled below'
        modal=d.state()
        check('Changed IDENTITY reaches actual native mismatch modal',modal['input_owner']=='modal'
              and any('Yesno_gump' in g['type'] for g in modal['gumps']))
        cancel=next(c for c in do('controls')['controls'] if c['action']=='cancel' and c['available'])
        do('activate_control',id=cancel['id'])
        check('Native mismatch cancellation preserves extracted gamedat bytes',tree(gamedat)==preserved)
        check('Native mismatch cancellation retains restored actor ownership',do('inspect_npc_registry',offset=40,limit=1)['actors'][0]['map']==1)
        report['conclusion']='DEMONSTRATED LIMITATION: native mod/profile isolation does not refuse a manually copied incompatible SI save with the same base-game identity. No overwrite of owner or installed candidate saves occurred.'
        do('exit')
    except Exception as exc:
        d.failures+=1;report['error']=str(exc);print(str(exc),flush=True)
    finally:
        report['result']=d.close();fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(d.failures))


if __name__=='__main__':raise SystemExit(main())
