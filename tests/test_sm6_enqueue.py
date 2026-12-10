"""Tests Plex enqueue → SM6 QueueFolder action mapping."""

from dlna.sm6_queue import (
    QUEUE_ACTION_PLAY_FROM_HERE,
    build_queue_folder_body,
    initial_sm6_queue_action,
    play_from_here_extra_info,
    sm6_action_for_enqueue,
)


def test_enqueue_mapping() -> None:
    assert sm6_action_for_enqueue("replace") == "REPLACE"
    assert sm6_action_for_enqueue("add") == "APPEND"
    assert sm6_action_for_enqueue("next") == "PLAY_NEXT"
    assert sm6_action_for_enqueue("play") == "PLAY_NOW"


def test_initial_queue_action_replace_for_transcode_playlist() -> None:
    action = initial_sm6_queue_action(
        segment_kind="track",
        replace_transcode_queue=True,
    )
    assert action == "REPLACE"


def test_initial_queue_action_replace_for_playlist_takeover() -> None:
    action = initial_sm6_queue_action(
        segment_kind="track",
        replace_playlist_queue=True,
    )
    assert action == "REPLACE"


def test_initial_queue_action_play_for_single_track() -> None:
    assert initial_sm6_queue_action(segment_kind="track") == "PLAY_NOW"


def test_play_from_here_extra_info() -> None:
    assert play_from_here_extra_info("abc123") == "play-from-id:abc123"
    assert QUEUE_ACTION_PLAY_FROM_HERE == "PLAY_FROM_HERE"


def test_build_queue_folder_body_includes_extra_info() -> None:
    body = build_queue_folder_body(
        didl="<DIDL/>",
        action="PLAY_FROM_HERE",
        server_udn="udn",
        navigator_id="nav",
        extra_info="play-from-id:trackoid",
    )
    assert "<Action>PLAY_FROM_HERE</Action>" in body
    assert "<ExtraInfo>play-from-id:trackoid</ExtraInfo>" in body
