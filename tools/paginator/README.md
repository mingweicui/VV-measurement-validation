# paginator — Measurement prompter

**Part of:** [VV-measurement-validation](../../README.md)

## Purpose

An offline, single-file HTML **prompter** that drives blinded on-device measurement. It
advances through entries in the fixed order defined by each tier's execution list — for the
SPH tier, the planned round → batch → condition schedule — and for each entry shows the
target ID, measurement type, point-placement order, acquisition condition, and the entry's
position within the run, but **never** coordinates or scalar truth. Acquisition order and
blinding are therefore enforced by the tool rather than left to operator discipline. It
spans all four tiers as selectable modes so one tool guides every acquisition.

## Modes

`SPH-Pilot` · `SPH` · `CTP404` · `RPH` — selected by the buttons at the top. Each mode
loads its tier's execution sequence:

| Mode | Source |
|---|---|
| SPH-Pilot | `../../MCVV-SPH-pilot/data/pilot_sequence.json` |
| SPH | `../../MCVV-SPH/execution_list.json` (570 formal + fatigue sentinels) |
| CTP404 | `../../CatPhan504-CTP404/execution_list_ctp404.json` |
| RPH | `../../MCVV-RPH/execution_list_rph.json` |

## Features

- **Batch dropdown** (right of the mode tabs): jump to any batch of the current mode, with a
  **two-step confirmation** so an accidental selection cannot lose your place.
- **Progress auto-save**: the current position is persisted per mode in `localStorage` on
  every move (and on page hide), and restored on reopen.
- Keyboard / click navigation, `G` go-to-entry, `F` fullscreen, batch-change flash card.

## Files

| File | Description |
|---|---|
| `build_index.py` | Generator — reads the four execution lists and writes `index.html` |
| `index.html` | Generated single-file prompter (regenerate; do not hand-edit) |
| `serve.command` | macOS launcher that serves the folder over `http://localhost` |
| `serve.bat` | Windows launcher that serves the folder over `http://localhost` |
| `VV paginator.webloc` | macOS bookmark to the served page (`http://localhost:8000`) |
| `VV paginator.url` | Windows bookmark to the served page (`http://localhost:8000`) |

## Usage

```bash
python build_index.py     # (re)generate index.html from the current execution lists
```

Serve the folder, then open the bookmark for your platform — **macOS:** double-click
`serve.command`, then `VV paginator.webloc`; **Windows:** double-click `serve.bat`, then
`VV paginator.url`. Both bookmarks default to `http://localhost:8000` for desktop use. To drive
measurement on a head-mounted or handheld device over the LAN, open instead the
`http://<host-LAN-IP>:8000/index.html` address that the launcher prints (the IP is per-network,
so it is not baked into the bookmarks).

Open `index.html` via the served address (`http://localhost`) rather than `file://` —
some browsers do not persist `localStorage` for `file://` origins, which would defeat
progress saving. RPH/CTP404 entries are normalized to the common prompter schema at build
time; no coordinates or truth are embedded in any mode.

## Licensing

Code — MIT. See [`../../LICENSE-CODE`](../../LICENSE-CODE).
