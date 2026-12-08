"""Copy a disposable CLI gamedat and explicitly set native fixture flags.

Controlled mechanism setup only: never evidence of natural quest progression.
No engine API or production runtime behavior is added.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from driver import BASE


def prepare(source, name, changes):
    source = Path(source).resolve()
    runs = (BASE/'runs').resolve()
    if source.name != 'gamedat' or not source.is_relative_to(runs) or not (source.parent/'.exult-test-run').is_file():
        raise ValueError('Source must be a marked disposable CLI gamedat')
    if any(p.is_symlink() for p in source.rglob('*')):
        raise ValueError('Fixture source must not contain symbolic links')
    if not name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in name):
        raise ValueError('Invalid fresh fixture name')
    original = (source/'flaginit').read_bytes()
    output = bytearray(original)
    for flag, value in changes.items():
        if not 0 <= flag < len(output) or value not in (0, 1):
            raise ValueError('Flag index/value outside native file')
        output[flag] = value
    target = runs/name
    target.mkdir(exist_ok=False)
    (target/'.exult-test-run').write_text('isolated controlled mechanism fixture\n')
    shutil.copytree(source, target/'gamedat')
    (target/'gamedat/flaginit').write_bytes(output)
    receipt = {'scope':'Controlled mechanism setup; not natural quest progression',
               'source_flaginit_sha256':hashlib.sha256(original).hexdigest(),
               'fixture_flaginit_sha256':hashlib.sha256(output).hexdigest(),
               'assigned_flags':[{'flag':k,'before':original[k],'after':v} for k,v in sorted(changes.items())],
               'source_unchanged':(source/'flaginit').read_bytes()==original}
    (target/'fixture-setup.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return target/'gamedat'


def actionable_edrin(gamedat):
    """Explicit function-test prerequisite; never a production actor correction."""
    path=gamedat/'npc.dat';original=path.read_bytes();data=bytearray(original)
    marker=b'Edrin\0'
    if data.count(marker)!=1:raise ValueError('Ambiguous native Edrin header')
    start=data.index(marker)-101
    if start<0 or int.from_bytes(data[start+8:start+10],'little')&0xfff!=0x410:
        raise ValueError('Native Edrin header contract differs')
    before=data[start+10]
    if before==0:data[start+10]=1
    elif before>127:raise ValueError('Unexpected negative Edrin health')
    path.write_bytes(data)
    (gamedat.parent/'actor-prerequisite.json').write_text(json.dumps({
        'scope':'Controlled mechanism prerequisite only, not a production fix',
        'npc':16,'health_before':before,'health_after':data[start+10],
        'reason':'Native zero health prevents patrol; compare function with an actionable actor',
        'before_sha256':hashlib.sha256(original).hexdigest(),
        'after_sha256':hashlib.sha256(data).hexdigest()},indent=2)+'\n')


def actionable_anti_sham(gamedat):
    """Disclosed Banes-vision prerequisite, confined to a disposable copy."""
    path = gamedat/'npc.dat'
    original = path.read_bytes()
    marker = b'Anti_Sham\0'
    if original.count(marker) != 1:
        raise ValueError('Ambiguous native Anti_Sham header')
    start = original.index(marker)-101
    if (start < 0 or int.from_bytes(original[start+29:start+31], 'little') != 264
            or int.from_bytes(original[start+8:start+10], 'little') & 0xfff != 0x13d):
        raise ValueError('Native Anti_Sham header contract differs')
    data = bytearray(original)
    before = data[start+10]
    if before == 0:
        data[start+10] = 1
    elif before > 127:
        raise ValueError('Unexpected negative actor health')
    path.write_bytes(data)
    (gamedat.parent/'actor-prerequisite.json').write_text(json.dumps({
        'scope': 'Controlled mechanism prerequisite, not a production correction',
        'npc': 264, 'health_before': before, 'health_after': data[start+10],
        'reason': 'Original zero-health camera actor cannot run its patrol',
        'before_sha256': hashlib.sha256(original).hexdigest(),
        'after_sha256': hashlib.sha256(data).hexdigest()}, indent=2)+'\n')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gamedat',type=Path,required=True)
    p.add_argument('--run',required=True)
    p.add_argument('--flag',action='append',default=[],help='Native flag index=value (decimal or 0x hex)')
    p.add_argument('--edrin-actionable',action='store_true',help='Explicitly give zero-health Edrin one health in the copied fixture')
    a=p.parse_args()
    changes={}
    for assignment in a.flag:
        key,value=assignment.split('=',1);changes[int(key,0)]=int(value,0)
    result=prepare(a.gamedat,a.run,changes)
    if a.edrin_actionable:actionable_edrin(result)
    print(result)
