"""Changed-water terrain/collision and existing-save visibility; no sailing implementation."""
import argparse
import json
import shutil
import time
from pathlib import Path
from driver import BASE, Driver


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('run', 'base', 'candidate', 'gamedat', 'owner-save'):
        p.add_argument('--'+key, required=True)
    p.add_argument('--installed-mod', default='', help='Load registered installed mod for coastline variant')
    p.add_argument('--basic-observations', action='store_true', help='Existing owner host without registry/flag diagnostics')
    a = p.parse_args()
    changes = json.loads((Path(a.candidate)/'private-tile-changes.json').read_text())
    categories = sorted({x[4] for x in changes})
    selected = []
    for c in categories:
        rows = [v for v in changes if v[4] == c]
        selected.extend(rows[i] for i in sorted({0, len(rows)//2, len(rows)-1}))
    report = {'scope': __doc__, 'setup': 'Synthetic active-map approaches; read-only owner archive copied and explicitly loaded in disposable slot9', 'checks': [], 'variants': {}}
    for variant in ('accepted', 'coastline'):
        d = Driver()
        o = {'events': [], 'samples': []}
        report['variants'][variant] = o

        def do(cmd, **kw):
            r = d.execute({'cmd': cmd, **kw})
            o['events'].append({'cmd': cmd, 'values': kw, 'result': r})
            return r

        def check(name, passed):
            d.assertions += 1
            d.failures += not passed
            row = {'check': variant+' '+name, 'pass': bool(passed)}
            report['checks'].append(row)
            print(json.dumps(row), flush=True)
            if not passed:
                raise AssertionError(name)

        def registry():
            return sum([do('inspect_npc_registry', offset=i, limit=128)['actors'] for i in (0, 128, 256)], [])

        try:
            patch = Path(a.base if variant == 'accepted' else a.candidate)/'patch'
            options = {'mod': a.installed_mod} if variant == 'coastline' and a.installed_mod else {'patch_path': str(patch.resolve())}
            d.init({'game': 'si', 'run': a.run+'-'+variant, 'gamedat_fixture': a.gamedat, **options})
            if variant == 'coastline':
                source = Path(a.owner_save)
                destination = Path(d.state()['save_path'])/'exult09si.sav'
                assert destination.resolve().is_relative_to(d.run)
                shutil.copyfile(source, destination)
                do('load', slot=9)
                o['owner_loaded'] = d.state()
                before = registry() if not a.basic_observations else None
                flags = sum([do('inspect_global_flags', offset=i, limit=256)['values'] for i in range(0, 1024, 256)], []) if not a.basic_observations else None
                do('save', slot=5)
                do('load', slot=5)
                after = registry() if not a.basic_observations else None
                restored = d.state()
                check('current transport-upgraded save retains Avatar state', all(o['owner_loaded'][k] == restored[k] for k in ('map', 'x', 'y', 'z', 'health', 'inventory', 'equipment')))
                if not a.basic_observations:
                    check('all356 canonical actor maps inventories memberships duties persist', len(after) == 356 and all(all(x[k] == y[k] for k in ('npc', 'map', 'dead', 'in_party', 'shape', 'inventory_count', 'duties')) for x, y in zip(before, after)))
                    check('all quest flags persist', flags == sum([do('inspect_global_flags', offset=i, limit=256)['values'] for i in range(0, 1024, 256)], []))
            for index, (x, y, old, new, category) in enumerate(selected):
                do('teleport', map=0, x=x, y=y, z=0, activate_eggs=False)
                t = do('inspect_tile', x=x, y=y, z=0)
                o['samples'].append({'x': x, 'y': y, 'category': category, 'tile': t})
                expected = old if variant == 'accepted' else new
                check(str(index)+' native ground matches generated resource', (t['terrain_shape'], t['terrain_frame']) == (expected & 1023, (expected >> 10) & 31))
                if variant == 'coastline':
                    original = report['variants']['accepted']['samples'][index]['tile']
                    check(str(index)+' native collision and resolved lift match accepted ocean', t['blocked'] == original['blocked'] and t['resolved_tile']['z'] == original['resolved_tile']['z'])
                    do('save', slot=4)
                    do('load', slot=4)
                    saved = do('inspect_tile', x=x, y=y, z=0)
                    check(str(index)+' existing-save world sees new shoreline through native roundtrip', all(saved[k] == t[k] for k in ('terrain_shape', 'terrain_frame', 'blocked', 'resolved_tile')))
            do('exit')
        except Exception as e:
            d.failures += 1
            o['error'] = str(e)
            print(variant, 'ERROR', str(e), flush=True)
        finally:
            o['result'] = d.close()
    target = BASE/'fixtures'/a.run
    target.mkdir(parents=True, exist_ok=False)
    (target/'result.json').write_text(json.dumps(report, indent=2)+'\n')
    return int(any(o['result']['failures'] for o in report['variants'].values()))


if __name__ == '__main__':
    raise SystemExit(main())
