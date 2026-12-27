# SonoPlay

Play music from Plexamp on DLNA/UPnP speakers and receivers. SonoPlay discovers devices on your network and makes them available as Plex players. You can also group compatible renderers for multi-room playback.

## Install and play

Run SonoPlay on a Linux host on the same local network as Plexamp, Plex Media Server, and your renderers. The published image supports AMD64 and ARM64. The included configuration uses host networking for discovery and requires [Docker Compose 2.24 or later](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/#additional-information).

```sh
git clone https://github.com/aquantumofdonuts/sonoplay.git
cd sonoplay
docker compose up -d --pull always --no-build
```

1. Open `http://<sonoplay-host-ip>:32488` from your local network.
2. Choose **Link** on a device and follow the PIN prompt using the account you use in Plexamp.
3. Open the Plexamp cast menu, select the linked device, and play a track.

Use **Groups** to create a virtual player, then link it to Plex. Choose **Ignore** to stop polling and advertising a renderer, or **Ignored devices → Restore** to bring it back with its existing Plex link.

To **upgrade**, repeat `docker compose up -d --pull always --no-build` in the same directory. The `/config` volume stores links, groups, and settings. For other Docker frontends, use `ghcr.io/aquantumofdonuts/sonoplay:latest` with host networking and a persistent volume mounted at `/config`.

## Troubleshooting

- **No renderers appear.** Check that SSDP multicast reaches the devices. To configure a single renderer manually, set `LOCATION_URL` to its UPnP device-description URL.
- **A linked device is missing in Plexamp.** Check that Plexamp uses the same Plex account. Set `HOST_IP` to SonoPlay’s LAN IP if it advertises the wrong address.
- **The renderer can’t open the stream.** If it can’t reach Plex’s advertised address or play HTTPS streams, set `PMS_ADDRESS` to the Plex Media Server’s LAN IP. This uses HTTP for the local Plex connection and stream URLs.
- **The renderer rejects high-resolution tracks.** Try lowering the bitrate or sample-rate limit under **Audio Settings** to have Plex transcode those tracks.

Set environment overrides in a `.env` file beside `docker-compose.yaml` and rerun the Compose command above. Check `/health` on the web UI port for the running version. Include the renderer model, SonoPlay version, and a short redacted excerpt from `docker compose logs --tail=100 sonoplay` when [reporting an issue](https://github.com/aquantumofdonuts/sonoplay/issues).

## Develop

Use Python 3.12, the version used by the Docker image.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -e '.[dev]'
python -m pytest -q
```

Run the app from the repository root with `python main.py`.

[Releases](https://github.com/aquantumofdonuts/sonoplay/releases) · [Changelog](CHANGELOG.md) · [GPL-3.0-or-later](LICENSE)

Originally forked from [songchenwen/plexdlnaplayer](https://github.com/songchenwen/plexdlnaplayer).
