#!/usr/bin/env python3
"""count.py FILE: print how many lines FILE has."""
import argparse
import sys


def count(path):
    with open(path, encoding="utf-8") as fh:
        return sum(1 for _ in fh)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file")
    a = p.parse_args(argv)
    sys.stdout.write(f"{count(a.file)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
