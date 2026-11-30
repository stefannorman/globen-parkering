"""Parsning av Stockholm Lives evenemangssidor (samma WordPress-tema på alla arenor)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, time
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "januari": 1, "februari": 2, "mars": 3, "maj": 5, "juni": 6, "juli": 7,
    "augusti": 8, "oktober": 10,
}
_MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
# "12 December 2026" / "Saturday 12 December 2026" / "lördag 12 december 2026"
_DMY = re.compile(rf"\b(\d{{1,2}})\.?\s+({_MONTH_RE})\s+(\d{{4}})\b", re.I)
# "December 27, 2026"
_MDY = re.compile(rf"\b({_MONTH_RE})\s+(\d{{1,2}}),?\s+(\d{{4}})\b", re.I)
_TIME = re.compile(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b")

# Evenemangslänkar: /en/events/<kategori>/<slug>/ eller /en/evenemang/sport/<slug>/
_EVENT_PATH = re.compile(r"^/(?:en/)?(?:events|evenemang)/[^/]+/[^/]+/?$")
# Poster i "Dates & times" som inte är själva starten.
_DOORS = re.compile(r"entrance|doors|insläpp|portarna|gates", re.I)
_START_WORDS = re.compile(
    r"^\s*(show|match|game|concert|gala|event|the gala|konsert|föreställning)?\s*"
    r"(starts?|start|begins?|börjar)\b[\s:–-]*", re.I)
_TBC = re.compile(r"\b(TBC|TBA)\b", re.I)
_PAREN = re.compile(r"\(([^)]*)\)")


@dataclass
class ListingItem:
    url: str
    date_text: str = ""
    venue_text: str = ""


@dataclass
class Slot:
    """En starttid (eller okänd starttid) inom ett datum."""
    start: time | None
    label: str | None = None  # t.ex. "AIK – Nybro Vikings"
    venue: str | None = None  # t.ex. "Avicii Arena" om matchen flyttats
    doors_only: bool = False  # tiden är insläpp, inte start


@dataclass
class EventDay:
    day: date
    slots: list[Slot] = field(default_factory=list)


@dataclass
class EventPage:
    url: str
    title: str
    days: list[EventDay]
    has_showings: bool
    date_text: str = ""  # datumtext från sidan när "Dates & times" saknas


def _soup(html: str | bytes) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def find_dates(text: str) -> list[date]:
    """Alla datum som nämns i en text, i ordning."""
    text = _clean(text)
    found: list[tuple[int, date]] = []
    for m in _DMY.finditer(text):
        d, mon, y = int(m[1]), MONTHS[m[2].lower()], int(m[3])
        found.append((m.start(), date(y, mon, d)))
    for m in _MDY.finditer(text):
        mon, d, y = MONTHS[m[1].lower()], int(m[2]), int(m[3])
        found.append((m.start(), date(y, mon, d)))
    return [d for _, d in sorted(found)]


def parse_single_date(text: str) -> date | None:
    """Ett enstaka datum, eller None om texten är tom eller ett datumintervall."""
    dates = find_dates(text)
    return dates[0] if len(dates) == 1 else None


def parse_time(text: str) -> time | None:
    """"19:30" -> 19:30. "00:00" betyder i praktiken "ej publicerad" och ger None."""
    m = _TIME.search(text or "")
    if not m:
        return None
    t = time(int(m[1]), int(m[2]))
    return None if t == time(0, 0) else t


def parse_listing(html: str | bytes, base_url: str) -> list[ListingItem]:
    """Länkar till evenemangssidor från en arenas listsida."""
    soup = _soup(html)
    host = urlparse(base_url).netloc
    items: dict[str, ListingItem] = {}

    def add(href: str, card: Tag | None) -> None:
        url = urljoin(base_url, href.strip())
        p = urlparse(url)
        if p.netloc != host or p.path.rstrip("/").endswith("/premiumexperience"):
            return
        if not _EVENT_PATH.match(p.path):
            return
        url = f"{p.scheme}://{p.netloc}{p.path if p.path.endswith('/') else p.path + '/'}"
        if url in items:
            return
        item = ListingItem(url)
        if card is not None:
            if (el := card.select_one(".dates")) is not None:
                item.date_text = _clean(el.get_text(" "))
            if (el := card.select_one(".card-button-text-content")) is not None:
                item.venue_text = _clean(el.get_text(" "))
        items[url] = item

    for card in soup.select(".card-event"):
        if (a := card.select_one("a.card-event-link[href]")) is not None:
            add(a["href"], card)
    if not items:  # reserv om kortens markup ändras
        for a in soup.select("a[href]"):
            add(a["href"], None)
    return list(items.values())


def _title(soup: BeautifulSoup) -> str:
    og = soup.find("meta", property="og:title")
    if og and og.get("content", "").strip():
        title = og["content"]
    elif (h1 := soup.find("h1")) is not None:
        title = h1.get_text(" ")
    else:
        title = soup.title.get_text(" ") if soup.title else ""
    title = _clean(title)
    # og:title kan ha suffix som "| Avicii Arena"
    return re.split(r"\s+[|]\s+", title)[0]


def _showings(soup: BeautifulSoup) -> Tag | None:
    if (el := soup.select_one(".showings")) is not None:
        return el
    for h in soup.find_all(["h2", "h3", "h4"]):
        if re.search(r"dates\s*&\s*times|datum\s*&\s*tider", h.get_text(" "), re.I):
            return h.parent
    return None


def _slot(desc: str, time_text: str) -> Slot:
    desc = _clean(desc)
    venue = None
    for inner in _PAREN.findall(desc):
        venue = inner.strip()
    label = _PAREN.sub("", desc)
    label = _clean(_TBC.sub("", label)).replace(" - ", " – ")
    doors = bool(_DOORS.search(label))
    # "Show starts" / "Match start: Sweden – Finland" -> generisk eller "Sweden – Finland"
    m = _START_WORDS.match(label)
    if m:
        label = label[m.end():].strip()
        if not re.search(r"\s[–-]\s|\bvs\.?\b", label):
            label = ""  # t.ex. "Show starts - Show 2", "Match start women's final"
    if doors:
        label = ""
    return Slot(start=parse_time(time_text), label=label or None, venue=venue, doors_only=doors)


def _parse_showings(showings: Tag) -> list[EventDay]:
    days: dict[date, EventDay] = {}
    for li in showings.select("li"):
        date_el = li.select_one(".date") or li
        day = parse_single_date(date_el.get_text(" "))
        if day is None:
            continue
        slots: list[Slot] = []
        for item in li.select(".item"):
            desc = item.select_one(".desc")
            tm = item.select_one(".time")
            slots.append(_slot(desc.get_text(" ") if desc else "",
                               tm.get_text(" ") if tm else item.get_text(" ")))
        starts = [s for s in slots if not s.doors_only]
        if not starts and slots:
            starts = slots  # bara insläppstider: använd dem
        if not starts:
            starts = [Slot(None)]
        days.setdefault(day, EventDay(day)).slots.extend(starts)
    return sorted(days.values(), key=lambda d: d.day)


def _aside_date_text(soup: BeautifulSoup) -> str:
    for item in soup.select(".aside-item"):
        name = item.select_one(".aside-item-name")
        value = item.select_one(".aside-item-value")
        if name and value and re.match(r"\s*(date|datum)\b", name.get_text(), re.I):
            return _clean(value.get_text(" "))
    return ""


def parse_event(html: str | bytes, url: str, fallback_date_text: str = "") -> EventPage:
    """Datum och starttider från en evenemangssida.

    - Med "Dates & times": en EventDay per datum, med alla starttider.
    - Utan: ett enstaka datum (från sidan eller listsidan) ger en dag med okänd tid.
      Ett datumintervall utan enskilda datum ger inga dagar.
    """
    soup = _soup(html)
    title = _title(soup)
    showings = _showings(soup)
    if showings is not None:
        days = _parse_showings(showings)
        if days:
            return EventPage(url, title, days, has_showings=True)
    date_text = _aside_date_text(soup) or fallback_date_text
    day = parse_single_date(date_text)
    days = [EventDay(day, [Slot(None)])] if day else []
    return EventPage(url, title, days, has_showings=False, date_text=date_text)
