"""Från parsade evenemang till kalenderposter och .ics."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, time

from icalendar import Calendar, Event, vDuration

from . import config
from .config import Arena, arena_by_text
from .parse import EventPage, Slot


@dataclass
class Entry:
    uid: str
    start: datetime  # UTC, början på parkeringsvarningen
    end: datetime  # UTC
    event_start: datetime  # UTC, första starttid (antagen om okänd)
    arena: Arena
    title: str
    url: str
    time_known: bool
    starts_text: str

    @property
    def summary(self) -> str:
        return f"{self.arena.emoji} {self.arena.label} – {self.title} ({self.arena.name})"

    @property
    def description(self) -> str:
        return "\n".join([
            self.title,
            f"Arena: {self.arena.name}",
            self.starts_text,
            self.url,
        ])


def to_utc(day: date, t: time) -> datetime:
    """Lokal tid i Stockholm -> UTC (sommartid hanteras av zoneinfo)."""
    return datetime.combine(day, t, tzinfo=config.TZ).astimezone(UTC)


def make_uid(url: str, day: date, suffix: str = "") -> str:
    digest = hashlib.sha1(f"{url}|{day.isoformat()}{suffix}".encode()).hexdigest()[:20]
    return f"{digest}@{config.UID_DOMAIN}"


def _fmt(t: time) -> str:
    return t.strftime("%H:%M")


def entries_for_event(page: EventPage, arena: Arena) -> list[Entry]:
    """En post per datum (och arena). Flera starttider samma dag slås ihop till en post
    från första start minus HOURS_BEFORE till sista start plus HOURS_AFTER."""
    entries: list[Entry] = []
    for ev_day in page.days:
        groups: dict[str, tuple[Arena, list[Slot]]] = {}
        for slot in ev_day.slots:
            slot_arena = (arena_by_text(slot.venue) if slot.venue else None) or arena
            groups.setdefault(slot_arena.key, (slot_arena, []))[1].append(slot)

        for slot_arena, slots in groups.values():
            known = sorted({s.start for s in slots if s.start is not None})
            doors_only = all(s.doors_only for s in slots)
            if known:
                first, last = known[0], known[-1]
                times = ", ".join(_fmt(t) for t in known)
                if doors_only:
                    starts_text = f"Insläpp: {times} (starttid ej publicerad)"
                else:
                    starts_text = f"Starttid: {times}" if len(known) == 1 else f"Starttider: {times}"
            else:
                first = last = config.DEFAULT_START
                starts_text = f"Starttid ej publicerad (antar {_fmt(config.DEFAULT_START)})"

            labels = list(dict.fromkeys(s.label for s in slots if s.label))
            title = page.title + (f": {' / '.join(labels)}" if labels else "")
            suffix = "" if slot_arena.key == arena.key else f"|{slot_arena.key}"
            first_utc = to_utc(ev_day.day, first)
            entries.append(Entry(
                uid=make_uid(page.url, ev_day.day, suffix),
                start=first_utc - config.HOURS_BEFORE,
                end=to_utc(ev_day.day, last) + config.HOURS_AFTER,
                event_start=first_utc,
                arena=slot_arena,
                title=title,
                url=page.url,
                time_known=bool(known),
                starts_text=starts_text,
            ))
    return entries


def _rank(e: Entry) -> tuple:
    # Vid dubbletter: behåll posten med känd tid, sedan den mest beskrivande titeln.
    return (e.time_known, len(e.title))


def finalize(entries: list[Entry], now: datetime | None = None) -> list[Entry]:
    """Ta bort gamla poster och dubbletter, sortera."""
    now = now or datetime.now(UTC)
    cutoff = now - config.KEEP_PAST
    best: dict[str, Entry] = {}
    for e in entries:
        if e.end < cutoff:
            continue
        if e.uid not in best or _rank(e) > _rank(best[e.uid]):
            best[e.uid] = e
    # Samma match kan stå på två arenors sajter (t.ex. AIK på Hovet-sajten men i Avicii
    # Arena). Samma arena + samma dag + samma (antagna) starttid räknas som dubblett.
    by_slot: dict[tuple, Entry] = {}
    for e in best.values():
        key = (e.arena.key, e.event_start)
        if key not in by_slot or _rank(e) > _rank(by_slot[key]):
            by_slot[key] = e
    return sorted(by_slot.values(), key=lambda e: (e.start, e.arena.key, e.title))


def build_calendar(entries: list[Entry], now: datetime | None = None) -> bytes:
    now = (now or datetime.now(UTC)).replace(microsecond=0)
    cal = Calendar()
    cal.add("prodid", "-//globen-parkering//Parkering Globen//SV")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", config.CALENDAR_NAME)
    cal.add("x-wr-caldesc", "Parkeringsvarningar för evenemang i Globenområdet")
    cal.add("refresh-interval", vDuration.from_ical(config.REFRESH_INTERVAL),
            parameters={"VALUE": "DURATION"})
    cal.add("x-published-ttl", config.REFRESH_INTERVAL)
    for e in entries:
        ev = Event()
        ev.add("uid", e.uid)
        ev.add("dtstamp", now)
        ev.add("dtstart", e.start)
        ev.add("dtend", e.end)
        ev.add("summary", e.summary)
        ev.add("description", e.description)
        ev.add("location", e.arena.name)
        ev.add("url", e.url)
        ev.add("transp", "TRANSPARENT")
        cal.add_component(ev)
    return cal.to_ical()


def _without_dtstamp(ics: bytes) -> bytes:
    return b"\n".join(line for line in ics.splitlines() if not line.startswith(b"DTSTAMP"))


def same_content(a: bytes, b: bytes) -> bool:
    """Jämför två kalendrar utan hänsyn till DTSTAMP (som ändras vid varje körning)."""
    return _without_dtstamp(a) == _without_dtstamp(b)
