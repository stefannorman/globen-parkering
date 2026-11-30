"""Hämtning från arenornas sajter, med begränsad parallellitet."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from . import config
from .config import Arena
from .ics import Entry, entries_for_event
from .parse import ListingItem, parse_event, parse_listing

log = logging.getLogger(__name__)


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": config.USER_AGENT, "Accept-Language": "en,sv;q=0.8"})
    retry = Retry(total=2, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",), respect_retry_after_header=True)
    adapter = HTTPAdapter(max_retries=retry, pool_maxsize=config.MAX_WORKERS)
    s.mount("https://", adapter)
    s.mount("http://", adapter)
    return s


def fetch(session: requests.Session, url: str) -> bytes:
    r = session.get(url, timeout=config.TIMEOUT)
    r.raise_for_status()
    return r.content  # bytes: BeautifulSoup läser teckenkodningen från <meta charset>


@dataclass
class ArenaResult:
    arena: Arena
    ok: bool = True
    events: int = 0
    entries: list[Entry] = field(default_factory=list)


def collect(arenas: tuple[Arena, ...] = config.ARENAS) -> list[ArenaResult]:
    """Hämta alla arenor. Fel loggas som varningar; en trasig arena stoppar inte de andra."""
    session = make_session()
    results = {a.key: ArenaResult(a) for a in arenas}

    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool:
        listing_futs = {a.key: pool.submit(fetch, session, a.list_url) for a in arenas}
        jobs: list[tuple[Arena, ListingItem]] = []
        for a in arenas:
            try:
                items = parse_listing(listing_futs[a.key].result(), a.list_url)
            except Exception as exc:  # noqa: BLE001
                log.warning("%s: kunde inte hämta listsidan %s: %s", a.name, a.list_url, exc)
                results[a.key].ok = False
                continue
            if not items:
                log.warning("%s: inga evenemang hittades på %s", a.name, a.list_url)
            jobs += [(a, it) for it in items]

        page_futs = [(a, it, pool.submit(fetch, session, it.url)) for a, it in jobs]
        for a, it, fut in page_futs:
            try:
                page = parse_event(fut.result(), it.url, fallback_date_text=it.date_text)
            except Exception as exc:  # noqa: BLE001
                log.warning("%s: kunde inte läsa %s: %s", a.name, it.url, exc)
                continue
            if not page.days:
                log.info("%s: hoppar över %s (inga enskilda datum: %r)",
                         a.name, it.url, page.date_text or it.date_text)
                continue
            entries = entries_for_event(page, a)
            results[a.key].events += 1
            results[a.key].entries += entries
    return list(results.values())
