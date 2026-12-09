"""Read a private batch of local Exult issue reports; never upload anything."""
import argparse
import json
from pathlib import Path


def collect(root):
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError("Report directory does not exist: "+str(root))
    reports = []
    for path in sorted(root.glob('*/issue.json')):
        if not path.resolve().is_relative_to(root):
            raise ValueError('Report path escapes batch directory')
        row = json.loads(path.read_text(encoding='utf-8'))
        if row.get('schema') != 1:
            raise ValueError('Unsupported report schema: '+str(path))
        name = row.get('screenshot', '')
        if not name or Path(name).name != name:
            raise ValueError('Screenshot must be a local basename: '+str(path))
        image = (path.parent/name).resolve()
        if not image.is_relative_to(root) or not image.is_file():
            raise ValueError('Missing or unsafe screenshot: '+str(path))
        reports.append({**row, 'report_file': str(path), 'screenshot_file': str(image)})
    return reports


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('directory', type=Path)
    ap.add_argument('--output', type=Path, help='Optional private JSON batch index')
    args = ap.parse_args()
    data = json.dumps({'schema': 1, 'reports': collect(args.directory)}, indent=2, ensure_ascii=True)+'\n'
    if args.output:
        args.output.write_text(data, encoding='utf-8')
    else:
        print(data, end='')


if __name__ == '__main__':
    main()
