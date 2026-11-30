"""Inställningar för kalendern. Ändra här för att justera beteendet."""

from dataclasses import dataclass
from datetime import time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Stockholm")

# Kalenderposten löper från HOURS_BEFORE före start till HOURS_AFTER efter start.
HOURS_BEFORE = timedelta(hours=2)
HOURS_AFTER = timedelta(hours=4)

# Används när evenemangssidan saknar starttid.
DEFAULT_START = time(19, 0)

# Poster som slutade för mer än så här länge sedan tas bort.
KEEP_PAST = timedelta(days=1)

# Nätverk: var snäll mot servern.
MAX_WORKERS = 4
TIMEOUT = (10, 30)  # (connect, read) sekunder
USER_AGENT = "globen-parkering/1.0 (+https://github.com/stefannorman/globen-parkering)"

CALENDAR_NAME = "Parkering Globen"
REFRESH_INTERVAL = "PT12H"
UID_DOMAIN = "globen-parkering"
OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "globen.ics"


@dataclass(frozen=True)
class Arena:
    key: str
    name: str
    list_url: str
    emoji: str
    label: str
    aliases: tuple[str, ...] = ()

    def matches(self, text: str) -> bool:
        t = text.casefold()
        return any(a.casefold() in t for a in (self.name, *self.aliases))


ARENAS: tuple[Arena, ...] = (
    Arena("avicii", "Avicii Arena", "https://aviciiarena.se/en/events/",
          "🔴", "Svårt att parkera", ("Globen", "Ericsson Globe")),
    Arena("3arena", "3Arena", "https://3arena.se/en/events/",
          "🔴", "Svårt att parkera", ("3 Arena", "Tele2 Arena", "Strawberry Arena")),
    Arena("hovet", "Hovet", "https://hovetarena.se/en/events/",
          "🟠", "Trångt att parkera", ("Hovet Arena",)),
    Arena("annexet", "Annexet", "https://annexet.se/en/events/",
          "🟡", "Lite trångt att parkera"),
)


def arena_by_text(text: str) -> Arena | None:
    """Hitta en arena som nämns i en text, t.ex. "AIK – Leksand (Avicii Arena)"."""
    for arena in ARENAS:
        if arena.matches(text):
            return arena
    return None
