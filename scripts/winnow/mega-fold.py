#!/usr/bin/env python3
"""Deprecated name, kept one release: mega-fold.py is now mega-replay.py.
Running it runs mega-replay.py with the same arguments, after a note on stderr."""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if __name__ == "__main__":
    print("mega-fold.py is deprecated and goes away next release: use "
          "mega-replay.py (or wno.py mega-replay)", file=sys.stderr)
    sys.path.insert(0, HERE)
    sys.argv[0] = os.path.join(HERE, "mega-replay.py")
    runpy.run_path(sys.argv[0], run_name="__main__")
