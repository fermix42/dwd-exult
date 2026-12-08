"""Export actual converted maps through native Exult --buildmap, locally only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time
from xml.sax.saxutils import escape

from driver import BASE, EXE, child_environment
from partition_save_checks import archive_files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--map', dest='maps', type=int, choices=(0, 1), action='append', help='Limit a disposable native render to requested maps (default both)')
    parser.add_argument('--layer', choices=('roofed', 'roofless'), action='append', help='Limit native render layers (default both)')
    args = parser.parse_args()
    manifest = json.loads((args.candidate / 'candidate-manifest.json').read_text())
    patch = (args.candidate / 'patch').resolve()
    for name, digest in manifest['output_sha256'].items():
        if hashlib.sha256((patch / name).read_bytes()).hexdigest() != digest:
            raise ValueError('Candidate resource changed: ' + name)
    root = BASE / 'exports' / args.run
    root.mkdir(parents=True, exist_ok=False)
    archive = archive_files((patch / 'initgame.dat').read_bytes())
    report = {'classification': 'NATIVE_RENDER_EXPORT_NOT_GAMEPLAY_QUALIFICATION',
              'executable_sha256': hashlib.sha256(EXE.read_bytes()).hexdigest(),
              'candidate_manifest_sha256': hashlib.sha256((args.candidate / 'candidate-manifest.json').read_bytes()).hexdigest(), 'exports': []}
    for mapnum in args.maps or [0, 1]:
        for mode, roof in [('roofed', 0), ('roofless', 2)]:
            if args.layer and mode not in args.layer:
                continue
            run = root / f'map{mapnum:02d}-{mode}'
            run.mkdir(); (run / '.exult-test-run').write_text('Isolated native map export\n')
            (run / 'gamedat').mkdir(); (run / 'saves').mkdir()
            for name, payload in archive.items():
                if Path(name).name.startswith('u7ireg'):
                    destination = run / 'gamedat' / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(payload)
            cfg = f'''<config><disk><data_path>{escape(os.environ['EXULT_TEST_DATA_PATH'])}</data_path><game><serpentisle><path>{escape(os.environ['EXULT_TEST_SI_PATH'])}</path><mods>{escape((run/'mods').as_posix())}</mods><patch>{escape(patch.as_posix())}</patch><gamedat_path>{escape((run/'gamedat').as_posix())}</gamedat_path><savegame_path>{escape((run/'saves').as_posix())}</savegame_path></serpentisle></game></disk><gameplay><skip_splash>yes</skip_splash><skip_intro>yes</skip_intro></gameplay><video><fullscreen>no</fullscreen><scale>1</scale><scale_method>point</scale_method></video><audio><enabled>no</enabled></audio></config>'''
            (run / 'exult.cfg').write_text(cfg.replace('><', '>\n<'))
            command = [str(EXE), '--test-cli', '--test-run-dir', str(run), '-p', '--si', '--nomenu',
                       '-c', str(run/'exult.cfg'), '--buildmap', str(roof), '--mapnum', str(mapnum)]
            start = time.monotonic()
            with (run/'stdout.log').open('w') as out, (run/'stderr.log').open('w') as err:
                process = subprocess.Popen(command, cwd=run, env=child_environment(), stdin=subprocess.DEVNULL,
                    stdout=out, stderr=err, creationflags=subprocess.CREATE_NO_WINDOW)
                while process.poll() is None:
                    time.sleep(2)
            pieces = []
            for file in sorted((run/'saves').glob('u7map*.png')):
                payload = file.read_bytes()
                if payload[:8] != b'\x89PNG\r\n\x1a\n': raise ValueError('Invalid native PNG')
                width, height = struct.unpack_from('>II', payload, 16)
                pieces.append({'name': file.name, 'width': width, 'height': height,
                               'sha256': hashlib.sha256(payload).hexdigest()})
            complete = process.returncode == 0 and len(pieces) == 144 and all(p['width'] == p['height'] == 2048 for p in pieces)
            result = {'map': mapnum, 'mode': mode, 'exit_code': process.returncode,
                      'seconds': round(time.monotonic()-start, 2), 'complete': complete, 'pieces': pieces}
            report['exports'].append(result)
            (root/'export-manifest.json').write_text(json.dumps(report, indent=2)+'\n')
            print(json.dumps({k: v for k, v in result.items() if k != 'pieces'}), flush=True)
            if not complete: raise RuntimeError('Incomplete native export; inspect isolated logs')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
