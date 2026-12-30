"""Constants for the Shared Stream Camera integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "shared_stream_camera"

CONF_SOURCE: Final = "source"
"""Registry id of the camera being shared, or its entity id if it has no registry entry."""

GO2RTC_RTSP_URL: Final = "rtsp://127.0.0.1:18554"
"""RTSP server of the go2rtc that Home Assistant runs. It listens on localhost only."""
