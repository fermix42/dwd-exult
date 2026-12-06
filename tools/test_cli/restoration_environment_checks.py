"""Focused converted-water and original Silver Seed ownership/guard observations."""
import argparse
import json
from pathlib import Path
import struct
import time

from driver import BASE, Driver


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--gamedat-fixture', required=True)
    parser.add_argument('--static', type=Path, required=True)
    args = parser.parse_args()
    driver = Driver(); report = {'scope': 'Synthetic Avatar placement for native terrain/Silver Seed observations; not campaign qualification', 'checks': [], 'events': []}

    def do(cmd, **values):
        result = driver.execute({'cmd': cmd, **values})
        report['events'].append({'command': {'cmd': cmd, **values}, 'response': result})
        return result

    def check(name, ok):
        driver.assertions += 1; driver.failures += not ok
        report['checks'].append({'check': name, 'pass': bool(ok)})
        print(json.dumps(report['checks'][-1]), flush=True)

    def sample(m, x, y):
        return do('inspect_map_tile', map=m, x=x, y=y, load=True)

    def has(value, shape, z=None):
        return any(o['shape'] == shape and (z is None or o['z'] == z) for o in value['anchored_objects'])

    try:
        do('init', game='si', mod='sirdev', run=args.run, gamedat_fixture=args.gamedat_fixture)
        before = driver.state()
        original_map = (args.static/'u7map').read_bytes(); chunks = (args.static/'u7chunks').read_bytes()
        x,y = 592,2527
        index = (y//256*12+x//256)*256 + y%256//16*16+x%256//16
        chunk = struct.unpack_from('<H',original_map,index*2)[0]
        word = struct.unpack_from('<H',chunks,chunk*512+(y%16*16+x%16)*2)[0]
        shore = sample(0,x,y)
        # Original Chunk_terrain reader masks legacy terrain frames to five bits.
        check('Genuine opening shore retains original native terrain', shore['terrain_shape'] == word&1023 and shore['terrain_frame'] == (word>>10)&31)
        ocean = sample(0,756,876); turret = sample(1,756,876)
        check('Complete snowy allocation vacated Map00 uses approved ocean', ocean['terrain_shape'] == 8 and not ocean['anchored_objects'])
        check('Original T067 egg remains only on Map01', has(turret,275) and not has(ocean,275))
        check('Actual Silver Seed lever fixup uses Map01 and original native lift2', has(sample(1,2937,2727),787,2) and not has(sample(1,2936,2726),787))
        check('Silver Seed lever has no Map00 duplicate', not has(sample(0,2937,2727),787) and not has(sample(0,2936,2726),787))
        after = driver.state()
        check('Inactive native metadata and fixup observations preserve Avatar/view', all(before[k] == after[k] for k in ['map','x','y','z']) and do('view_state')['view_map'] == before['map'])
        do('teleport', x=754, y=878, z=0, map=0, activate_eggs=False)
        water = do('inspect_tile',x=756,y=876,z=0)
        route = do('path_query',x=756,y=876,z=0)
        check('Converted native ocean blocks Avatar walking footprint', water['terrain_shape'] == 8 and water['blocked'] == 1 and route['blocked_destination'] == 1)
        do('teleport',x=2350,y=2929,z=0,map=1,activate_eggs=False)
        control = next(o for o in do('find_objects',shape=958,radius=6,limit=30)['objects'] if o['tile']['x']==2351 and o['tile']['y']==2927)
        before = driver.state(); do('interact_object',ref=control['ref'])
        end = time.monotonic()+10
        while time.monotonic()<end:
            state=driver.state()
            if not state['in_usecode'] and not state['moving']:break
            if state['input_owner']=='acknowledgement':do('continue')
            time.sleep(.05)
        unchanged = sample(1,2351,2927)
        check('Original Silver Seed lift remains locked without its original prerequisite', has(unchanged,958,0) and any(o['shape']==958 and o['frame']==0 for o in unchanged['anchored_objects']) and all(before[k]==state[k] for k in ['map','x','y','z']))
        report['not_tested']=['Silver Seed unlock/lift ride and full quest progression; original prerequisites deliberately not forced','Global absence of unintended access; bounded representative observations only']
        do('exit')
    except Exception as exc:
        report['error']=str(exc);driver.failures+=1
    finally:
        report['result']=driver.close()
        fixture=BASE/'fixtures'/args.run;fixture.mkdir(parents=True,exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report,indent=2)+'\n')
        print(json.dumps({'result':report['result'],'error':report.get('error')}),flush=True)
    return int(bool(driver.failures))


if __name__=='__main__':raise SystemExit(main())
