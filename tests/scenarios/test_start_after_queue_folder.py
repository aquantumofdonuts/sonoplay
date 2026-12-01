"""After QueueFolder, a STOPPED SM6 is started with PLAY_PAUSE; a PLAYING one is left alone."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from dotmap import DotMap

from dlna.sm6_control import Sm6Control
from plex.adapters import PlexDlnaAdapter


def _wire_transport_info(adapter, fake_sm6) -> None:
    adapter.dlna.GetTransportInfo = AsyncMock(
        side_effect=lambda **_kw: DotMap(CurrentTransportState=fake_sm6.transport)
    )


async def _replace_then_after(adapter, fake_sm6, *, paused: bool = False) -> None:
    sm6 = Sm6Control(adapter.dlna.location_url)
    await sm6.queue_folder("<DIDL/>", action="REPLACE", server_udn="uuid:plex")
    # sm6_adapter stubs the hook; exercise the real one.
    await PlexDlnaAdapter._sm6_after_queue_folder(adapter, paused=paused, realign=False)


@pytest.mark.asyncio
async def test_stopped_after_queue_folder_gets_play_pause(sm6_adapter, fake_sm6):
    fake_sm6.queue_folder_autoplays = False
    _wire_transport_info(sm6_adapter, fake_sm6)

    await _replace_then_after(sm6_adapter, fake_sm6)

    assert fake_sm6.labels().count("KeyPressed PLAY_PAUSE") == 1
    assert fake_sm6.transport == "PLAYING"


@pytest.mark.asyncio
async def test_playing_after_queue_folder_is_not_toggled(sm6_adapter, fake_sm6):
    _wire_transport_info(sm6_adapter, fake_sm6)

    await _replace_then_after(sm6_adapter, fake_sm6)

    assert "KeyPressed PLAY_PAUSE" not in fake_sm6.labels()
    assert fake_sm6.transport == "PLAYING"


@pytest.mark.asyncio
async def test_paused_enqueue_does_not_start_stopped_device(sm6_adapter, fake_sm6):
    fake_sm6.queue_folder_autoplays = False
    _wire_transport_info(sm6_adapter, fake_sm6)

    await _replace_then_after(sm6_adapter, fake_sm6, paused=True)

    assert sm6_adapter.dlna.GetTransportInfo.await_count == 0


@pytest.mark.asyncio
async def test_start_if_stopped_after_tail_fill_when_append_left_stopped(sm6_adapter, fake_sm6):
    """Playlist path: early kick may run, then APPEND leaves STOPPED — end-of-tail recheck."""
    fake_sm6.transport = "STOPPED"
    _wire_transport_info(sm6_adapter, fake_sm6)

    await PlexDlnaAdapter._sm6_start_if_stopped(sm6_adapter)

    assert fake_sm6.labels().count("KeyPressed PLAY_PAUSE") == 1
    assert fake_sm6.transport == "PLAYING"
