"""playMedia UX: launch, duplicate retry, second album."""
from __future__ import annotations

import types

import pytest

from tests.fakes.plex import make_album_tracks
from tests.scenarios.conftest import attach_queue


@pytest.mark.asyncio
async def test_single_track_sends_play_now(sm6_adapter):
    tracks = make_album_tracks(count=1)
    attach_queue(sm6_adapter, tracks=tracks, container_key="/playQueues/10")

    await sm6_adapter.play_media(
        "/playQueues/10",
        key=tracks[0].key,
        offset=0,
    )

    labels = sm6_adapter._fake_sm6.labels()
    assert any(l == "QueueFolder" for l in labels)
    actions = [e.action for e in sm6_adapter._fake_sm6.journal if e.label == "QueueFolder"]
    assert actions == ["PLAY_NOW"]
    assert sm6_adapter._fake_sm6.transport == "PLAYING"
    assert sm6_adapter.state.state == "PLAYING"


@pytest.mark.asyncio
async def test_duplicate_play_media_ignored_while_playing(sm6_adapter):
    tracks = make_album_tracks(count=1)
    attach_queue(sm6_adapter, tracks=tracks, container_key="/playQueues/11")

    await sm6_adapter.play_media("/playQueues/11", key=tracks[0].key, offset=0)
    first_count = sm6_adapter._fake_sm6.labels().count("QueueFolder")

    await sm6_adapter.play_media("/playQueues/11", key=tracks[0].key, offset=0)
    assert sm6_adapter._fake_sm6.labels().count("QueueFolder") == first_count
    assert len(sm6_adapter._fake_sm6.playlist) == 1


@pytest.mark.asyncio
async def test_new_play_queue_is_not_treated_as_duplicate(sm6_adapter):
    tracks_a = make_album_tracks(count=1, start_key=900001)
    tracks_b = make_album_tracks(count=1, start_key=900011, album="Other Album")
    attach_queue(sm6_adapter, tracks=tracks_a, container_key="/playQueues/20")

    await sm6_adapter.play_media("/playQueues/20", key=tracks_a[0].key, offset=0)
    attach_queue(sm6_adapter, tracks=tracks_b, container_key="/playQueues/21")
    await sm6_adapter.play_media("/playQueues/21", key=tracks_b[0].key, offset=0)

    assert sm6_adapter._fake_sm6.labels().count("QueueFolder") == 2


@pytest.mark.asyncio
async def test_plex_play_replaces_leftover_sm6_playlist(sm6_adapter, monkeypatch):
    from plex.adapters import PlexDlnaAdapter

    monkeypatch.setattr(
        sm6_adapter,
        "_ensure_sm6_ready",
        types.MethodType(PlexDlnaAdapter._ensure_sm6_ready, sm6_adapter),
    )
    sm6_adapter._fake_sm6.playlist = ["leftover-1", "leftover-2"]
    sm6_adapter._fake_sm6.transport = "PLAYING"
    tracks = make_album_tracks(count=1, start_key=900021)
    attach_queue(sm6_adapter, tracks=tracks, container_key="/playQueues/22")

    await sm6_adapter.play_media("/playQueues/22", key=tracks[0].key, offset=0)

    assert sm6_adapter._fake_sm6.playlist == ["item-1"]
    labels = sm6_adapter._fake_sm6.labels()
    assert labels.index("DeleteAll") < labels.index("QueueFolder")


@pytest.mark.asyncio
async def test_mid_album_start_keeps_plex_selection_on_sm6_track(sm6_adapter, monkeypatch):
    """Plex local parity: full album queue, playback from track 5, SM6 at index 4."""
    from unittest.mock import AsyncMock, MagicMock

    from dlna.sm6_playlist import Sm6PlaylistEntry, Sm6PlaylistState
    from plex import url_resolver as url_resolver_mod

    tracks = make_album_tracks(count=6)
    queue = attach_queue(sm6_adapter, tracks=tracks, container_key="/playQueues/23", selected=4)
    sm6_adapter._fake_plex.fetch_album_tracks.side_effect = None
    sm6_adapter._fake_plex.fetch_album_tracks.return_value = tracks
    resolver = MagicMock()
    resolver.resolve_didl = AsyncMock(return_value="<DIDL-Lite><container id='album'/></DIDL-Lite>")
    resolver.resolve_stream_url = AsyncMock(
        return_value="http://192.168.50.99:32469/object/abc123/file.flac?ratingKey=900005"
    )
    monkeypatch.setattr(url_resolver_mod, "get_url_resolver", lambda: resolver)
    album = await sm6_adapter._fake_plex.fetch_metadata("/library/metadata/900100")

    await sm6_adapter._play_sm6_album_impl(album, plex_takeover=True)
    actions = [e.action for e in sm6_adapter._fake_sm6.journal if e.label == "QueueFolder"]
    assert actions == ["PLAY_FROM_HERE"]

    sm6_adapter._sm6_playlist_snapshot = Sm6PlaylistState(
        length=6,
        current_track_id=4,
        media_queue_index=4,
        tracks=tuple(Sm6PlaylistEntry(track_id=i, title=t.title) for i, t in enumerate(tracks)),
    )
    await sm6_adapter._sm6_cache_track_rating_keys_from_playqueue()
    assert sm6_adapter._sm6_track_rating_keys[4] == tracks[4].ratingKey
    assert await queue.selected_offset() == 4
