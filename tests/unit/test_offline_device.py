import subprocess
import sys
import textwrap


def test_removal_never_recreates_an_adapter_or_removes_a_replacement():
    # Import the real application in a fresh process because other unit
    # modules replace its dependencies in sys.modules during collection.
    script = """
        import asyncio
        from unittest.mock import AsyncMock, patch

        import plex
        from dlna.dlna_device import DlnaDevice, devices
        from plex.adapters import adapters
        from plex.subscribe import sub_man
        from settings import settings

        async def main():
            old = DlnaDevice("http://renderer.example/description")
            replacement = DlnaDevice(old.location_url)
            old.uuid = replacement.uuid = "test-renderer"
            devices.append(old)

            with (
                patch("plex.adapters.PlexDlnaAdapter") as factory,
                patch.object(type(settings), "mark_device_status") as mark_status,
                patch.object(sub_man, "notify_device_disconnected", new_callable=AsyncMock) as disconnect,
            ):
                await old.remove_self()
                devices.append(replacement)
                await old.remove_self()

                assert old.uuid not in adapters
                assert devices[0] is replacement
                factory.assert_not_called()
                disconnect.assert_awaited_once_with(old)
                mark_status.assert_called_once_with(old.uuid, "offline")

        asyncio.run(main())
    """
    subprocess.run([sys.executable, "-c", textwrap.dedent(script)], check=True)


def test_notify_acknowledges_truncation_and_delivers_next_valid_event():
    script = """
        import asyncio
        from unittest.mock import AsyncMock, Mock, patch

        import httpx
        import plex.plexserver as server

        async def main():
            target = "/dlna/callback/01234567-89ab-cdef-0123-456789abcdef"
            adapter = Mock()
            valid = b"<propertyset><property><LastChange><Event/></LastChange></property></propertyset>"
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.s), base_url="http://localhost") as client:
                with (
                    patch.object(server, "get_device_by_uuid", new_callable=AsyncMock) as find,
                    patch.object(server, "adapter_by_device", AsyncMock(return_value=adapter)),
                    patch.object(server.logger, "warning") as warning,
                ):
                    response = await client.request("NOTIFY", target, content=b"<propertyset><property>")
                    assert response.status_code == 200
                    warning.assert_called_once()
                    find.assert_not_awaited()
                    adapter.update_state.assert_not_called()
                    assert (await client.request("NOTIFY", target, content=valid)).status_code == 200
                    adapter.update_state.assert_called_once()
                    find.return_value = None
                    assert (await client.request("NOTIFY", target, content=valid)).status_code == 200
                    adapter.update_state.assert_called_once()

        asyncio.run(main())
    """
    subprocess.run([sys.executable, "-c", textwrap.dedent(script)], check=True)


def test_power_off_stops_advertising_and_stale_requests_and_returns_503():
    script = """
        import asyncio
        from unittest.mock import AsyncMock, MagicMock, Mock, patch

        import aiohttp
        import httpx
        from dotmap import DotMap
        import plex.plexserver as server
        from dlna import dlna_device as dlna
        from plex.adapters import adapter_by_device, adapters

        async def main():
            uuid = "01234567-89ab-cdef-0123-456789abcdef"
            device = dlna.DlnaDevice("http://renderer.example/desc")
            device.uuid, device.name = uuid, "Radio"
            dlna.devices.append(device)
            device.gdm = gdm = Mock()
            service = dlna.DlnaDeviceService({}, device)
            service.get_action_spec = AsyncMock(return_value=DotMap())
            failed_client = MagicMock()
            failed_client.post.side_effect = TimeoutError()
            adapter = Mock()
            adapter.dlna = device
            adapter._plex_tv_task = None
            adapters[uuid] = adapter

            async def play(*args, **kwargs):
                await service.control("SetAVTransportURI", {}, client=failed_client)

            async def seek(*args):
                await service.control("Seek", {}, client=failed_client)

            adapter.play_media, adapter.seek = play, seek
            with (
                patch.object(dlna, "MAX_RETRIES", 1),
                patch.object(server, "guess_host_ip", new_callable=AsyncMock),
                patch.object(dlna, "ERROR_COUNT_TO_REMOVE", 2),
                patch.object(type(server.settings), "mark_device_status"),
                patch.object(server, "get_device_by_uuid", AsyncMock(return_value=device)),
                patch.object(server.sub_man, "notify_device_disconnected", new_callable=AsyncMock) as disconnect,
                patch("plex.adapters.PlexDlnaAdapter") as factory,
            ):
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.s), base_url="http://localhost") as client:
                    headers = {"X-Plex-Target-Client-Identifier": uuid}
                    for path in ("playMedia?containerKey=x&key=x", "seekTo?offset=0"):
                        result = await client.get("/player/playback/" + path + "&commandID=1", headers=headers)
                        assert result.status_code == 503 and "Device unreachable" in result.text
                await asyncio.sleep(0)
                assert device.retired and uuid not in adapters and device not in dlna.devices
                gdm.stop.assert_called_once()
                adapter.state.shutdown.assert_called_once()
                try:
                    await adapter_by_device(device)
                except aiohttp.ClientConnectionError:
                    pass
                else:
                    raise AssertionError("stale lookup revived a removed renderer")
                await device.remove_self()
                factory.assert_not_called()
                disconnect.assert_awaited_once_with(device)

        asyncio.run(main())
    """
    subprocess.run([sys.executable, "-c", textwrap.dedent(script)], check=True)
