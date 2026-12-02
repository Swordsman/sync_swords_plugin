#!/usr/bin/env python3
"""Deprecated name, kept one release: fold.py is now replay.py (log -> graph,
stats, snapshot) and check.py (validation). "Fold" kept getting conflated
with the views and with checking, so the word is retired (2026-12-02).

Importing this module re-exports everything in replay.py, with fold() as an
alias of replay(), so code that loads it keeps working. Running it prints
the old combined output (stats, then validation) with a note on stderr, and
still serves the old view flags (--frontier, --digest, --query, --hashes,
--concepts, --stale), each forwarding to its own script.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replay as _replay  # noqa: E402

globals().update({k: v for k, v in vars(_replay).items()
                  if not k.startswith("__") and k != "main"})
fold = _replay.replay

# Old view flags: flag -> the script that serves it now
_FORWARDED = {
    "--frontier": "frontier.py",
    "--digest": "digest.py",
    "--query": "query.py",
    "--hashes": "query.py --hashes",
    "--concepts": "query.py --concepts",
    "--stale": "query.py --stale",
}


def _forward(argv, g):
    """Serve a deprecated view flag; True if one was handled."""
    flag = next((f for f in _FORWARDED if f in argv), None)
    if not flag:
        return False
    target = _FORWARDED[flag]
    print(f"fold.py {flag} is deprecated and goes away next release: "
          f"use {target} (or wno.py {target.replace('.py', '')})",
          file=sys.stderr)
    import frontier
    import digest
    import query
    if flag == "--frontier":
        print(frontier.render(g))
    elif flag == "--digest":
        print(digest.render(g))
    elif flag == "--query":
        print(query.query(g, _replay.flag_value(argv, "--query", "")))
    elif flag == "--hashes":
        print(query.hashes(g))
    elif flag == "--concepts":
        print(query.concepts(g))
    elif flag == "--stale":
        n = _replay.flag_value(argv, "--stale")
        print(query.stale(g, int(n) if n and n.isdigit() else 3))
    return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    print("fold.py is deprecated and goes away next release: use replay.py "
          "(or wno.py replay) for the graph and stats, check.py (or wno.py "
          "check) for validation", file=sys.stderr)
    if not argv:
        print(__doc__)
        sys.exit(1)
    import check
    upto = _replay.flag_value(argv, "--upto")
    with open(argv[0]) as f:
        text = f.read()
    if "--yield-curve" in argv:
        print(_replay.yield_curve(text))
        return
    g = _replay.replay(text, int(upto) if upto is not None else None)
    rep = check.report(g)
    if _forward(argv, g):
        return
    print(g.stats())
    print(rep)
    if "--snapshot" in argv:
        print("\n; --- canonical snapshot ---")
        print(g.snapshot())


if __name__ == "__main__":
    main()
