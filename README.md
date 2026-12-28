# LG Soundbar over local network — Home Assistant integration (improved fork)

[![hacs][hacs-badge]][hacs] [![validate][validate-badge]][validate-workflow] [![tests][tests-badge]][tests-workflow]

> [!WARNING]
> **Built with Claude Code — use at your own risk.** The changes in this fork
> were written with [Claude Code](https://claude.com/claude-code), Anthropic's
> AI coding assistant, and reviewed by the maintainer. They are unit-tested,
> but this is an unofficial integration provided **as is, without warranty of
> any kind** (see [LICENSE](LICENSE)). It sends commands to your soundbar; you
> are responsible for what it does in your home.

This is a fork of
[`diogolccsilva/ha-lg-soundbar`](https://github.com/diogolccsilva/ha-lg-soundbar)
("LG Soundbar Plus"). It is a **separate integration** with its own domain,
`lg_soundbar_improved`, so it can be installed next to upstream, and adds:

- **Its own domain** (`lg_soundbar_improved`), so it can sit next to upstream
  in HACS and Home Assistant.
- **Reliable reconnects.** Upstream can get stuck on a dead connection (the bar
  drops off the network without closing the socket, e.g. after a deep standby):
  every command then fails with `BrokenPipeError` and the entities keep showing
  their last state, often "off", until Home Assistant is restarted. This fork
  detects that (TCP keepalive, a read timeout, failed sends) and reconnects on
  its own.
- **Honest state.** While the bar is unreachable its entities show
  *unavailable* instead of stale values, commands give a clear error, and if
  the bar is unreachable when Home Assistant starts, setup is retried instead of
  coming up with missing entities.
- **Surround switch** (upstream
  [issue #1](https://github.com/diogolccsilva/ha-lg-soundbar/issues/1)): the
  app's "Surround Sound Setting", on bars that report it.

See [`CHANGELOG.md`](CHANGELOG.md) for details. Fixes are offered back to
upstream where they fit.

A **local** Home Assistant integration for LG soundbars that talks to the bar
directly over your network (**TCP port 9741**, the legacy "LG Soundbar / WiFi
Speaker" protocol) — **no cloud, no ThinQ account, no phone app**.

It exposes the settings the official app has but the built-in `lg_soundbar`
integration does not — most notably the **per-channel speaker levels**
(subwoofer, center, side, rear, height, dialog) — as proper Home Assistant
controls.

Upstream was built and verified against an **LG S95TR** (9.1.5); this fork is
used with an **LG S80TR**.

## Features

A single Home Assistant **device** per soundbar, with:

- **Media player** — power on/off, volume, mute, input/source, and sound mode.
- **Sound mode and Input selects** — the same lists as the media player, as
  their own entities under **Controls** on the device page (easy to use in
  dashboards and automations).
- **Per-channel level controls** — one `number` per channel your bar reports
  (woofer, center, side, top, rear, rear side, rear top, dialog). Ranges come
  from the soundbar itself.
- **EQ tone** — bass, middle, treble.
- **AV sync** — audio delay (0–300 ms) to fix lip-sync.
- **Sound-processing switches** — Neural:X, Dynamic Range Control, Night mode,
  Auto volume, Auto power, Voice feedback, Surround (all connected speakers;
  only on bars that report it).
- **Display brightness** — front-panel mode (Auto brightness / Auto off /
  Always on).
- **Content format** — a sensor showing the decoded format of what's playing
  (PCM, Dolby Atmos, DTS, …): the little format chip the LG app shows under the
  sound mode.
- **Status sensors** — read-only: *AI Room Calibration* state (idle / measuring /
  processing / calibrated, with live progress while it runs), *Spotify Connect
  active*, and whether the *LG WOWCAST* link is connected.
- **Firmware versions** — the main firmware shows as the device's *Firmware*
  field, and each version (main, micom, Google Cast) also gets its own diagnostic
  sensor, so a silent firmware update is visible without opening the LG app.
- **Real-time updates** — the soundbar *pushes* changes (from the app, remote,
  or front panel), so Home Assistant stays in sync without aggressive polling.

## Supported devices

LG soundbars that speak the local "WiFi Speaker" protocol on TCP `9741`
(SK / SN / S-series, including 2024 models like the **S95TR**). The exact set of
level controls is discovered from each bar, so it adapts to your channel layout.

> Not all LG soundbars expose the same channels; the integration only creates
> controls for the fields your specific model reports.

**Tested on:** an **LG S80TR** with its wireless subwoofer and rear speakers,
on Home Assistant 2026.12 (HA OS). That is the only bar this fork has been
tested on; other models should work if they speak the same protocol, but
aren't verified. Upstream's newer sound-mode IDs were confirmed on an S95TR.

## Requirements

- Home Assistant **2024.6** or newer.
- The soundbar on the **same local network**, reachable on port `9741`.
  Give it a **static/reserved IP** on your router (the protocol has no reliable
  discovery and a changing IP will break the connection).

## Installation

### HACS (recommended)

1. HACS → **⋮** → **Custom repositories**.
2. Add `https://github.com/calexandru2018/ha-lg-soundbar-improved` with
   category **Integration**.
3. Search HACS for **LG Soundbar Improved** and **Download** it. (Upstream is
   listed as "LG Soundbar Plus".)
4. **Restart** Home Assistant.

### Next to upstream, or switching from it

This fork has its own domain and folder (`custom_components/lg_soundbar_improved/`),
so it installs **alongside** upstream (`lg_soundbar_plus`) without conflict.

> [!IMPORTANT]
> Don't set up **the same soundbar** in both integrations. Each one keeps its
> own connection to the bar and they would fight over its state. Use one
> integration per bar.

To move a soundbar from upstream to this fork:

1. Install this fork (above) and restart.
2. **Settings → Devices & Services → + Add Integration → LG Soundbar
   Improved**, and enter the bar's IP. Its entities are created with new IDs.
3. Delete the soundbar's **LG Soundbar Plus** entry (Devices & Services → LG
   Soundbar Plus → ⋮ → Delete). Its old entity IDs are now free.
4. Optionally give the new entities the old IDs (entity → ⚙️ → Entity ID), so
   automations, scripts and dashboards that used them keep working. Set the
   device's area again if you used one.
5. If nothing else uses upstream, remove it from HACS.

### Manual

Copy `custom_components/lg_soundbar_improved/` into your Home Assistant
`config/custom_components/` directory and restart.

## Configuration

1. **Settings → Devices & Services → + Add Integration**.
2. Search for **LG Soundbar Improved**.
3. Enter the soundbar's **IP address**. It's verified by reading the bar's
   product info.

> If you previously used the built-in **LG Soundbars** (`lg_soundbar`)
> integration for this device, remove it to avoid two integrations driving the
> same bar.

## Notes & limitations

- **Power on/off**: supported directly — the bar stays reachable on Wi-Fi in
  standby and is woken via a "power key" press. (If your bar has Wi-Fi standby
  disabled it won't be reachable when off; then use HDMI-CEC or
  [Wake-on-LAN](https://www.home-assistant.io/integrations/wake_on_lan/).)
- **Sound modes**: the bar advertises its available modes and the integration
  maps known IDs to names (e.g. AI Sound Pro, Clear Voice Pro, Sports, Game).
  Modes the LG app never offers are left out of the lists: "User" and IDs
  without a known name (an S80TR advertises 23–25). If the bar is in one of
  them anyway, it's shown as `Mode <id>` so the current mode stays visible. A
  bar only switches to modes valid for the current source/content — selecting an
  unsupported one makes the bar fall back to its default (e.g. AI Sound Pro).
  That's the soundbar's own behaviour, not a limitation of the integration.
- **App-only features**: some things in the LG app have no usable local command
  over port `9741`, so they aren't controls here — **Sound Diagnosis**, and
  **Google Cast** / **Spotify Connect** / **TV remote-share** setup. Where the
  bar reports their *state* it's surfaced as a read-only sensor (Content format,
  Spotify Connect active, WOWCAST connected, Room Calibration state).
- **Room Calibration can't be started from Home Assistant**: the LG app measures
  the room with your **phone's microphone** while the bar plays test tones, so it
  has to be run from the app. The integration *reads* the calibration state
  (idle / measuring / processing / calibrated) but can't trigger it — there's no
  phone in the loop to record the room.
- **Conditional controls**: the app greys some controls out depending on the
  current audio (e.g. **Dialog level** / "Dialog Control" is only offered with
  DTS:X content). The integration doesn't replicate that UI gating — the bar
  still accepts the write, so the control stays usable in Home Assistant.
- **Connection loss**: if the bar stops answering, its entities go
  *unavailable* within about a minute (TCP keepalive) or, at the latest, after
  three scan intervals without a reply, and come back on their own once it
  answers again. If they stay unavailable while the bar is on, check that it
  still answers on port `9741` and that Wi-Fi/network standby is enabled; some
  bars only reopen the port after being unplugged for ~30 s.

## Development

Needs **Python 3.14** (Home Assistant's own requirement).

```bash
python3.14 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements_test.txt
ruff check . && ruff format --check .
pytest
```

The tests in `tests/`:

- `test_protocol.py`: the wire protocol (encryption, framing).
- `test_connection.py`: the connection lifecycle (bar drops the connection,
  silent half-open connection, failed send, shutdown) against a local fake
  soundbar over a real socket.
- `test_init.py`: the integration running inside Home Assistant (via
  [pytest-homeassistant-custom-component](https://github.com/MatthewFlamm/pytest-homeassistant-custom-component))
  with a fake client: setup and retry, entities going unavailable and
  recovering, error messages, and the Surround switch.

GitHub Actions runs lint, format check and the full test suite on every push
and pull request (`.github/workflows/tests.yml`), plus hassfest and the HACS
validation (`.github/workflows/validate.yml`).

## Credits

The integration was created by
[@diogolccsilva](https://github.com/diogolccsilva) in
[`diogolccsilva/ha-lg-soundbar`](https://github.com/diogolccsilva/ha-lg-soundbar);
this fork builds on it. The Surround switch follows the findings reported in
upstream issue #1. The wire protocol is derived from the Apache-2.0 licensed
[`google/python-temescal`](https://github.com/google/python-temescal). See
[`NOTICE`](NOTICE).

## Disclaimer

This is an unofficial, community integration, not affiliated with or endorsed
by LG. "LG" and "ThinQ" are trademarks of their respective owners.

**Use at your own risk.** The software is provided as is, without warranty of
any kind; see [LICENSE](LICENSE).

**AI-assisted.** Upstream was built with AI assistance and tested on real
hardware by its author. The changes in this fork were written with
[Claude Code](https://claude.com/claude-code) (Anthropic) and reviewed by the
fork's maintainer. Read the code before you rely on it.

## License

[MIT](LICENSE)

[hacs]: https://github.com/hacs/integration
[hacs-badge]: https://img.shields.io/badge/HACS-Custom-41BDF5.svg
[validate-badge]: https://github.com/calexandru2018/ha-lg-soundbar-improved/actions/workflows/validate.yml/badge.svg
[validate-workflow]: https://github.com/calexandru2018/ha-lg-soundbar-improved/actions/workflows/validate.yml
[tests-badge]: https://github.com/calexandru2018/ha-lg-soundbar-improved/actions/workflows/tests.yml/badge.svg
[tests-workflow]: https://github.com/calexandru2018/ha-lg-soundbar-improved/actions/workflows/tests.yml
