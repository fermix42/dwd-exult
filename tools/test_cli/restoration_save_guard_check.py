"""Verify installed candidate rejects a real ordinary save before world replacement."""
import argparse
import hashlib
import json
from pathlib import Path

from driver import BASE, Driver, EngineRefusal


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ['run','gamedat-fixture','ordinary-save']:parser.add_argument('--'+key,required=True)
    args=parser.parse_args();driver=Driver();report={'scope':__doc__,'checks':[]}
    def check(name,ok):
        driver.assertions+=1;driver.failures+=not ok
        report['checks'].append({'check':name,'pass':bool(ok)});print(json.dumps(report['checks'][-1]),flush=True)
    def tree(path):return {p.relative_to(path).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else '<DIR>' for p in path.rglob('*')}
    try:
        driver.init({'game':'si','mod':'sirdev','run':args.run,'gamedat_fixture':args.gamedat_fixture})
        before=driver.state();gamedat=Path(before['gamedat_path']);snapshot=tree(gamedat)
        payload=Path(args.ordinary_save).read_bytes();target=Path(before['save_path'])/'exult09si.sav';target.write_bytes(payload)
        refused=False
        try:driver.execute({'cmd':'load','slot':9})
        except EngineRefusal as exc:
            report['refusal']=exc.detail;refused='partition compatibility' in str(exc)
        check('Installed candidate rejects real unpartitioned ordinary SI save',refused)
        check('Refusal preserves all gamedat files and directories and source save bytes',tree(gamedat)==snapshot and target.read_bytes()==payload)
        after=driver.state();check('Refusal preserves actual Avatar map position and control',all(before[k]==after[k] for k in ['map','x','y','z','input_owner','dont_move']))
        driver.execute({'cmd':'exit'})
    except Exception as exc:report['error']=str(exc);driver.failures+=1
    finally:
        report['result']=driver.close();fixture=BASE/'fixtures'/args.run;fixture.mkdir(parents=True,exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(driver.failures))


if __name__=='__main__':raise SystemExit(main())
