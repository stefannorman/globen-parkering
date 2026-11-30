from datetime import date, time
from pathlib import Path

import pytest

from globen.parse import (find_dates, parse_event, parse_listing, parse_single_date,
                          parse_time)

FIX = Path(__file__).parent / "fixtures"


def load(name: str) -> bytes:
    return (FIX / name).read_bytes()


def test_concert_single_date_with_time():
    page = parse_event(load("avicii_aespa.html"),
                       "https://aviciiarena.se/en/events/music-show/aespa/")
    assert page.title == "aespa"
    assert page.has_showings
    assert [d.day for d in page.days] == [date(2027, 1, 22)]
    [slot] = page.days[0].slots
    assert slot.start == time(20, 0)
    assert slot.label is None


def test_hockey_season_many_dates():
    page = parse_event(load("hovet_aik_hockey.html"),
                       "https://hovetarena.se/en/events/sport/aik-hockey/")
    assert page.title == "AIK Hockey"
    assert len(page.days) == 15
    first = page.days[0]
    assert first.day == date(2026, 12, 2)
    assert first.slots[0].start == time(19, 0)
    assert first.slots[0].label == "AIK – Nybro Vikings"
    assert page.days[1].slots[0].start == time(14, 0)
    # Matchen som spelas i Avicii Arena, tid "00:00 TBC" = ej publicerad
    leksand = next(d for d in page.days if d.day == date(2026, 12, 27))
    assert leksand.slots[0].start is None
    assert leksand.slots[0].label == "AIK – Leksands IF"
    assert leksand.slots[0].venue == "Avicii Arena"


def test_football_match_3arena():
    page = parse_event(load("3arena_sweden_scotland.html"),
                       "https://3arena.se/en/events/sport/sweden-scotland/")
    assert page.title == "Sweden–Scotland"
    assert [d.day for d in page.days] == [date(2026, 12, 5)]
    assert page.days[0].slots[0].start == time(16, 0)


def test_several_shows_same_day():
    page = parse_event(load("annexet_leif_billy.html"),
                       "https://annexet.se/en/events/comedy-talks/leif-billy/")
    day = next(d for d in page.days if d.day == date(2027, 10, 1))
    assert [s.start for s in day.slots] == [time(17, 0), time(20, 0)]


def test_entrance_times_are_ignored():
    page = parse_event(load("avicii_disney_on_ice.html"),
                       "https://aviciiarena.se/en/events/music-show/disney-on-ice/")
    day = next(d for d in page.days if d.day == date(2027, 1, 8))
    assert [s.start for s in day.slots] == [time(15, 0), time(18, 30)]


def test_single_date_without_dates_and_times():
    page = parse_event(load("avicii_aik_hockey_single.html"),
                       "https://aviciiarena.se/en/events/sport/aik-hockey/")
    assert not page.has_showings
    assert [d.day for d in page.days] == [date(2026, 12, 27)]
    assert page.days[0].slots[0].start is None


def test_date_range_without_single_dates_is_skipped():
    html = load("avicii_aik_hockey_single.html").decode()
    assert "December 27, 2026" in html
    html = html.replace("December 27, 2026", "December 28, 2026 – March 6, 2027")
    page = parse_event(html, "https://aviciiarena.se/en/events/sport/aik-hockey/")
    assert page.days == []


def test_listing_links():
    items = parse_listing(load("hovet_events_list.html"), "https://hovetarena.se/en/events/")
    urls = [i.url for i in items]
    assert "https://hovetarena.se/en/events/sport/aik-hockey/" in urls
    assert not any(u.endswith("/premiumexperience/") for u in urls)
    # kategorisidor som /en/events/music-show/ ska inte med
    assert not any(u.rstrip("/").count("/") < 6 for u in urls)
    aik = next(i for i in items if i.url.endswith("/aik-hockey/"))
    assert aik.date_text == "December 2, 2026 – March 5, 2027"
    assert parse_single_date(aik.date_text) is None


@pytest.mark.parametrize("text,expected", [
    ("Saturday 12 December 2026", date(2026, 12, 12)),
    ("December 27, 2026", date(2026, 12, 27)),
    ("5 December 2026", date(2026, 12, 5)),
    ("lördag 12 december 2026", date(2026, 12, 12)),
    ("December 28, 2026 – March 6, 2027", None),
    ("", None),
])
def test_parse_single_date(text, expected):
    assert parse_single_date(text) == expected


def test_find_dates_range():
    assert find_dates("December 28, 2026 – March 6, 2027") == [date(2026, 12, 28),
                                                                date(2027, 3, 6)]


@pytest.mark.parametrize("text,expected", [
    ("19:30", time(19, 30)), ("kl. 20.00", time(20, 0)), ("00:00", None), ("TBA", None),
])
def test_parse_time(text, expected):
    assert parse_time(text) == expected
