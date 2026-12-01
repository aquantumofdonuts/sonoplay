"""After IDLE→ON, Media Player must be re-armed even when source id is already 10."""
from __future__ import annotations

import pytest

from dlna.sm6_control import Sm6Control


@pytest.mark.asyncio
async def test_ensure_media_player_source_skipped_when_already_on(fake_sm6):
    fake_sm6.power = "ON"
    fake_sm6.audio_source = 10
    sm6 = Sm6Control("http://192.168.50.99:8050/description.xml")

    await sm6.ensure_media_player_source()

    assert "SetAudioSourceByNumber" not in fake_sm6.labels()
    assert "KeyPressed INFO" not in fake_sm6.labels()


@pytest.mark.asyncio
async def test_idle_wake_forces_media_player_rearm(fake_sm6):
    fake_sm6.power = "IDLE"
    fake_sm6.audio_source = 10
    sm6 = Sm6Control("http://192.168.50.99:8050/description.xml")

    woke = await sm6.ensure_power_on()
    assert woke is True
    await sm6.ensure_media_player_source(force=woke)

    assert "SetPowerState ON" in fake_sm6.labels()
    assert "SetAudioSourceByNumber" in fake_sm6.labels()
    assert "KeyPressed INFO" in fake_sm6.labels()
