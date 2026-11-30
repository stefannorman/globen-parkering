from datetime import UTC, date, datetime, time
from pathlib import Path

from icalendar import Calendar

from globen import config
from globen.config import ARENAS
from globen.ics import build_calendar, entries_for_event, finalize, same_content, to_utc
from globen.parse import EventDay, EventPage, Slot, parse_event

FIX = Path(__file__).parent / "fixtures"
AVICII, ARENA3, HOVET, ANNEXET = ARENAS
NOW = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def page(days, title="Testevent", url="https://aviciiarena.se/en/events/music-show/test/"):
    return EventPage(url, title, days, has_showings=True)


def test_utc_winter_time():
    # CET = UTC+1
    assert to_utc(date(2026, 12, 12), time(19, 30)) == datetime(2026, 12, 12, 18, 30, tzinfo=UTC)


def test_utc_summer_time():
    # CEST = UTC+2
    assert to_utc(date(2027, 6, 12), time(20, 0)) == datetime(2027, 6, 12, 18, 0, tzinfo=UTC)


def test_window_across_dst_change():
    # Sommartid börjar 28 mars 2027 kl 02:00. Fönstret räknas i verklig tid.
    [e] = entries_for_event(page([EventDay(date(2027, 3, 28), [Slot(time(19, 0))])]), AVICII)
    assert e.start == datetime(2027, 3, 28, 15, 0, tzinfo=UTC)
    assert e.end == datetime(2027, 3, 28, 21, 0, tzinfo=UTC)


def test_concert_entry():
    p = parse_event((FIX / "avicii_aespa.html").read_bytes(),
                    "https://aviciiarena.se/en/events/music-show/aespa/")
    [e] = entries_for_event(p, AVICII)
    assert e.summary == "🔴 Svårt att parkera – aespa (Avicii Arena)"
    assert e.start == datetime(2027, 1, 22, 17, 0, tzinfo=UTC)  # 20:00 CET - 2 h
    assert e.end == datetime(2027, 1, 22, 23, 0, tzinfo=UTC)  # 20:00 CET + 4 h
    assert "Starttid: 20:00" in e.description
    assert "https://aviciiarena.se/en/events/music-show/aespa/" in e.description


def test_missing_time_defaults_to_1900():
    [e] = entries_for_event(page([EventDay(date(2026, 12, 27), [Slot(None)])]), HOVET)
    assert e.event_start == to_utc(date(2026, 12, 27), time(19, 0))
    assert "Starttid ej publicerad (antar 19:00)" in e.description
    assert e.summary.startswith("🟠 Trångt att parkera – ")


def test_annexet_level():
    [e] = entries_for_event(page([EventDay(date(2027, 1, 1), [Slot(time(20, 0))])]), ANNEXET)
    assert e.summary == "🟡 Lite trångt att parkera – Testevent (Annexet)"


def test_season_entries_and_venue_override():
    p = parse_event((FIX / "hovet_aik_hockey.html").read_bytes(),
                    "https://hovetarena.se/en/events/sport/aik-hockey/")
    entries = entries_for_event(p, HOVET)
    assert len(entries) == 15
    assert entries[0].summary == "🟠 Trångt att parkera – AIK Hockey: AIK – Nybro Vikings (Hovet)"
    leksand = next(e for e in entries if "Leksands" in e.title)
    assert leksand.arena is AVICII
    assert leksand.summary.startswith("🔴 Svårt att parkera")


def test_several_shows_same_day_merge():
    p = parse_event((FIX / "annexet_leif_billy.html").read_bytes(),
                    "https://annexet.se/en/events/comedy-talks/leif-billy/")
    e = next(e for e in entries_for_event(p, ANNEXET) if e.event_start.date() == date(2027, 10, 1))
    assert e.start == to_utc(date(2027, 10, 1), time(15, 0))
    assert e.end == to_utc(date(2027, 10, 1), time(20, 0)) + config.HOURS_AFTER
    assert "Starttider: 17:00, 20:00" in e.description


def test_uid_is_stable():
    d = [EventDay(date(2027, 1, 1), [Slot(time(20, 0))])]
    a = entries_for_event(page(d), AVICII)[0].uid
    d2 = [EventDay(date(2027, 1, 1), [Slot(time(19, 0))])]  # ny tid, samma uid
    assert entries_for_event(page(d2), AVICII)[0].uid == a
    d3 = [EventDay(date(2027, 1, 2), [Slot(time(20, 0))])]
    assert entries_for_event(page(d3), AVICII)[0].uid != a


def test_finalize_drops_old_dedups_and_sorts():
    old = entries_for_event(page([EventDay(date(2026, 11, 28), [Slot(time(19, 0))])],
                                 title="Gammal"), AVICII)
    recent = entries_for_event(page([EventDay(date(2026, 11, 29), [Slot(time(19, 0))])],
                                    title="Igår"), AVICII)
    later = entries_for_event(page([EventDay(date(2027, 2, 2), [Slot(time(19, 0))])],
                                   title="Senare"), AVICII)
    soon = entries_for_event(page([EventDay(date(2026, 12, 5), [Slot(time(16, 0))])],
                                  title="Snart"), ARENA3)
    # Samma match från två sajter: Hovet-sajten (match i Avicii Arena, utan tid) och
    # Avicii-sajten (utan tid) -> en post.
    hovet_copy = entries_for_event(
        page([EventDay(date(2027, 2, 1), [Slot(None, "AIK – Leksands IF", "Avicii Arena")])],
             title="AIK Hockey", url="https://hovetarena.se/en/events/sport/aik-hockey/"), HOVET)
    avicii_copy = entries_for_event(
        page([EventDay(date(2027, 2, 1), [Slot(None)])], title="AIK Hockey",
             url="https://aviciiarena.se/en/events/sport/aik-hockey/"), AVICII)
    result = finalize(later + old + soon + recent + later + hovet_copy + avicii_copy, now=NOW)
    titles = [e.title for e in result]
    assert "Gammal" not in titles
    assert titles[:3] == ["Igår", "Snart", "AIK Hockey: AIK – Leksands IF"]
    assert titles.count("Senare") == 1
    assert len(result) == 4


def test_calendar_output():
    entries = finalize(entries_for_event(
        page([EventDay(date(2027, 6, 12), [Slot(time(20, 0))])], title="Sommar, konsert; test"),
        ARENA3), now=NOW)
    ics = build_calendar(entries, now=NOW)
    text = ics.decode()
    assert "X-WR-CALNAME:Parkering Globen" in text
    assert "REFRESH-INTERVAL;VALUE=DURATION:PT12H" in text
    assert "DTSTART:20270612T160000Z" in text
    assert "DTEND:20270612T220000Z" in text
    assert "TRANSP:TRANSPARENT" in text
    assert "\r\n" in text
    cal = Calendar.from_ical(ics)
    [ev] = cal.walk("VEVENT")
    assert str(ev["summary"]) == "🔴 Svårt att parkera – Sommar, konsert; test (3Arena)"
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))


def test_same_content_ignores_dtstamp():
    entries = finalize(entries_for_event(
        page([EventDay(date(2027, 6, 12), [Slot(time(20, 0))])]), AVICII), now=NOW)
    a = build_calendar(entries, now=NOW)
    b = build_calendar(entries, now=datetime(2026, 12, 1, tzinfo=UTC))
    assert a != b
    assert same_content(a, b)


def test_constants():
    assert config.HOURS_BEFORE.total_seconds() == 2 * 3600
    assert config.HOURS_AFTER.total_seconds() == 4 * 3600
