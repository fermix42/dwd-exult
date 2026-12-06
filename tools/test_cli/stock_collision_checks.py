"""Compare native static collision in selected relocated dungeons; synthetic approach only."""
import argparse
import json
from pathlib import Path
from driver import BASE, Driver

CENTERS=((391,1382),(647,873),(753,876))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('run','patch','gamedat','original-gamedat'):p.add_argument('--'+key,required=True)
    a=p.parse_args();report={'scope':__doc__,'checks':[],'variants':{}};failures=0
    for variant in ('original','candidate'):
        d=Driver();candidate=variant=='candidate';events=[];samples={}
        report['variants'][variant]={'events':events,'samples':samples}
        def do(cmd,**values):
            r=d.execute({'cmd':cmd,**values});events.append({'cmd':cmd,'values':values,'result':r});return r
        def check(name,passed):
            d.assertions+=1;d.failures+=not passed
            row={'check':name,'pass':bool(passed)};report['checks'].append(row);print(json.dumps(row),flush=True)
        try:
            d.init({'game':'si','run':a.run+'-'+variant,
                'gamedat_fixture':str(Path(a.gamedat if candidate else a.original_gamedat).resolve()),
                **({'patch_path':str(Path(a.patch).resolve())} if candidate else {})})
            for cx,cy in CENTERS:
                do('teleport',map=int(candidate),x=cx,y=cy,z=0,activate_eggs=False)
                for dx in (-8,-4,0,4,8):
                    for dy in (-8,-4,0,4,8):
                        x,y=cx+dx,cy+dy
                        value=do('inspect_tile',x=x,y=y,z=0)
                        obj=do('inspect_object',ref=value['obstacle'])['object'] if value['obstacle'] else None
                        samples[f'{cx},{cy}:{x},{y}']={'tile':value,'obstacle':obj}
            if candidate:
                original=report['variants']['original']['samples'];compared=[];skipped=[]
                for name,sample in samples.items():
                    source=original[name]
                    # Nearby moving actors are not static geometry. Report their
                    # omission rather than treating timing-dependent placement as
                    # a preserved wall/floor or a deterministic geometry failure.
                    if any(x['obstacle'] and x['obstacle'].get('type')=='actor' for x in (sample,source)):
                        skipped.append(name);continue
                    keys=('blocked','terrain_shape','terrain_frame','resolved_tile')
                    passed=all(sample['tile'][k]==source['tile'][k] for k in keys)
                    check('Original collision/ground result '+name,passed);compared.append(name)
                blocked=sum(original[n]['tile']['blocked']!=0 for n in compared)
                clear=sum(original[n]['tile']['blocked']==0 for n in compared)
                report['coverage']={'static_samples':len(compared),'blocked_samples':blocked,'clear_samples':clear,'dynamic_actor_samples_skipped':skipped}
                check('Comparison includes actual blocked static geometry',blocked>=3)
                check('Comparison includes actual clear floor/terrain',clear>=3)
            else:
                check('Original collision fixture samples selected three dungeon areas',len(samples)==75)
            do('exit')
        except Exception as exc:
            d.failures+=1;report['variants'][variant]['error']=str(exc);print(variant,str(exc),flush=True)
        finally:
            report['variants'][variant]['result']=d.close();failures+=d.failures
    fixture=BASE/'fixtures'/a.run;fixture.mkdir(parents=True,exist_ok=False)
    (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'failures':failures,'coverage':report.get('coverage')}),flush=True)
    return int(bool(failures))


if __name__=='__main__':raise SystemExit(main())
