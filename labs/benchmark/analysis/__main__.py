"""Read a paired analysis file or regenerate a scripted comparison from a verified pilot."""
import argparse
import json
from pathlib import Path
from .paired import analyze
from .sources import pilot, scripted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, help='verified pilot directory or paired JSON')
    parser.add_argument('--adapter', choices=('python', 'http'), default='python')
    args = parser.parse_args()
    try:
        data = (scripted(pilot(args.path), args.adapter) if args.path.is_dir()
                else json.loads(args.path.read_text(encoding='utf-8')))
        print(json.dumps(analyze(data), sort_keys=True, allow_nan=False, indent=2))
    except (ValueError, TypeError, OSError, KeyError, AttributeError, IndexError) as error:
        parser.error(f'Cannot analyze these records. Check the roster and evidence. {error}')


if __name__ == '__main__':
    main()
