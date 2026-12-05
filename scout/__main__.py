"""founder-scout: find startup founders hiring their first engineers.

    python3 -m scout [--max-team 15] [--out DIR] [--skip-yc] [--skip-hn]

Public sources only (YC company pages, HN 'Who is hiring?'). Drafts nothing, sends nothing.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import hn, yc
from .report import hn_rows, write_csv, write_md, yc_rows

DEFAULT_MAX_TEAM = 15


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scout", description=__doc__.splitlines()[0])
    ap.add_argument("--max-team", type=int, default=DEFAULT_MAX_TEAM)
    ap.add_argument("--out", type=Path, default=Path.cwd() / "out")
    ap.add_argument("--skip-yc", action="store_true")
    ap.add_argument("--skip-hn", action="store_true")
    args = ap.parse_args(argv)
    if args.max_team < 1:
        ap.error("--max-team must be >= 1")

    log = lambda msg: print(msg, file=sys.stderr, flush=True)  # noqa: E731
    yc_leads = [] if args.skip_yc else yc.collect(args.max_team, log=log)
    hn_leads = [] if args.skip_hn else hn.collect(log=log)

    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(yc_rows(yc_leads) + hn_rows(hn_leads), args.out / "leads.csv")
    write_md(yc_leads, hn_leads, args.out / "leads.md")
    log(f"wrote {args.out / 'leads.csv'} and {args.out / 'leads.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
