# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.0] - 2026-12-28

### Added
- **Firmware version** on the device page — the bar's main software version
  (`UPDATE_VIEW_INFO` → `o_system_ver.s_main`) now shows as the device's
  *Firmware* field, the same value as the LG app's *Software Version* screen.
- **Firmware version sensors** (diagnostic) — one each for the main firmware
  (`s_main`), the microcontroller firmware (`s_micom`) and the Google Cast build
  (`s_c4a`), so a silently-applied firmware update is visible in Home Assistant
  (with its own history) without opening the LG app.

### Changed
- The poll now also requests `UPDATE_VIEW_INFO` (one extra read per cycle), which
  carries the version report and the bar's own `b_update` "update available" flag.

## [1.1.0] - 2026-12-27

### Added
- **Content format** sensor — the decoded format of the current audio
  (`s_audio_source`), e.g. *PCM*, *Dolby Atmos*, *DTS*. This is the small format
  chip the LG app shows under the sound mode; it follows the incoming stream in
  real time.
- **Spotify Connect** binary sensor — on while something is streaming to the bar
  over Spotify Connect (`b_spotify_connect`).
- **WOWCAST** binary sensor (diagnostic) — whether the LG WOWCAST wireless
  TV↔soundbar audio link is connected (`b_wow_connect`).
- **Room calibration** sensor (diagnostic) — the AI Room Calibration state
  (`i_calibration_status`: idle / measuring / processing / calibrated), with live
  progress as an attribute while a measurement runs.

### Notes
- All four are **read-only**: the local protocol reports them but exposes no
  usable setter. Room calibration is measured with the **phone's microphone** via
  the LG app, so Home Assistant reads its state but can't start it; Sound
  Diagnosis, Google Cast, Spotify Connect and TV remote-share setup also stay in
  the app. (A live wire capture of a calibration run on an S80TR informed the
  state mapping: `i_calibration_status` 0→1→2→3.)

### Tests
- The content-format sensor trims the value and follows the stream; the room-
  calibration sensor maps `i_calibration_status` and shows progress while
  measuring; the status binary sensors read their fields; and no calibration
  sensor is created on a bar that doesn't report the field.

## [1.0.4] - 2026-12-21

### Fixed
- The **Input** select showed *unknown* while the TV played over **HDMI eARC**:
  an S80TR reports input 20 for it but doesn't list it among its inputs. ID 20
  is now named **HDMI eARC**, and the current input is always shown, even when
  the bar doesn't list it (also in the media player's source list).

### Tests
- An unlisted current input is shown by name instead of *unknown*.

## [1.0.3] - 2026-12-21

### Added
- **Sound mode** and **Input** select entities, with the same lists as the
  media player. They have no entity category, so Home Assistant shows them
  under **Controls** on the device page, next to the media player.

### Changed
- Sound modes the LG app never offers ("User" and IDs without a known name,
  e.g. 23–25 on an S80TR) are no longer listed, in the selects or in the
  media player's sound-mode list. A bar that is in one of them still shows it
  as the current mode.
- The input and sound-mode name tables moved to `names.py`, shared by the
  media player and the selects.

### Tests
- The selects are controls (no entity category), read the bar's state, and
  send `i_curr_eq` / `i_curr_func`; hidden modes are left out and the current
  one is kept.

## [1.0.2] - 2026-12-21

### Changed
- **New domain: `lg_soundbar_improved`** (folder
  `custom_components/lg_soundbar_improved/`), so the fork can be installed
  next to upstream's `lg_soundbar_plus`. Setups made with 1.0.0/1.0.1 (which
  used `lg_soundbar_plus`) are not carried over: add the soundbar again
  under **LG Soundbar Improved**, delete the old entry, and rename the new
  entities to the old IDs if automations use them. See the README, "Next to
  upstream, or switching from it". Don't set up the same bar in both
  integrations.

## [1.0.1] - 2026-12-21

### Changed
- The fork is now called **LG Soundbar Improved**, in HACS and in Home
  Assistant's integration list, instead of upstream's "LG Soundbar Plus", so
  the two can't be mistaken for each other. The domain (`lg_soundbar_plus`)
  is unchanged, so existing config entries and entity IDs are kept.

## [1.0.0] - 2026-12-21

First release of the improved fork
([calexandru2018/ha-lg-soundbar-improved](https://github.com/calexandru2018/ha-lg-soundbar-improved)),
based on upstream 0.1.8. The changes were written with Claude Code; use at your
own risk.

### Added
- **Surround** switch (`b_rear`, written via `SETTING_VIEW_INFO`) — the app's
  "Surround Sound Setting": sound is output through all connected speakers.
  Created only when the bar reports `b_rear`. Reported and verified on a DS90TR
  (issue #1).

### Fixed
- **Dead connections are now detected and reopened.** If the bar dropped off
  the network without closing the socket (half-open TCP, e.g. after a deep
  standby), the listener blocked in `recv` forever: every command failed with
  `BrokenPipeError` and the entities kept showing the last known state (often
  "off") until Home Assistant was restarted. The client now uses TCP keepalive,
  a read timeout derived from the scan interval, and drops the socket when a
  send fails, so it reconnects on its own.
- **Entities go unavailable while the bar is unreachable** instead of showing
  stale state: a lost connection marks the coordinator failed right away, and a
  poll the bar doesn't answer no longer returns the cached values.
- Commands sent while disconnected raise a clear `HomeAssistantError` instead
  of a traceback.
- If the bar can't be reached when Home Assistant starts, setup is retried
  (`ConfigEntryNotReady`) instead of coming up with missing entities.
- The connection thread now stops when the integration is unloaded or Home
  Assistant shuts down, instead of lingering in its reconnect back-off.

### Tests
- Integration tests that run the integration inside Home Assistant
  (`tests/test_init.py`) and connection-lifecycle tests against a fake soundbar
  (`tests/test_connection.py`). CI runs lint, format check and all tests on
  Python 3.14 on every push and pull request.

## Upstream history

Releases of [diogolccsilva/ha-lg-soundbar](https://github.com/diogolccsilva/ha-lg-soundbar),
which this fork is based on.

## [0.1.8] - 2026-06-27

### Added
- **Display brightness** select (`i_back_light`) for the front-panel display:
  Auto brightness (`0`), Auto off (`1`), Always on (`2`). Confirmed by app
  capture (`0` at rest; app cycled `1`/`2`). Adds the `select` platform.

## [0.1.7] - 2026-06-27

### Added
- **Voice feedback** switch (`b_voice_feedback`) — toggles the soundbar's
  voice/beep prompts. It's a plain setting with no precondition, so it's exposed
  directly (this corrects the earlier roadmap note, which mistook it for the
  app's conditionally-greyed Dialog Control).

### Docs
- Replaced the inaccurate "Voice feedback" roadmap entry with a note that the
  app greys some controls out by audio type (e.g. Dialog level with DTS:X) while
  the integration leaves them usable, since the bar still accepts the write.

## [0.1.6] - 2026-06-27

### Fixed
- **AV sync wire scaling.** The bar stores AV sync as `1`–`30` steps of 10 ms
  each, not the raw millisecond value. The control still shows milliseconds
  (0–300 ms, 10 ms steps) but now divides by 10 before sending (and multiplies
  on read), so the value written to the bar is correct.

## [0.1.5] - 2026-06-27

### Added
- **AV sync** control — a `number` for the audio delay (0–300 ms, 10 ms steps),
  to correct lip-sync. The bar doesn't report bounds for this field, so the
  known LG range is used.
- **Sound-mode names** for newer IDs confirmed on the S95TR: `19` AI Sound Pro,
  `21` Sports, `22` Game, `26` Clear Voice Pro. The equaliser map is now an
  explicit ID→name mapping so newer bars' higher IDs resolve correctly; unknown
  IDs still fall back to a stable generic label.

### Changed
- **Tone controls (bass / middle / treble)** moved back under *Configuration*
  alongside the channel levels (reverts the 0.1.3 placement).

### Notes
- Selecting a sound mode the bar doesn't support for the current source/content
  makes it revert to its default (e.g. AI Sound Pro). This is the soundbar's
  behaviour, not a bug.
- **Voice feedback** (`b_voice_feedback`) is on the roadmap: in the app the
  toggle can be greyed out, implying a pre-condition that must be mirrored before
  it can be exposed reliably.

## [0.1.4] - 2026-06-27

### Fixed
- **Power off.** `b_powerkey` is explicit, not a toggle: `true` powers on,
  `false` powers off (confirmed by app capture). `turn_off` now sends `false`
  instead of `true`, so turning the bar off works. Removed the state guards so
  the command always reaches the bar.

## [0.1.3] - 2026-06-27

### Changed
- **Tone controls (bass / middle / treble)** now appear in the primary
  *Controls* section instead of *Configuration*, grouping them separately from
  the per-channel level sliders (which stay under *Configuration*). Note: Home
  Assistant's device page only has fixed buckets (Controls / Configuration /
  Diagnostic / Sensors); a custom-named "Tone" section can be made on a
  dashboard using a Sections view.

## [0.1.2] - 2026-06-27

### Fixed
- **Speaker level / EQ scaling.** The bar encodes level fields as a 0-based wire
  value (`0` == the channel minimum); the real value is offset by the reported
  `min`. The integration now converts both ways (`displayed = raw + min`,
  `wire = displayed - min`), so sliders show correct values and write correct
  ones. Confirmed by app capture: dragging the woofer (range `-15..6`) to its
  extremes sent raw `21` (=+6) and `0` (=-15). This also corrects symmetric
  channels (rear/center/side) that previously appeared pinned at max when they
  were actually at 0, and the bass tone (raw `12` == +6).

## [0.1.1] - 2026-06-27

### Added
- **Power on/off** on the media player. The bar is woken with a momentary
  "power key" press (`SPK_LIST_VIEW_INFO` → `b_powerkey: true`), captured from
  the official app — `b_powerstatus` is read-only and can't be set directly.
  Works because the soundbar stays reachable on Wi-Fi in standby. Calls are
  guarded by the current power state so they only toggle when needed.

## [0.1.0] - 2026-06-27

Initial release. Local control of LG soundbars over TCP port 9741 (no cloud, no
ThinQ account), built and verified against an **LG S95TR**.

### Added
- Self-contained, AES-encrypted protocol client with full-frame reads and
  automatic reconnect (derived from `google/python-temescal`, Apache-2.0).
- A single soundbar **device** exposing:
  - a **media player** (volume, mute, source, sound mode),
  - **per-channel level** controls created from the channels the bar reports
    (woofer, center, side, top, rear, rear side, rear top, dialog),
  - **EQ tone** controls (bass, middle, treble), and
  - **sound-processing switches** (Neural:X, DRC, Night mode, Auto volume,
    Auto power).
- UI config flow (enter the soundbar IP; it's verified via `PRODUCT_INFO`) and
  an options flow for the safety-net poll interval.
- Real-time state via the soundbar's push updates, with a periodic resync.

### Notes
- Surround channel levels map 1:1. The **woofer** and **bass** values are
  reported on a different scale than their stated min/max; they're clamped to
  the reported range and logged at debug level pending hardware confirmation.
- Newer sound-mode/source IDs that the protocol map doesn't name are shown with
  a stable generic label (e.g. "Mode 26") and still select correctly.
