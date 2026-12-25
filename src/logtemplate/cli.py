from __future__ import annotations

import argparse
import sys

from . import __version__
from .experiment import run
from .parsers import mask


def main(argv=None):
    ap = argparse.ArgumentParser(prog="logtemplate", description="Log template normalisation")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("benchmark", help="score the parsers on LogHub-2k")
    b.add_argument("--loghub", default=None, help="local clone of github.com/logpai/loghub (default: download)")
    b.add_argument("--out", default="results")
    b.add_argument("--figures", default="figures")
    sub.add_parser("mask", help="mask variables in log lines read from stdin")
    a = ap.parse_args(argv)
    if a.cmd == "benchmark":
        run(a.out, a.loghub, a.figures)
        print(open(f"{a.out}/summary.md").read())
    else:
        for line in sys.stdin:
            print(mask(line.rstrip("\n")))


if __name__ == "__main__":
    main()
