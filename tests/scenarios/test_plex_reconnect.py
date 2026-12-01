"""Plex client reconnect after local SM6 use (detach latch)."""
from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from plex import adapters as adapters_mod
from plex import plexserver
from plex.subscribe import TIMELINE_DISCONNECTED, sub_man


@pytest.mark.asyncio
async def test_player_select_rearms_timeline_after_local_detach(sm6_adapter, monkeypatch):
    """Plexamp hits /resources then polls before subscribing; the select must re-arm attach."""
    device = sm6_adapter.dlna
    adapters_mod.adapters[device.uuid] = sm6_adapter
    monkeypatch.setattr(plexserver, "get_device_by_uuid", AsyncMock(return_value=device))
    sm6_adapter._sm6_plex_clients_detached = True

    await plexserver.resources(MagicMock(), target_uuid=device.uuid)

    assert await sub_man.msg_for_device(device) != TIMELINE_DISCONNECTED
