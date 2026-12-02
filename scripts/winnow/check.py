#!/usr/bin/env python3
"""winnow check: validate a delta log (.wno).

Replays the log (replay.py), then reports what's wrong with it: dangling
references, undeclared terms, unknown ops/frames/edge types, duplicate adds
(errors), and off-spec statuses or relation-signature mismatches (warnings,
advisory). Exit status 0 when there are no errors, 1 when there are.

Usage:
    python3 check.py LOG.wno            # validation report
    python3 check.py LOG.wno --upto N   # check the first N deltas only

The report is the one to hand back to a model in a fix pass (spec §9).
"""
import sys

from replay import load, flag_value


def gaps(g):
    """Undeclared terms and dangling refs, as report lines (validate() first)."""
    out = []
    undecl = g.undeclared_terms()
    dangles = [e for e in g.errors if "dangling" in e]
    if undecl or dangles:
        out.append(f"gaps           : {len(undecl)} undeclared term(s), "
                   f"{len(dangles)} dangling ref(s)")
        if undecl:
            out.append(f"  terms  : {', '.join(undecl)}")
        for d in dangles:
            out.append(f"  ref    : {d}")
        if g.meta.get("receives"):
            out.append("  (likely inherited from declared ancestors)")
    return out


def report(g):
    """The validation report for a replayed graph; validates it first."""
    errs = g.validate()
    out = gaps(g)
    out.append("validation     : " + ("OK" if not errs else f"{len(errs)} problem(s)"))
    out += [f"  ! {e}" for e in errs]
    if g.warnings:
        out.append(f"warnings        : {len(g.warnings)}")
        out += [f"  ! {w}" for w in g.warnings]
    return "\n".join(out)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        sys.exit(2)
    upto = flag_value(argv, "--upto")
    g = load(argv[0], int(upto) if upto is not None else None)
    print(report(g))
    sys.exit(1 if g.errors else 0)


if __name__ == "__main__":
    main()
