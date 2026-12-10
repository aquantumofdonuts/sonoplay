import sys
import xml.etree.ElementTree as ET
from unittest.mock import MagicMock

# Prior test modules (test_adapter_stopped_state.py, test_audio_settings.py)
# stub heavy transitive deps - including dotmap, xmltodict, settings, plex.*
# and dlna.* - as bare MagicMock modules and never restore them. Only purge
# entries that actually look like a leftover stub, so a legitimately real
# module already imported elsewhere (e.g. plex.adapters, loaded for real by
# test_adapter_stopped_state.py against the real "plex" package path) is left
# alone rather than needlessly reimported (consistent with
# test_audio_settings.py / test_xml_unescape.py).
for _key in list(sys.modules):
    if not (_key in ("utils", "plex", "dotmap", "xmltodict", "settings")
            or _key.startswith(("utils.", "plex.", "dotmap.", "xmltodict.", "settings."))):
        continue
    _mod = sys.modules[_key]
    if isinstance(_mod, MagicMock) or (
        hasattr(_mod, "__file__") and _mod.__file__ and "<stub" in str(_mod.__file__)
    ):
        del sys.modules[_key]

from dotmap import DotMap
from plex.play_queue import PlayQueue


def _make_queue():
    return PlayQueue(container_key="/playQueues/1", plex_lib=None)


def _track(**overrides):
    data = {
        "ratingKey": "999",
        "title": "My Song",
        "grandparentTitle": "My Artist",
        "parentTitle": "My Album",
        "duration": 180000,
        "Media": [{"container": "flac", "Part": [{"container": "flac", "key": "/x"}]}],
    }
    data.update(overrides)
    return DotMap(data)


def test_metadata_for_direct_play_track_uses_container_mime_type():
    queue = _make_queue()
    track = _track()
    metadata = queue.metadata_for_track(track, "http://host/stream.flac", force_transcode=False)
    assert 'protocolInfo="http-get:*:audio/flac:*"' in metadata
    assert "<dc:title>My Song</dc:title>" in metadata
    assert "<upnp:artist>My Artist</upnp:artist>" in metadata
    assert "<upnp:album>My Album</upnp:album>" in metadata


def test_metadata_for_direct_play_wmav2_uses_wma_mime_type():
    queue = _make_queue()
    track = _track(Media=[{
        "container": "asf",
        "audioCodec": "wmav2",
        "Part": [{"container": "asf", "key": "/x"}],
    }])

    metadata = queue.metadata_for_track(track, "http://host/stream.wma", force_transcode=False)

    resource = ET.fromstring(metadata).find(".//{*}res")
    assert resource.attrib["protocolInfo"].split(":", 3)[2] == "audio/x-ms-wma"


def test_metadata_for_direct_play_unknown_codec_keeps_container_fallback():
    queue = _make_queue()
    track = _track(Media=[{
        "container": "asf",
        "audioCodec": "unknown",
        "Part": [{"container": "asf", "key": "/x"}],
    }])

    metadata = queue.metadata_for_track(track, "http://host/stream.asf", force_transcode=False)

    resource = ET.fromstring(metadata).find(".//{*}res")
    assert resource.attrib["protocolInfo"].split(":", 3)[2] == "audio/mpeg"


def test_metadata_for_transcoded_track_always_uses_mpeg():
    """Transcoded tracks are always served as audio/mpeg by Plex's universal
    transcode endpoint (see build_transcode_url), regardless of the source
    container - metadata must reflect the actual bytes on the wire, not the
    original file format."""
    queue = _make_queue()
    track = _track()  # source is flac
    metadata = queue.metadata_for_track(track, "http://host/transcode.mp3", force_transcode=True)
    assert 'protocolInfo="http-get:*:audio/mpeg:*"' in metadata


def test_metadata_for_track_missing_title_has_fallback():
    queue = _make_queue()
    track = _track(title=None)
    metadata = queue.metadata_for_track(track, "http://host/stream.mp3", force_transcode=False)
    assert "<dc:title>Unknown Title</dc:title>" in metadata


def test_metadata_for_track_is_never_empty():
    """Core regression for issue #10: CurrentURIMetaData must never come
    back as an empty/falsy string, which is what triggered Samsung's
    SetAVTransportURI SOAP Fault rejection."""
    queue = _make_queue()
    track = _track()
    metadata = queue.metadata_for_track(track, "http://host/stream.mp3", force_transcode=False)
    assert metadata
    assert metadata.strip() != ""


def test_playback_metadata_advertises_only_verified_ranges():
    # Other test modules replace aiohttp in sys.modules during collection.
    import subprocess
    import textwrap

    script = """
        import asyncio
        from unittest.mock import MagicMock, patch
        from dotmap import DotMap
        from plex.play_queue import PlayQueue
        from utils import g

        async def check():
            queue = PlayQueue("/playQueues/1", None)
            track = DotMap({"Media": [{"container": "flac"}]})
            url = "http://host/library/parts/42/file.flac"
            with patch.object(g, "http", MagicMock()) as http:
                enter = http.get.return_value.__aenter__
                enter.return_value.status = 206
                enter.return_value.headers = {"Content-Range": "bytes 0-0/10000"}
                assert "audio/flac:DLNA.ORG_OP=01" in await queue.playback_metadata(track, url)
                assert http.get.call_args.kwargs["headers"]["Range"] == "bytes=0-0"
                enter.return_value.status = 200
                assert "audio/flac:*" in await queue.playback_metadata(track, url)
                enter.side_effect = TimeoutError()
                assert "audio/flac:*" in await queue.playback_metadata(track, url)
                http.get.reset_mock()
                assert "audio/mpeg:*" in await queue.playback_metadata(track, url, force_transcode=True)
                assert "audio/flac:*" in await queue.playback_metadata(track, "http://host/stream")
                http.get.assert_not_called()

        asyncio.run(check())
    """
    subprocess.run([sys.executable, "-c", textwrap.dedent(script)], check=True)
