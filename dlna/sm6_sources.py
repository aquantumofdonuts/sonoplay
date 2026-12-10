"""SOAP sources audio SM6 (UuVolControl:5, RecivaRadio/invoke)."""
from __future__ import annotations

import re

from dlna.sm6_playlist import _soap_body

_UUVOL_CONTROL_NS = "urn:UuVol-com:service:UuVolControl:5"

GET_AUDIO_SOURCE_BY_NUMBER_ACTION = f'"{_UUVOL_CONTROL_NS}#GetAudioSourceByNumber"'
SET_AUDIO_SOURCE_BY_NUMBER_ACTION = f'"{_UUVOL_CONTROL_NS}#SetAudioSourceByNumber"'

_RET_SOURCE_VALUE = re.compile(
    r"<RetAudioSourceValue>([^<]*)</RetAudioSourceValue>",
    re.IGNORECASE,
)

# UPnP push / QueueFolder audio source (SetAudioSourceByNumber id 10).
AUDIO_SOURCE_MEDIA_PLAYER = 10


def build_get_audio_source_by_number_body() -> str:
    return _soap_body(f'<u:GetAudioSourceByNumber xmlns:u="{_UUVOL_CONTROL_NS}"/>')


def build_set_audio_source_by_number_body(source_id: int) -> str:
    return _soap_body(
        f'<u:SetAudioSourceByNumber xmlns:u="{_UUVOL_CONTROL_NS}">'
        f"<NewAudioSourceValue>{source_id}</NewAudioSourceValue>"
        "</u:SetAudioSourceByNumber>"
    )


def parse_current_audio_source_id(xml: str) -> int | None:
    match = _RET_SOURCE_VALUE.search(xml)
    if not match:
        return None
    return int(match.group(1).strip())
