# Shared Stream Camera

A Home Assistant integration for cameras that cope badly with more than one viewer. It adds a second
camera entity that shows the same picture, but only ever opens **one connection to the device**.

## The problem

When you open a camera in Home Assistant, the player starts WebRTC and HLS together and keeps
whichever is better. Each fetches the video from the device itself, and the HLS connection stays open
for another 30 to 60 seconds after nobody uses it.

Most cameras don't mind. Some printers do: on a Bambu Lab P3C, a second connection makes the first one
stop sending, so the live view freezes shortly after you open it, and Home Assistant logs
`i/o timeout` from go2rtc or `Error demuxing stream` from the stream component.

## What it does

```mermaid
flowchart LR
  A[WebRTC viewer] --> G[go2rtc]
  B[HLS viewer] --> S[stream component]
  S -->|local copy| G
  G -->|one connection| C[Camera]
```

go2rtc, which Home Assistant already runs, is the only one that talks to the device. HLS reads
go2rtc's local copy, so it keeps working where WebRTC can't connect, such as away from home. Snapshots
use the same connection.

## Install

1. In the Marketplace (HACS), add this repository as a custom repository of type **Integration**,
   download it, and restart Home Assistant.
2. Go to **Settings > Devices & services > Helpers > Create helper > Shared Stream Camera** and pick
   the camera.
3. Use the new camera on your dashboards, in scripts and in automations **in place of** the original.
   Anything that still opens the original makes a second connection.

## Limits

- It needs the go2rtc that Home Assistant runs by itself. With your own go2rtc server (`go2rtc: url:`
  in `configuration.yaml`), HLS won't work.
- HLS has no sound. WebRTC does, if the camera sends any.
- If go2rtc itself crashes and restarts, the first viewer afterwards can briefly cause two connections.
  Reopening the camera fixes it.
- Other programs that connect to the device directly, such as Bambu Studio's live view, still count as
  another viewer.

## Development

```bash
uv sync
uv run ruff check . && uv run ruff format --check .
uv run mypy
uv run pytest --cov
```

To release, set the same version in `manifest.json` and `pyproject.toml`, and tag it `vX.Y.Z`.

## Licence

MIT
