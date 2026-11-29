"""Command line: python -m sales_insights {prepare,build} ...

    prepare  clean a sales export into cleaned.csv (+ cleaning_report.md)
    build    turn cleaned.csv into the self-contained dashboard HTML
"""
import argparse
import sys

from . import build, prepare
from .prepare import PrepareError


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')  # product names in any language print on Windows too
    ap = argparse.ArgumentParser(prog='python -m sales_insights', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    for name, module, help_text in [('prepare', prepare, 'clean a sales export'),
                                    ('build', build, 'build the dashboard from a cleaned CSV')]:
        p = sub.add_parser(name, help=help_text, description=module.__doc__,
                           formatter_class=argparse.RawDescriptionHelpFormatter)
        module.add_arguments(p)
        p.set_defaults(run=module.run)
    args = ap.parse_args(argv)
    try:
        args.run(args)
    except (PrepareError, FileNotFoundError) as e:
        print(f'error: {e}', file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
