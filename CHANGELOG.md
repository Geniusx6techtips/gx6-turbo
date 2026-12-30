# Changelog

All notable changes to Boost GX6 (formerly GX6 Turbo — same app,
new name from v1.3.0; the `gx6-turbo` command, repository and
installer filenames are unchanged). Entries before v1.3.0 keep the
old name, as released. Speeds quoted are estimates unless marked
"measured".

## v1.3.0 — 2026-12-30

New name, same app — plus GX design system polish across CLI, GUI,
docs and banner. Same engine, same updater — nothing about planning,
routing, simulation, benchmarking or update behaviour changed.
Created by GeniusX6 (Adhip Pandey).

### Added
- **New name: Boost GX6** (formerly GX6 Turbo). Display name only:
  titles, GUI, README, banner, changelog and release notes now say
  Boost GX6. The command stays `gx6-turbo`, and the repository
  (`Geniusx6techtips/gx6-turbo`), package name and installer
  filenames (`gx6-turbo_1.3.0_all.deb`,
  `gx6-turbo-1.3.0-setup.exe`) are unchanged, so the updater,
  settings and scripts keep working. Icon and GeniusX6 credit
  unchanged.
- **Desktop GUI:** `gx6-turbo gui` opens a GX-styled window (stdlib
  Tkinter; `python3-tk` on Linux, recommended by the `.deb`). Profile,
  Plan, Explain, Changelog and About buttons run the exact same code
  as the CLI, with labelled WORKING / OK / ERROR status, an empty
  state before the first action, and a plain error message (never a
  crash) if Tkinter or a display is missing. The Linux desktop
  launcher now opens the GUI, with right-click actions for profile,
  explain, about and check-update.
- **Consistent output cards and tables:** profile, plan, experts,
  route, bench, explain and about share one card layout; GPUs and
  benchmark runs are aligned tables. Copy-paste commands print in
  full below the plan card, never truncated.
- **Labelled states:** loading spinner on slow steps (stderr only),
  `EMPTY:` state when no GPU/runs are found (with next step),
  `WARNING:` when the reference PC is substituted, and clean
  `ERROR:` messages with a hint instead of tracebacks.
- **Accessibility:** status is never colour alone (OK / NOTE /
  WARNING / ERROR in words). `--plain` / `GX6_TURBO_PLAIN=1` gives
  ASCII-only output for screen readers; `--no-color`, `NO_COLOR` and
  `GX6_TURBO_NO_COLOR=1` disable colour.
- **One-time tips:** each command shows its tip once, then never
  again (stderr, terminal only). `gx6-turbo tips` reviews them,
  `gx6-turbo tips --reset` re-arms them, `GX6_TURBO_NO_TIPS=1`
  turns them off.
- **`gx6-turbo about`** (also `--about`): version, credit, MIT
  licence, artwork provenance, links and trademark notes in one card.
- **`--json` / `--card`** on profile/experts/bench. Piped output is
  still JSON exactly as before, so scripts keep working; a terminal
  gets the card view.
- Banner regenerated with the v1.3 CLI + GUI chip; design tokens
  (`GX_COLORS`) are shared between the app and
  `assets/generate_banner.py`. Screenshots/renders in
  `screenshots-v1.3/`.
- 13 new unit tests (new-name/alias + unchanged command/assets,
  design system, plain/ASCII mode, NO_COLOR,
  one-time tips, about/explain, renderers, empty-GPU state, GUI text,
  CLI JSON + clean errors) — 46 tests total, all passing.

### Honest limits
- The GUI is a front end to the same planner — it does not run
  models itself, and plan speeds are still estimates to verify with
  `gx6-turbo bench`.
- Windows: `install.ps1` is updated for v1.3.0 (GUI included), but
  the v1.3.0 `.exe` installer is not built yet — no Windows
  cross-compiler was available on the build machine, and a stale
  installer is never shipped as a new version. Windows remains
  unit-tested rather than measured on real Windows hardware.
- Updates still only notify and (with your yes) download; the
  installer is never run automatically.

## v1.2.0 — 2026-12-29

Update check + changelog + publish flow. Created by GeniusX6
(Adhip Pandey).

### Added
- **Update check:** on normal runs GX6 Turbo checks GitHub Releases
  (`releases/latest`) for a newer version at most once a day, in the
  background with a short timeout. Offline or rate-limited checks are
  silent and never break or meaningfully delay the tool. Set
  `GX6_TURBO_NO_UPDATE_CHECK=1` to turn the background check off.
  When a newer release exists it shows the new version, a summary of
  the release notes, and the download link for your platform's
  installer (`.deb` on Linux, `.exe` on Windows).
- **`gx6-turbo check-update [--download]`** (also `--check-update`):
  check right now; if a newer version exists, it offers to download
  the right installer (prompt, or `--download` to skip the prompt).
  The installer is **never run automatically** — you run it yourself.
  Downloads are size-checked before being kept.
- **`gx6-turbo --version`** / `gx6-turbo version`, and
  **`gx6-turbo changelog`** (also `--changelog`): `CHANGELOG.md` is
  now bundled by every install path (`.deb`, `.exe`, `install.sh`,
  `install.ps1`), with an embedded summary as fallback.
- **`RELEASING.md`:** the exact, repeatable publish flow — version
  bump, changelog, tests, building the `.deb`/`.exe`, `SHA256SUMS.txt`,
  tag `vX.Y.Z`, release assets — so every published release reaches
  the updater the same way.
- **New GX6 family icon and banner:** amber bolt with white core,
  red speed bars and the red "6" chip on the shared gx-black tile,
  matching the other GX6 apps. Same app, same settings — updates
  keep working. Banner regenerated by `assets/generate_banner.py`
  (code-drawn, DejaVu Sans; provenance documented in the script).
- 12 updater unit tests (version compare, release-JSON parsing,
  platform asset selection, notes summary, offline/rate-limit
  handling, throttle/opt-out, download size check) — 33 tests total,
  all passing.

### Honest limits
- The update check only *notifies and downloads*; installing is
  always your explicit step. There is no silent/auto install.
- Windows: the `.exe` installer is not code-signed yet (SmartScreen
  may warn), and Windows support remains unit-tested rather than
  measured on real Windows hardware — please report issues.

## v1.1.0 installers — 2026-12-26

Packaging update, same v1.1.0 code. Created by GeniusX6 (Adhip Pandey).

### Added
- **Linux `.deb` installer** (`gx6-turbo_1.1.0_all.deb`): installs
  `/usr/bin/gx6-turbo`, payload in `/usr/share/gx6-turbo/`, docs and a
  man page. Depends only on `python3 (>= 3.10)`.
- **Windows `.exe` installer** (`gx6-turbo-1.1.0-setup.exe`): native
  per-user installer (no admin) to `%LOCALAPPDATA%\GX6\Turbo`, adds a
  `gx6-turbo.cmd` shim, appends `bin\` to the user PATH, and registers
  an uninstaller in Settings → Apps. Still needs Python 3.10+; the
  installer warns if it's missing. Not code-signed yet, so SmartScreen
  may warn on first run.
- Reproducible packaging in `packaging/`: `build-deb.sh`,
  `build-exe.sh` + `installer.c`, and an equivalent `installer.nsi`
  for NSIS on Windows. SHA256 checksums ship as `SHA256SUMS.txt`.
- **Copy-paste one-liners:** `install.sh` / `install.ps1` now work
  piped (`curl -fsSL …/install.sh | bash`,
  `irm …/install.ps1 | iex`) as well as from a clone — user-space,
  no sudo/admin, idempotent, deletes nothing.

### Honest limits
- The `.deb` is build- and extract-tested on Linux; the `.exe` is a
  verified Windows PE binary with the payload embedded, but it has not
  yet been run on a real Windows machine. Please report issues.

## v1.1.0 — 2026-12-26

Windows support. Created by GeniusX6 (Adhip Pandey).

### Added
- Cross-platform core: OS detection; Windows GPU profiling via
  `nvidia-smi.exe` (System32 / legacy NVSMI paths, PATH not required);
  Windows RAM via `GlobalMemoryStatusEx` (ctypes, stdlib only) with a
  PowerShell CIM fallback; Windows CPU name.
- Windows command generation: `llama-server.exe` with `.\models\*.gguf`
  paths (llama.cpp flags identical to Linux) and PowerShell
  `$env:OLLAMA_...` variables, with tray-app/model-folder notes.
  `gx6-turbo plan|profile --os windows|linux|auto` prints commands for
  either platform from either machine.
- `install.ps1`: PowerShell installer, user-space only
  (`%LOCALAPPDATA%\GX6\Turbo`), no admin, adds a `gx6-turbo.cmd` shim and
  the user PATH entry.
- 6 Windows unit tests (mocked OS detection, nvidia-smi candidates,
  PowerShell RAM parsing, Windows/Linux plan commands) — 21 tests total,
  all passing on Linux.

### Honest limits of v1.1
- Windows support is unit-tested but **not yet measured on real Windows
  hardware**. Please report issues with `gx6-turbo profile` output.

## v1.0.0 — 2026-12-26

First public release: the planner/router/simulator layer.

### Added
- Hardware profiler (`profile`): NVIDIA GPUs via `nvidia-smi`, RAM, CPU;
  bandwidth budget with per-variant GPU bandwidth table (e.g. RTX 3050 6GB =
  168 GB/s, 8GB = 224 GB/s).
- Strategy engine (`plan`): fits-one-GPU / split-both-GPUs /
  MoE-expert-offload / layer-streaming / does-not-fit, with exact llama.cpp
  and Ollama commands (current flag names, Dec 2026).
- Request router (`route`): instant shortcut / fast model / big model
  classification, plus a normalised-prompt response cache with TTL.
- MoE hot-expert cache simulator (`experts`): LRU cache over synthetic
  skewed routing; hit rate, VRAM/RAM bytes per token, estimated tok/s
  ceiling.
- Benchmark harness (`bench`): TTFT and tok/s against an Ollama endpoint.
- Simple-English explainer (`explain`).
- User-space installer (`install.sh`): no sudo, deletes nothing.
- 15 unit tests covering profiler parsing, physics, strategy selection,
  router, cache, expert simulation and mock benchmarking.

### Honest limits of v1
- Printed tok/s are physics estimates (bandwidth ÷ bytes-per-token, 75%
  efficiency, labelled fudge factors), not measurements.
- Expert-cache results are simulated, not instrumented from a real engine.

## Roadmap

### v2 — Auto-tuner + real expert-cache integration (planned)
One-click installer; measured auto-tuning of quant/context/split/offload on
the user's machine; integration with llama.cpp MoE expert-cache options;
published measured benchmarks from the reference dual-RTX-3050 PC.

### v3 — Agent harness + voice (planned)
Hermes-style agent harness as frontline worker (memory, skills, maintenance
tools with approval gates + audit), wake-word voice with barge-in. Routine
jobs stay instant via the v1 router.

### v4 — Prediction + community profiles (planned)
Expert prefetch predictor, EAGLE/MTP draft heads where available,
community hardware/model profiles to calibrate estimates with real data.
