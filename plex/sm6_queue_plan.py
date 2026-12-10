"""Classify a Plex playQueue as SM6 track, album or playlist play."""
from __future__ import annotations

from typing import Any


def _parent_key(track: Any) -> str | None:
    key = getattr(track, "parentRatingKey", None)
    if key is None:
        return None
    text = str(key).strip()
    return text or None


def _parent_index(track: Any) -> int | None:
    raw = getattr(track, "parentIndex", None)
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None



def classify_sm6_play_mode_light(
    *,
    queue_total: int,
    selected_track,
    loaded_tracks: list,
    album_leaf_count: int | None,
) -> str | None:
    """Classify play intent from queue metadata without full pagination.

    Returns album|playlist|track, or None when ambiguous (fallback pagination).
    """
    _ = selected_track

    if queue_total <= 1:
        return "track"

    parent_keys = {_parent_key(track) for track in loaded_tracks}
    parent_keys.discard(None)
    if len(parent_keys) > 1:
        return "playlist"

    if album_leaf_count is not None:
        if queue_total == album_leaf_count:
            return "album"
        if queue_total < album_leaf_count:
            return "playlist"

    return None


def detect_sm6_play_mode_from_tracks(tracks: list[Any]) -> str:
    """Classify Plex playQueue intent after the full queue has been paginated."""
    if len(tracks) <= 1:
        return "track"
    parents = {
        str(getattr(track, "parentRatingKey", ""))
        for track in tracks
        if getattr(track, "parentRatingKey", None)
    }
    if len(parents) == 1 and next(iter(parents)):
        return "album"
    return "playlist"


