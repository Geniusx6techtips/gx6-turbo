# GX6 Turbo v1.2.0 — Linux + Windows

**Run a bigger LLM on the GPU you already own.**

Created by GeniusX6 (Adhip Pandey).

> GX6 Turbo by GeniusX6 (Adhip Pandey) is an independent, unofficial
> app. It is not affiliated with, endorsed by, or sponsored by
> Microsoft, NVIDIA, the Ollama project, or the llama.cpp project.
> All product and company names are trademarks of their respective
> owners and are used only to describe compatibility.

GX6 Turbo now checks for its own updates and shows its changelog, so
every future release reaches you the same way: a plain notice with
what changed and the right installer for your system. Nothing is
ever installed automatically — you download and run the installer
yourself.

## What's new in v1.2.0

- **Update check:** on normal runs, GX6 Turbo checks GitHub
  Releases for a newer version at most once a day, in the background
  with a short timeout. Offline? It stays silent and the tool works
  exactly as before. Turn it off with `GX6_TURBO_NO_UPDATE_CHECK=1`.
  When an update exists you see the new version, a summary of the
  release notes, and the download link for your platform's
  installer (`.deb` on Linux, `.exe` on Windows).
- **`gx6-turbo check-update [--download]`** — check right now and,
  if you say yes, download the right installer (size-checked before
  it's kept). It never runs the installer for you.
- **`gx6-turbo --version`** and **`gx6-turbo changelog`** —
  `CHANGELOG.md` is now bundled by every install path.
- **`RELEASING.md`** — the exact publish flow (version bump,
  changelog, tests, `.deb`/`.exe` builds, `SHA256SUMS.txt`, tag,
  release assets) so updates and changelogs ship the same way
  every time.
- **New GX6 family icon and banner** — amber bolt, red speed bars,
  red "6" chip on the shared gx-black tile. Same app, same
  settings; updates keep working as before.
- 33/33 unit tests passing (12 new updater tests: version compare,
  release parsing, platform asset selection, offline/rate-limit
  handling, download checks).

Everything from v1.1.0 is still here: cross-platform hardware
profiler, strategy engine with exact llama.cpp + Ollama commands,
MoE expert offloading, speculative decoding, request router +
cache, expert-cache simulator, and benchmark harness.

## Install / update

Already have GX6 Turbo? Run `gx6-turbo check-update` (v1.2.0+) or
just install over the top — settings and files are kept.

**Linux (Debian/Ubuntu) — `.deb` attached to this release:**
```sh
curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/v1.2.0/gx6-turbo_1.2.0_all.deb
sudo apt install ./gx6-turbo_1.2.0_all.deb
gx6-turbo --version
```

**Copy-paste one-liner — Linux** (user-space, no sudo, safe to re-run):
```sh
curl -fsSL https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.sh | bash
```

**Windows:** the v1.2.0 `.exe` installer is not attached to this
release yet (no Windows cross-compiler was available on the build
machine, and a stale installer is never shipped as a new version).
Use the PowerShell one-liner instead — user-space, no admin, needs
Python 3.10+:
```powershell
irm https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.ps1 | iex
```
The `.exe` will be attached to this same release once built; it is
not code-signed yet, so Windows SmartScreen may warn on first run —
verify downloads against `SHA256SUMS.txt` attached to this release.

**From source**
```bash
git clone https://github.com/Geniusx6techtips/gx6-turbo
cd gx6-turbo && ./install.sh        # Linux
# Windows PowerShell: .\install.ps1
gx6-turbo profile
```

Then `gx6-turbo plan` for your model pick and exact run commands,
and `gx6-turbo changelog` for the full history.

## Honest limits

- The update check only notifies and (with your yes) downloads.
  Installing is always your explicit step — no silent updates.
- Speed still depends on your card. Software reads fewer bytes per
  token; it cannot invent memory bandwidth.
- Windows support is unit-tested, not yet measured on a wide range
  of real Windows hardware, and the `.exe` is unsigned. Please open
  an issue with your GPU and results.
- v1 is the planner/router/simulator/benchmark layer. The one-click
  auto-tuner is v2 on the roadmap.

## Roadmap

- **v2:** one-click auto-tuner, real expert-cache integration
- **v3:** agent harness integration (memory, skills, scheduled maintenance)
- **v4:** expert prefetch predictor, smarter draft models, community hardware profiles

⭐ Star the repo if it helped — and open an issue if it didn't.

📺 Watch it built and tested: [Geniusx6 Tech on YouTube](https://www.youtube.com/@geniusx6)

*Created by GeniusX6 (Adhip Pandey). MIT licence.*
