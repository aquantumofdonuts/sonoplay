"""SOAP QueueFolder / DeleteAll — Cambridge Stream Magic queue."""
from __future__ import annotations

import re
import xml.sax.saxutils

from dlna.sm6_playlist import _soap_body

_UUVOL_CONTROL_NS = "urn:UuVol-com:service:UuVolControl:5"
_PLAYLIST_EXT_NS = "urn:UuVol-com:service:PlaylistExtension:1"

QUEUE_FOLDER_SOAP_ACTION = f'"{_UUVOL_CONTROL_NS}#QueueFolder"'
DELETE_ALL_SOAP_ACTION = f'"{_PLAYLIST_EXT_NS}#DeleteAll"'
SET_SHUFFLE_SOAP_ACTION = f'"{_PLAYLIST_EXT_NS}#SetShuffle"'
SET_REPEAT_SOAP_ACTION = f'"{_PLAYLIST_EXT_NS}#SetRepeat"'
GET_SHUFFLE_SOAP_ACTION = f'"{_PLAYLIST_EXT_NS}#Shuffle"'
GET_REPEAT_SOAP_ACTION = f'"{_PLAYLIST_EXT_NS}#Repeat"'

_A_SHUFFLE = re.compile(r"<aShuffle>([^<]*)</aShuffle>", re.IGNORECASE)
_A_REPEAT = re.compile(r"<aRepeat>([^<]*)</aRepeat>", re.IGNORECASE)

# Plex / HA enqueue → action SM6 QueueFolder
ENQUEUE_TO_SM6_ACTION: dict[str, str] = {
    "replace": "REPLACE",
    "add": "APPEND",
    "next": "PLAY_NEXT",
    "play": "PLAY_NOW",
}

QUEUE_ACTION_PLAY_FROM_HERE = "PLAY_FROM_HERE"


def play_from_here_extra_info(object_id: str) -> str:
    """ExtraInfo for QueueFolder PLAY_FROM_HERE (Cambridge Connect play-from-id)."""
    return f"play-from-id:{object_id}"


def sm6_action_for_enqueue(enqueue: str) -> str:
    action = ENQUEUE_TO_SM6_ACTION.get(enqueue)
    if action is None:
        raise ValueError(f"unknown enqueue mode: {enqueue}")
    return action


def initial_sm6_queue_action(
    *,
    segment_kind: str,
    replace_transcode_queue: bool = False,
    replace_playlist_queue: bool = False,
) -> str:
    """First QueueFolder action: album container or playlist takeover clears SM6 queue."""
    if segment_kind == "album" or replace_transcode_queue or replace_playlist_queue:
        return sm6_action_for_enqueue("replace")
    return sm6_action_for_enqueue("play")


def reciva_radio_invoke_url(description_url: str) -> str:
    base = description_url.rsplit("/", 1)[0]
    return f"{base}/RecivaRadio/invoke"


def uu_playlist_invoke_url(description_url: str) -> str:
    base = description_url.rsplit("/", 1)[0]
    return f"{base}/UuPlaylist/invoke"


def build_queue_folder_body(
    *,
    didl: str,
    action: str,
    server_udn: str,
    navigator_id: str,
    extra_info: str = "",
) -> str:
    escaped_didl = xml.sax.saxutils.escape(didl)
    escaped_extra = xml.sax.saxutils.escape(extra_info)
    return _soap_body(
        f'<u:QueueFolder xmlns:u="{_UUVOL_CONTROL_NS}">'
        f"<DIDL>{escaped_didl}</DIDL>"
        f"<ServerUDN>{xml.sax.saxutils.escape(server_udn)}</ServerUDN>"
        f"<Action>{action}</Action>"
        f"<NavigatorId>{xml.sax.saxutils.escape(navigator_id)}</NavigatorId>"
        f"<ExtraInfo>{escaped_extra}</ExtraInfo>"
        "</u:QueueFolder>"
    )


def build_delete_all_body() -> str:
    return _soap_body(f'<u:DeleteAll xmlns:u="{_PLAYLIST_EXT_NS}"/>')


def build_set_shuffle_body(enabled: bool) -> str:
    value = "1" if enabled else "0"
    return _soap_body(
        f'<u:SetShuffle xmlns:u="{_PLAYLIST_EXT_NS}">'
        f"<aShuffle>{value}</aShuffle>"
        "</u:SetShuffle>"
    )


def build_set_repeat_body(enabled: bool) -> str:
    value = "1" if enabled else "0"
    return _soap_body(
        f'<u:SetRepeat xmlns:u="{_PLAYLIST_EXT_NS}">'
        f"<aRepeat>{value}</aRepeat>"
        "</u:SetRepeat>"
    )


def build_get_shuffle_body() -> str:
    return _soap_body(f'<u:Shuffle xmlns:u="{_PLAYLIST_EXT_NS}"/>')


def build_get_repeat_body() -> str:
    return _soap_body(f'<u:Repeat xmlns:u="{_PLAYLIST_EXT_NS}"/>')


def _parse_bool_flag(xml: str, pattern: re.Pattern[str]) -> bool:
    match = pattern.search(xml)
    if not match:
        return False
    return match.group(1).strip() in {"1", "true", "True", "TRUE"}


def parse_shuffle_response(xml: str) -> bool:
    return _parse_bool_flag(xml, _A_SHUFFLE)


def parse_repeat_response(xml: str) -> bool:
    return _parse_bool_flag(xml, _A_REPEAT)
