"""Cached Plex DLNA URLs that 404 must be dropped and re-browsed."""
import asyncio
from types import SimpleNamespace

from plex import url_resolver as url_resolver_mod
from plex.dlna_browser import DlnaItem
from plex.dlna_stream_cache import StreamCacheEntry
from plex.url_resolver import UrlResolver
from utils import g

OLD_URL = "http://pms.example:32469/object/oldobj/file.flac?ratingKey=26325"
NEW_URL = "http://pms.example:32469/object/newobj/file.flac"

TRACK = SimpleNamespace(
    ratingKey="26325",
    title="Somersault",
    parentTitle="Album",
    grandparentTitle="Artist",
)


class _FakeResponse:
    def __init__(self, status):
        self.status = status

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


class _FakeHttp:
    def __init__(self, statuses):
        self.statuses = statuses
        self.probed = []

    def get(self, url, **kwargs):
        self.probed.append((url, kwargs.get("headers")))
        return _FakeResponse(self.statuses.get(url, 206))


def _resolver(monkeypatch, statuses):
    resolver = UrlResolver("http://pms.example:32469/DeviceDescription.xml")
    resolver._musique_id = "musique"
    resolver._cache["26325"] = StreamCacheEntry.from_track(TRACK, OLD_URL, object_id="oldobj")
    resolver._object_to_rating["oldobj"] = "26325"
    http = _FakeHttp(statuses)
    monkeypatch.setattr(g, "http", http)
    return resolver, http


def test_stream_cache_hit_404_is_dropped_and_rebrowsed(monkeypatch):
    resolver, http = _resolver(monkeypatch, {OLD_URL: 404})
    picks = []

    async def fake_pick(track, album_title, artist):
        picks.append(track.ratingKey)
        return DlnaItem(object_id="newobj", title="Somersault", is_container=False, url=NEW_URL)

    monkeypatch.setattr(resolver, "_pick_album_track", fake_pick)

    url = asyncio.run(resolver.resolve_stream_url(TRACK))

    assert http.probed == [(OLD_URL, {"Range": "bytes=0-0"})]
    assert picks == ["26325"]
    assert "/object/newobj/" in url
    assert resolver._cache["26325"].object_id == "newobj"
    assert "oldobj" not in resolver._object_to_rating
    assert resolver._object_to_rating["newobj"] == "26325"


def test_stream_cache_hit_alive_is_reused(monkeypatch):
    resolver, _http = _resolver(monkeypatch, {OLD_URL: 206})

    async def fail_pick(*_args):
        raise AssertionError("live cache hit must not browse")

    monkeypatch.setattr(resolver, "_pick_album_track", fail_pick)

    assert asyncio.run(resolver.resolve_stream_url(TRACK)) == OLD_URL


def test_track_didl_cache_404_is_dropped_and_rebrowsed(monkeypatch):
    resolver, _http = _resolver(monkeypatch, {OLD_URL: 404})
    escaped_old = OLD_URL.replace("&", "&amp;")
    resolver._didl_cache["track:26325"] = f"<DIDL-Lite><item><res>{escaped_old}</res></item></DIDL-Lite>"

    async def fake_find(_browser, _musique, _album, _title, *, artist=None):
        return DlnaItem(object_id="newobj", title="Somersault", is_container=False, url=NEW_URL)

    async def fake_browse_didl(object_id):
        assert object_id == "newobj"
        return f"<DIDL-Lite><item><res>{NEW_URL}</res></item></DIDL-Lite>"

    monkeypatch.setattr(url_resolver_mod, "find_track_in_album", fake_find)
    monkeypatch.setattr(resolver._browser, "browse_object_didl", fake_browse_didl)

    didl = asyncio.run(resolver.resolve_didl(TRACK, media_kind="track"))

    assert "/object/newobj/" in didl
    assert "oldobj" not in resolver._didl_cache["track:26325"]
    assert "26325" not in resolver._cache
