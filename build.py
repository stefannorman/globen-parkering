#!/usr/bin/env python3
"""Bygger docs/globen.ics med parkeringsvarningar för evenemang i Globenområdet."""

from __future__ import annotations

import argparse
import logging
import sys
from collections import Counter
from pathlib import Path

from globen import config
from globen.ics import build_calendar, finalize, same_content
from globen.scrape import collect

log = logging.getLogger("build")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", "--output", type=Path, default=config.OUTPUT)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(levelname)s %(message)s")
    log.setLevel(logging.INFO)

    results = collect()
    entries = finalize([e for r in results for e in r.entries])

    per_arena = Counter(e.arena.name for e in entries)
    for r in results:
        status = "OK" if r.ok else "FEL"
        log.info("%-13s %-3s %3d evenemangssidor, %3d kalenderposter",
                 r.arena.name, status, r.events, per_arena.get(r.arena.name, 0))

    if not entries:
        log.error("Inga evenemang hittades. Behåller befintlig kalender %s.", args.output)
        return 1

    ics = build_calendar(entries)
    if args.output.exists() and same_content(args.output.read_bytes(), ics):
        log.info("Ingen ändring i %s (%d poster).", args.output, len(entries))
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(".tmp")
    tmp.write_bytes(ics)
    tmp.replace(args.output)
    log.info("Skrev %d poster till %s.", len(entries), args.output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
