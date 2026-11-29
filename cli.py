"""python cli.py data/sample.log"""
import argparse
import sys

from metrics import render, summarize
from parser import parse_lines


def main() -> None:
    ap = argparse.ArgumentParser(description="Summarize structured application logs")
    ap.add_argument("path", help="log file, or - for stdin")
    args = ap.parse_args()

    if args.path == "-":
        lines = sys.stdin
    else:
        lines = open(args.path, encoding="utf-8")
    records, bad = parse_lines(lines)
    print(render(summarize(records, bad)))


if __name__ == "__main__":
    main()
