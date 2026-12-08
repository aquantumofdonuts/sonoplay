from plex.adapters import PlexLib
from tests.fixtures.network import FAKE_HOST_IP


def test_build_url_uses_pms_address_http_override(settings_override):
    settings_override(pms_address=FAKE_HOST_IP)
    lib = PlexLib()
    lib.protocol = "https"
    lib.address = "example.plex.direct"
    lib.port = 32400
    lib.token = "test-token"

    url = lib.build_url("/library/metadata/1")

    assert url.startswith(f"http://{FAKE_HOST_IP}:32400/library/metadata/1")
    assert "X-Plex-Token=" in url
    assert lib.token in url
    assert "plex.direct" not in url


def test_build_url_unchanged_without_pms_address(settings_override):
    settings_override(pms_address=None)
    lib = PlexLib()
    lib.protocol = "https"
    lib.address = "example.plex.direct"
    lib.port = 32400
    lib.token = "test-token"

    url = lib.build_url("/library/metadata/1")

    assert url.startswith("https://example.plex.direct:32400/library/metadata/1")
