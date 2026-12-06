"""Install a private development candidate into a fresh isolated application root."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
DLLS = ['SDL3.dll', 'libfluidsynth-3.dll', 'libpng16.dll', 'mt32emu-2.dll', 'ogg.dll',
        'vorbis.dll', 'vorbisenc.dll', 'vorbisfile.dll', 'z.dll']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ['candidate', 'output', 'game-path']:
        parser.add_argument('--'+key, type=Path, required=True)
    args = parser.parse_args()
    target = args.output.resolve()
    if target.exists() or not target.is_relative_to(ROOT/'test-output'):
        raise ValueError('Use a fresh isolated workspace test-output application root')
    candidate = args.candidate.resolve()
    manifest = json.loads((candidate/'candidate-manifest.json').read_text())
    for name, digest in manifest['output_sha256'].items():
        if hashlib.sha256((candidate/'patch'/name).read_bytes()).hexdigest() != digest:
            raise ValueError('Candidate changed: '+name)
    target.mkdir(parents=True)
    # Exactly the ordinary executable, its normal DLLs and required engine data.
    files = ['Exult.exe'] + DLLS + ['data/exult.flx', 'data/exult_bg.flx', 'data/exult_si.flx']
    for name in files:
        destination = target/name; destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/'build-playable'/name, destination)
    mod = target/'mods/serpentisle/sirdev'
    mod.mkdir(parents=True)
    shutil.copytree(candidate/'patch', mod/'patch')
    shutil.copyfile(candidate/'candidate-manifest.json', mod/'candidate-manifest.json')
    (mod.parent/'sirdev.cfg').write_text('''<mod_info>
 <display_string>Serpent Isle Restoration - Development Candidate</display_string>
 <required_version>1.7.0git</required_version>
 <patch>__MOD_PATH__/patch</patch>
 <show_display_string>yes</show_display_string>
</mod_info>
''')
    cfg = f'''<config><disk><data_path>data</data_path><game><serpentisle><path>{escape(args.game_path.resolve().as_posix())}</path><mods>mods/serpentisle</mods><gamedat_path>gamedat/serpentisle</gamedat_path><savegame_path>saves/serpentisle</savegame_path></serpentisle></game></disk><gameplay><skip_splash>yes</skip_splash><skip_intro>yes</skip_intro></gameplay><video><fullscreen>no</fullscreen><scale>2</scale><scale_method>point</scale_method><display><width>1280</width><height>960</height></display></video><audio><enabled>no</enabled></audio></config>'''
    (target/'exult.cfg').write_text(cfg.replace('><','>\n<'))
    (target/'Launch-Restoration.cmd').write_text('@echo off\r\n"%~dp0Exult.exe" -p --si --mod sirdev -c "%~dp0exult.cfg"\r\n')
    (target/'CANDIDATE.txt').write_text('Private Serpent Isle Restoration development candidate.\nNot campaign-qualified, release-ready or owner-accepted.\nLaunch-Restoration.cmd opens the normal engine and selected mod.\nAudio is disabled in this disposable review configuration.\nOriginal game resources are read-only inputs; saves/configuration belong beneath this root.\nDo not copy original or older partition saves here.\n')
    report = {'scope': 'Private isolated local installation, not a release', 'mod': 'sirdev',
        'candidate_manifest_sha256': hashlib.sha256((candidate/'candidate-manifest.json').read_bytes()).hexdigest(),
        'engine_runtime_sha256': {name: hashlib.sha256((target/name).read_bytes()).hexdigest() for name in files},
        'installed_patch_files': len(manifest['output_sha256']), 'audio': 'disabled; no listening acceptance implied'}
    (target/'installation-manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'installed_root': str(target), 'patch_files': report['installed_patch_files']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
