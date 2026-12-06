"""Compare native mod startup with a preserved reference using existing CLI.

Reference observations stay local. No quest, actor or party state is fabricated.
"""
import argparse
import json
import time
from pathlib import Path

from driver import BASE, Driver


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', required=True)
    p.add_argument('--patch', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    a = p.parse_args()
    reference = json.loads(a.reference.read_text())
    driver = Driver()
    report = {'scope': __doc__, 'checks': []}

    def registry():
        return sum((driver.execute({'cmd': 'inspect_npc_registry', 'offset': offset,
                                    'limit': 200})['actors'] for offset in (0, 200)), [])

    def check(name, passed):
        driver.assertions += 1
        driver.failures += not passed
        report['checks'].append({'check': name, 'pass': bool(passed)})
        print(json.dumps(report['checks'][-1]), flush=True)
        if not passed:
            raise AssertionError(name)

    try:
        driver.init({'game': 'si', 'run': a.run, 'patch_path': str(a.patch.resolve())})
        rows = registry()
        keys = ('npc', 'map', 'unused', 'dead', 'schedule', 'in_party', 'invisible',
                'position_invalid', 'dont_move', 'shape', 'inventory_count')
        check('All356 native actor identities and startup states match preserved reference',
              len(rows) == len(reference['actors']) == 356
              and all(all(x[k] == y[k] for k in keys)
                      for x, y in zip(reference['actors'], rows)))
        check('Hawk and dead automaton initialize on their actual duty maps',
              rows[40]['map'] == 1 and rows[185]['map'] == 0)
        check('Sabrina retains original offstage Wait placement',
              all(rows[217][k] == reference['actors'][217][k]
                  for k in ('map', 'x', 'y', 'z', 'schedule')))
        state = driver.state()
        check('Original opening position and control state preserved',
              all(state[k] == reference['state'][k]
                  for k in ('si_first_scene', 'dont_move', 'map', 'x', 'y', 'z')))
        deadline = time.monotonic()+100
        while time.monotonic() < deadline:
            state = driver.state()
            if state['input_owner'] == 'acknowledgement':
                driver.execute({'cmd': 'continue'})
            elif state['input_owner'] != 'gameplay':
                raise RuntimeError('Unexpected opening input owner: '+state['input_owner'])
            elif not state['dont_move'] and not state['in_usecode']:
                break
            time.sleep(.05)
        else:
            raise TimeoutError('Natural opening did not release control')
        rows = registry()
        driver.execute({'cmd': 'save', 'slot': 0})
        driver.execute({'cmd': 'load', 'slot': 0})
        after = registry()
        check('Native save/load retains corrected maps and Wait semantics',
              all(all(after[n][k] == rows[n][k]
                      for k in ('map', 'unused', 'in_party', 'schedule'))
                  for n in (40, 185, 217)))
        driver.execute({'cmd': 'exit'})
    except Exception as exc:
        report['error'] = str(exc)
        driver.failures += 1
    finally:
        report['result'] = driver.close()
        fixture = BASE/'fixtures'/a.run
        fixture.mkdir(parents=True, exist_ok=False)
        (fixture/'result.json').write_text(json.dumps(report, indent=2)+'\n')
        print(json.dumps({'result': report['result'], 'error': report.get('error')}))
    return int(bool(driver.failures))


if __name__ == '__main__':
    raise SystemExit(main())
