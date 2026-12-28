# Changelog

All notable changes to GX6 Turbo. Speeds quoted are estimates unless marked
"measured".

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
