"""Read a paired analysis file or regenerate a scripted comparison from a verified pilot."""
import argparse
import json
from pathlib import Path
from .paired import analyze
from .sources import combined
from winnilab.bundle import decode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path, help='verified pilot directory or paired JSON')
    parser.add_argument('--adapter', choices=('python', 'http'), default='python')
    parser.add_argument('--workflows', action='append', type=Path, default=[],
                        help='append verified business, personal or combined workload to a pilot')
    args = parser.parse_args()
    try:
        if args.path.is_dir():
            data = combined(args.path, args.workflows, args.adapter)
        elif args.workflows:
            parser.error('--workflows needs a pilot directory')
        else:
            data = decode(args.path.read_bytes())
        print(json.dumps(analyze(data), sort_keys=True, allow_nan=False, indent=2))
    except (ValueError, TypeError, OSError, KeyError, AttributeError, IndexError) as error:
        parser.error(f'Cannot analyze these records. Check the roster and evidence. {error}')


if __name__ == '__main__':
    main()
