import os
import subprocess
import sys
import textwrap


def test_ignore_and_restore_persist_and_control_renderer_discovery(tmp_path):
    # Run against the real application, isolated from module stubs in other tests.
    script = """
        import asyncio
        from unittest.mock import AsyncMock, MagicMock, patch

        import httpx
        import plex.plexserver as server
        from dlna.dlna_device import DlnaDevice
        from settings import settings

        async def main():
            uuid = "01234567-89ab-cdef-0123-456789abcdef"
            path = f"/api/devices/{uuid}/ignored"
            location = "http://renderer.example/description.xml"
            async def describe(device, *, restoring_uuid=None):
                device.uuid = uuid
                device.name = "Kitchen"
            device = DlnaDevice(location)
            await describe(device)
            settings.set_token_for_uuid(uuid, "existing-link")
            settings.location_url = location
            server.devices.append(device)
            # Schedule the real subscription coroutine, then retire its renderer
            # before the event loop gets an opportunity to start it.
            queued = asyncio.create_task(device.loop_subscribe())
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=server.s), base_url="http://localhost") as client:
                with (
                    patch.object(DlnaDevice, "get_data", describe),
                    patch.object(DlnaDevice, "loop_subscribe", new_callable=AsyncMock),
                    patch.object(server, "PlexGDM") as gdm,
                    patch.object(server, "adapter_by_device", AsyncMock(return_value=MagicMock())) as factory,
                ):
                    assert (await client.put(path)).status_code == 204
                    assert (await client.put(path)).status_code == 204
                    await asyncio.wait_for(queued, timeout=1)
                    assert not server.devices
                    object.__setattr__(settings, "_data_cache", None)  # Reload saved configuration
                    listing = (await client.get("/api/devices")).json()
                    assert listing["devices"] == []
                    assert listing["ignored_devices"] == [{"uuid": uuid, "name": "Kitchen"}]
                    await server.on_new_dlna_device("http://changed-address.example/description.xml")
                    factory.assert_not_awaited()
                    gdm.assert_not_called()
                    assert (await client.get("/resources", headers={"X-Plex-Target-Client-Identifier": uuid})).status_code == 404
                    with patch.object(DlnaDevice, "get_data", AsyncMock(side_effect=OSError("offline"))):
                        assert (await client.delete(path)).status_code == 503
                    object.__setattr__(settings, "_data_cache", None)
                    assert settings.datastore.ignored_devices() == {uuid: "Kitchen"}
                    assert (await client.delete(path)).status_code == 204
                    assert (await client.delete(path)).status_code == 204
                    assert [d.uuid for d in server.devices] == [uuid]
                    factory.assert_awaited_once()
                    gdm.return_value.run.assert_called_once()
                    assert settings.datastore.ignored_devices() == {}
                    assert settings.get_token_for_uuid(uuid) == "existing-link"
                    await server.on_new_dlna_device("http://changed-address.example/description.xml")
                    gdm.return_value.run.assert_called_once()
        asyncio.run(main())
    """
    subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        env={**os.environ, "CONFIG_PATH": str(tmp_path)},
        check=True,
    )
