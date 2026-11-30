import build
from globen.config import ARENAS
from globen.scrape import ArenaResult


def test_no_events_exits_nonzero_and_keeps_file(tmp_path, monkeypatch):
    out = tmp_path / "globen.ics"
    out.write_bytes(b"BEFINTLIG")
    monkeypatch.setattr(build, "collect", lambda: [ArenaResult(a, ok=False) for a in ARENAS])
    assert build.main(["-o", str(out)]) == 1
    assert out.read_bytes() == b"BEFINTLIG"
