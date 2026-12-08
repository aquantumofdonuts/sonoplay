"""Plex client reconnect after local SM6 use (detach latch)."""
from __future__ import annotations

import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from plex import adapters as adapters_mod
from plex import plexserver
from plex.subscribe import TIMELINE_DISCONNECTED, sub_man
from settings import settings


@pytest.mark.asyncio
async def test_player_select_rearms_timeline_after_local_detach(sm6_adapter, monkeypatch):
    """Plexamp hits /resources then polls before subscribing; the select must re-arm attach."""
    device = sm6_adapter.dlna
    adapters_mod.adapters[device.uuid] = sm6_adapter
    monkeypatch.setattr(plexserver, "get_device_by_uuid", AsyncMock(return_value=device))
    sm6_adapter._sm6_plex_clients_detached = True
    sm6_adapter._sm6_detach_armed_at = time.monotonic()

    await plexserver.resources(MagicMock(), target_uuid=device.uuid)

    assert await sub_man.msg_for_device(device) != TIMELINE_DISCONNECTED


@pytest.mark.asyncio
async def test_detach_latch_expires_after_subscriber_ttl(sm6_adapter):
    """Hours-later reconnect must not need a failed unsubscribe to clear the latch."""
    device = sm6_adapter.dlna
    adapters_mod.adapters[device.uuid] = sm6_adapter
    sm6_adapter._sm6_plex_clients_detached = True
    sm6_adapter._sm6_detach_armed_at = time.monotonic() - (settings.subscriber_ttl_seconds + 1)

    assert await sub_man.msg_for_device(device) != TIMELINE_DISCONNECTED
    assert sm6_adapter._sm6_plex_clients_detached is False
    assert sm6_adapter._sm6_detach_armed_at is None


@pytest.mark.asyncio
async def test_detach_latch_active_while_within_ttl(sm6_adapter):
    """Fresh arm still forces TIMELINE_DISCONNECTED until TTL or an explicit clear."""
    device = sm6_adapter.dlna
    adapters_mod.adapters[device.uuid] = sm6_adapter
    sm6_adapter._sm6_plex_clients_detached = True
    sm6_adapter._sm6_detach_armed_at = time.monotonic()

    assert await sub_man.msg_for_device(device) == TIMELINE_DISCONNECTED
    assert sm6_adapter._sm6_plex_clients_detached is True
