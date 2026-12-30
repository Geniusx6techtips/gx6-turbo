# Boost GX6 v1.3.0 — Linux + Windows

**Run a bigger LLM on the GPU you already own.**

Created by GeniusX6 (Adhip Pandey).

> Boost GX6 by GeniusX6 (Adhip Pandey) is an independent, unofficial
> app. It is not affiliated with, endorsed by, or sponsored by
> Microsoft, NVIDIA, the Ollama project, or the llama.cpp project.
> All product and company names are trademarks of their respective
> owners and are used only to describe compatibility.

**Same app, new name: Boost GX6** (formerly GX6 Turbo). The command
stays `gx6-turbo`, and the repository, package and installer
filenames are unchanged — updates, settings and scripts keep
working. Same icon, same GeniusX6 credit.

v1.3.0 is the professional-polish release: one GX design system
across the CLI, a new desktop GUI, the docs and the banner. Same
engine and same updater as v1.2.0 — planning, routing, simulation,
benchmarking and update behaviour are unchanged, and piped output is
still JSON exactly as before.

## What's new in v1.3.0

- **New name: Boost GX6** — display name only (titles, GUI, README,
  banner, docs). Command `gx6-turbo`, repo
  `Geniusx6techtips/gx6-turbo` and installer filenames
  (`gx6-turbo_1.3.0_all.deb` / `gx6-turbo-1.3.0-setup.exe`)
  unchanged, so `gx6-turbo check-update` from GX6 Turbo v1.2.0
  finds this release as normal.

- **Desktop GUI** — `gx6-turbo gui` opens a GX-styled window
  (Profile / Plan / Explain / Changelog / About) running the exact
  same code as the CLI, with labelled WORKING / OK / ERROR status
  and a proper empty state. Needs Tkinter (standard Python;
  `python3-tk` on Linux, recommended by the `.deb`); without it, the
  command says so plainly and points at the CLI. The Linux desktop
  launcher opens the GUI, with right-click actions.
- **Consistent cards and tables** — profile, plan, experts, route,
  bench, explain and about share one card layout; GPUs and benchmark
  runs are aligned tables; copy-paste commands print in full, never
  truncated.
- **Labelled states** — loading spinner on slow steps, `EMPTY:`
  when no GPU/runs are found (with the next step), `WARNING:` when
  the reference PC is substituted, clean `ERROR:` messages with a
  hint instead of tracebacks. Meaning is never colour alone.
- **Accessibility** — `--plain` / `GX6_TURBO_PLAIN=1` ASCII-only
  output for screen readers; `--no-color`, `NO_COLOR` and
  `GX6_TURBO_NO_COLOR=1` disable colour.
- **One-time tips** — each command shows its tip once, then never
  again. `gx6-turbo tips` / `tips --reset` / `GX6_TURBO_NO_TIPS=1`.
- **`gx6-turbo about`** — version, credit, MIT licence, artwork
  provenance, links and trademark notes in one card.
- **`--json` / `--card`** output choice on profile/experts/bench.
- Banner regenerated (v1.3 CLI + GUI chip); screenshots/renders in
  `screenshots-v1.3/`. 46/46 unit tests passing.

Everything from v1.2.0 is still here: background update check (once
a day, silent offline), `check-update [--download]` that never runs
the installer for you, bundled changelog, cross-platform profiler,
strategy engine with exact llama.cpp + Ollama commands, MoE
expert offloading, speculative decoding, request router + cache,
expert-cache simulator, and benchmark harness.

## Install / update

Already have it as GX6 Turbo? Run `gx6-turbo check-update` (v1.2.0+) or
just install over the top — settings and files are kept.

**Linux (Debian/Ubuntu) — `.deb` attached to this release:**
```sh
curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/v1.3.0/gx6-turbo_1.3.0_all.deb
sudo apt install ./gx6-turbo_1.3.0_all.deb
gx6-turbo --version
gx6-turbo gui
```

**Copy-paste one-liner — Linux** (user-space, no sudo, safe to re-run):
```sh
curl -fsSL https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.sh | bash
```

**Windows:** the v1.3.0 `.exe` installer is not attached to this
release yet (no Windows cross-compiler was available on the build
machine, and a stale installer is never shipped as a new version).
Use the PowerShell one-liner instead — updated for v1.3.0, GUI
included, user-space, no admin, needs Python 3.10+:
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

- The GUI is a front end to the same planner — it does not run
  models itself, and plan speeds are estimates to verify with
  `gx6-turbo bench`.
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
