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
