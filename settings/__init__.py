# SPDX-License-Identifier: GPL-3.0-or-later
#
# Original work Copyright (C) 2021 songchenwen
# Modified work Copyright (C) 2025 plexdlnaplayer-enhanced contributors
#
# This file is part of plexdlnaplayer-enhanced, a fork of plexdlnaplayer.
# Original project: https://github.com/songchenwen/plexdlnaplayer
#
# Modifications from original:
#   - Added atomic JSON writes to prevent data corruption
#   - Added device statistics persistence (play count, duration)
#   - Added onboarding state management
#   - Added device status tracking (online/offline)
#   - Integrated DataStore abstraction layer
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.

from pydantic_settings import BaseSettings
from pathlib import Path
from datetime import datetime, timezone
import json
import logging
import os
import threading

logger = logging.getLogger(__name__)

# Lock for thread-safe read-modify-write on data file
_data_lock = threading.RLock()


def atomic_write_json(path: Path, data: dict) -> None:
    """Write JSON data atomically using temp file + rename.
    
    This prevents data corruption if the process is killed or crashes
    during a write operation.  Falls back to direct write if the temp
    file cannot be created (e.g. directory owned by root in Docker).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write to temp file in same directory (for atomic rename)
    temp_path = path.with_suffix(path.suffix + ".tmp")
    
    try:
        with open(temp_path, mode="w") as f:
            json.dump(data, f, indent=4)
            f.flush()
            os.fsync(f.fileno())  # Ensure data is on disk
        
        # Atomic rename (works on POSIX, overwrites target if exists)
        os.replace(temp_path, path)
    except PermissionError:
        # Fallback: direct write when we lack directory write permission
        # (e.g. Docker volume owned by root, app running as non-root user)
        logger.warning(
            "Cannot create temp file for atomic write in %s "
            "(permission denied). Falling back to direct write.",
            path.parent,
        )
        with open(path, mode="w") as f:
            json.dump(data, f, indent=4)
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        # Clean up temp file on failure
        if temp_path.exists():
            try:
                temp_path.unlink()
            except Exception as e:
                logger.debug("Expected cleanup error removing temp file: %s", e)
        raise


DEFAULT_STATS = {
    "play_count": 0,
    "play_duration_ms": 0,
    "status": "offline",
    "last_seen": None
}

# DataStore will be initialized after Settings instance is created
datastore = None


class Settings(BaseSettings):
    http_port: int = 32488
    host_ip: str | None = None
    product: str = "SonoPlay"
    aliases: str = ""
    location_url: str | None = None
    version: str = "1"
    platform: str = "Linux"
    platform_version: str = "1"
    client_device: str | None = None
    client_device_name: str | None = None
    client_model: str | None = None
    client_profile: str | None = None
    plex_notify_interval: float = 0.5
    config_path: str = "config"
    data_file_name: str = "data.json"
    enable_onboarding_wizard: bool = True
    # Audio transcoding thresholds - exceeding these triggers Plex transcode
    # Sonos speakers typically support up to ~320kbps for network streams
    # and max 48kHz sample rate. CD quality is 1411 kbps at 44.1kHz.
    audio_transcode_threshold_kbps: int | None = 1500  # Safe default for most DLNA
    audio_transcode_max_sample_rate_hz: int | None = 48000  # Max for Sonos/most DLNA
    # Target output bitrate when Plex transcodes (musicBitrate); not the trigger threshold.
    audio_transcode_target_kbps: int = 320
    # SM6 proxy: constant MP3 bitrate (320, then 256, 192 or 128 if buffering issues).
    audio_transcode_proxy_kbps: int = 320
    
    # HTTP timeout settings (in seconds)
    http_timeout_default: float = 10.0  # Default timeout for all requests
    http_timeout_connect: float = 5.0   # Connection timeout
    http_timeout_plex_tv: float = 10.0  # Timeout for plex.tv API requests
    http_timeout_dlna: float = 10.0     # Timeout for local DLNA device requests (was 5.0, see issue #10)
    
    # Subscription and polling settings
    subscriber_ttl_seconds: int = 300   # How long before idle subscribers are cleaned up
    dlna_subscribe_timeout: int = 120   # DLNA event subscription timeout
    adapter_idle_interval: int = 60     # Seconds between state checks when idle
    pin_cache_max_size: int = 100       # Maximum cached Plex PIN login entries
    # Override the PMS address used in stream / API URLs (PlexLib.build_url).
    # Needed when *.plex.direct DNS is blocked or hairpin NAT is unavailable.
    # Set to the PMS LAN host (e.g. PMS_ADDRESS=<pms-host>) to force plain HTTP.
    pms_address: str | None = None
    log_level: str = "INFO"
    plex_dlna_device_url: str | None = None
    plex_dlna_port: int | None = None
    plex_pms_port: int = 32400
    plex_pms_token: str | None = None
    plex_music_library_key: str | None = None
    plex_dlna_musique_id: str | None = None
    plex_dlna_music_folder_id: str | None = None
    
    # SM6 settings
    sm6_plex_navigator_name: str | None = None
    sm6_plex_navigator_id: str | None = None
    sm6_plex_navigator_auto_register: bool = True
    sm6_volume_debounce_seconds: float = 0.1
    # SM6 playback polling: plexupnp-like cadence (1–2 s), no SOAP burst.
    sm6_poll_playing_interval_seconds: float = 1.0
    sm6_poll_transport_every_cycles: int = 2
    sm6_poll_position_every_cycles: int = 2
    sm6_poll_volume_every_cycles: int = 4
    sm6_poll_mute_every_cycles: int = 4
    sm6_poll_playlist_every_cycles: int = 4
    # Deep idle (STOPPED, no access 90s): transport-only SOAP when True.
    sm6_poll_idle_transport_only: bool = True
    # SM6 often needs attempt 2 after Server disconnected; keep retry, shorten gap.
    sm6_soap_retry_delay_seconds: float = 0.05
    sm6_soap_backoff_base_seconds: float = 0.5
    sm6_soap_backoff_max_seconds: float = 30.0
    sm6_force_poll_debounce_seconds: float = 0.25
    # Min gap between consecutive dispatcher SOAP jobs (volume/transport/queue/poll).
    sm6_soap_min_interval_seconds: float = 0.1
    # Minimum threshold (ms) to wake Plex long-poll — never applied to the position value.
    sm6_position_plex_notify_min_delta_ms: int = 100
    # One-shot phase bias on first in-band RelTime resync (not applied every poll).
    sm6_position_offset_ms: int = -300
    # Optional delay after transport HTTP 200 before extrapolated timeline starts (0 = immediate).
    sm6_position_post_http_jitter_seconds: float = 0.0
    sm6_play_timeline_push_interval_seconds: float = 0.25
    sm6_plexamp_volume_step_enabled: bool = True
    sm6_plexamp_volume_step_max_delta: int = 8
    transcode_cache_ttl_hours: int = 96

    def __init__(self, **values):
        super().__init__(**values)
        object.__setattr__(self, "_data_cache", None)

    def resolved_plex_dlna_device_url(self) -> str | None:
        """Plex DLNA DeviceDescription URL: env → SSDP cache → HOST_IP + port."""
        if self.plex_dlna_device_url:
            return self.plex_dlna_device_url
        from plex.runtime_cache import cached_plex_dlna_device_url

        cached = cached_plex_dlna_device_url()
        if cached:
            return cached
        if self.host_ip and self.plex_dlna_port:
            return (
                f"http://{self.host_ip}:{self.plex_dlna_port}/DeviceDescription.xml"
            )
        return None

    def dlna_name_alias(self, uuid: str, name: str, ip: str):
        data = self.load_data()
        alias = data.get(uuid, {}).get('alias', None)
        if alias is not None:
            return alias
        if not settings.aliases:
            return name
        aliases = settings.aliases.split(",")
        for alias in aliases:
            k, v = alias.split(":")
            if k.strip() in [uuid.strip(), name.strip(), ip.strip()]:
                return v.strip()
        return name

    def save_dlna_name_alias(self, uuid, alias):
        with _data_lock:
            data = self.load_data()
            info = data.get(uuid, {})
            info['alias'] = alias
            data[uuid] = info
            self.save_data(data)

    def load_data(self):
        with _data_lock:
            cache = getattr(self, "_data_cache", None)
            if cache is not None:
                return cache
            p = Path(self.config_path).joinpath(self.data_file_name)
            p.parent.mkdir(parents=True, exist_ok=True)
            if not p.exists():
                object.__setattr__(self, "_data_cache", {})
                return self._data_cache
            try:
                with open(p) as f:
                    j = json.load(f)
                    object.__setattr__(self, "_data_cache", j)
                    return self._data_cache
            except Exception:
                object.__setattr__(self, "_data_cache", {})
                return self._data_cache

    def save_data(self, data):
        with _data_lock:
            p = Path(self.config_path).joinpath(self.data_file_name)
            atomic_write_json(p, data)
            object.__setattr__(self, "_data_cache", data)

    def get_token_for_uuid(self, uuid):
        d = self.load_data()
        return d.get(uuid, {}).get("token", None)

    def set_token_for_uuid(self, uuid, token):
        with _data_lock:
            d = self.load_data()
            info = d.get(uuid, {})
            info['token'] = token
            d[uuid] = info
            self.save_data(d)

    def get_device_stats(self, uuid):
        data = self.load_data()
        info = data.get(uuid, {})
        stats = info.get("stats", {})
        merged = DEFAULT_STATS.copy()
        merged.update(stats)
        return merged

    def _mutate_device_stats(self, uuid, mutator):
        with _data_lock:
            # Bypass cache to get fresh data under lock
            object.__setattr__(self, "_data_cache", None)
            data = self.load_data()
            info = data.get(uuid, {})
            stats = info.get("stats", {})
            merged = DEFAULT_STATS.copy()
            merged.update(stats)
            mutator(merged)
            info['stats'] = merged
            data[uuid] = info
            self.save_data(data)

    def update_device_stats(self, uuid, **kwargs):
        def mutator(stats):
            for key, value in kwargs.items():
                if isinstance(value, datetime):
                    value = value.isoformat()
                stats[key] = value
        self._mutate_device_stats(uuid, mutator)

    def increment_play_count(self, uuid):
        def mutator(stats):
            stats['play_count'] = stats.get('play_count', 0) + 1
            stats['status'] = 'playing'
            stats['last_seen'] = datetime.now(timezone.utc).isoformat()
        self._mutate_device_stats(uuid, mutator)

    def add_play_duration_ms(self, uuid, delta_ms):
        def mutator(stats):
            stats['play_duration_ms'] = stats.get('play_duration_ms', 0) + max(0, int(delta_ms))
            stats['last_seen'] = datetime.now(timezone.utc).isoformat()
        self._mutate_device_stats(uuid, mutator)

    def mark_device_status(self, uuid, status):
        self.update_device_stats(uuid, status=status, last_seen=datetime.now(timezone.utc))


settings = Settings()

# Initialize DataStore with settings instance
from settings.datastore import JSONDataStore
datastore = JSONDataStore(settings)
object.__setattr__(settings, "datastore", datastore)
