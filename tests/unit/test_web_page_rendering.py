import os
import subprocess
import sys
import textwrap


def test_web_pages_render_with_installed_starlette(tmp_path):
    # Use the real app in a fresh interpreter because other tests stub imports.
    script = """
        import asyncio

        import httpx
        from plex.plexserver import s


        async def check_pages():
            transport = httpx.ASGITransport(app=s)
            async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as client:
                for path, marker in (("/", 'id="devicesList"'), ("/virtual-devices", 'id="groupGrid"')):
                    response = await client.get(path)
                    assert response.status_code == 200, (path, response.status_code)
                    assert response.headers["content-type"].startswith("text/html")
                    assert marker in response.text, path


        asyncio.run(check_pages())
    """
    subprocess.run(
        [sys.executable, "-c", textwrap.dedent(script)],
        env={**os.environ, "CONFIG_PATH": str(tmp_path), "HOST_IP": "127.0.0.1"},
        check=True,
    )
