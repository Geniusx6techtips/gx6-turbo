<p align="center">
  <img src="assets/banner.png" alt="Boost GX6 v1.3, CLI and GUI — run a bigger LLM on the GPU you already own. Measured on dual RTX 3050: Qwen3 30B-A3B MoE 38.1 tok/s." width="100%">
</p>

<p align="center">
  <img alt="Version 1.3" src="https://img.shields.io/badge/version-1.3-E8262D">
  <img alt="Platform: Linux and Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-11161F">
  <img alt="Licence: MIT" src="https://img.shields.io/badge/licence-MIT-22C55E">
  <img alt="Python, standard library only" src="https://img.shields.io/badge/Python-stdlib%20only-38BDF8">
  <img alt="Measured 38.1 tokens per second on dual RTX 3050" src="https://img.shields.io/badge/measured-38.1%20tok%2Fs-22C55E">
</p>

# Boost GX6

**Run a bigger LLM on the GPU you already own — as fast as physics allows.**

Created by GeniusX6 (Adhip Pandey).

> **Same app, new name: Boost GX6** (formerly GX6 Turbo, renamed in
> v1.3.0). The command stays `gx6-turbo`, and the repository,
> package and installer filenames (`gx6-turbo_1.3.0_all.deb`,
> `gx6-turbo-1.3.0-setup.exe`) are unchanged — so updates, settings
> and scripts keep working exactly as before. Same icon, same credit.

> Boost GX6 by GeniusX6 (Adhip Pandey) is an independent, unofficial
> app. It is not affiliated with, endorsed by, or sponsored by
> Microsoft, NVIDIA, the Ollama project, or the llama.cpp project.
> All product and company names are trademarks of their respective
> owners and are used only to describe compatibility.

<p align="center">
  <img src="assets/icon.png" alt="Boost GX6 icon (same icon as GX6 Turbo)" width="128">
</p>

**Jump to:** [The honest physics](#the-honest-physics) ·
[What v1 does](#what-v1-does) · [Design, output & accessibility](#design-output-and-accessibility) · [Quickstart](#quickstart) ·
[Honest limits](#honest-limits) · [Roadmap](#roadmap-v1--v4) ·
[FAQ](#faq) · [Measured results](#measured-on-adhips-dual-rtx-3050-26-dec-2026)

Boost GX6 is a small Linux and Windows layer (Python, standard library
only) that sits between you and your local inference engine (llama.cpp /
Ollama). It profiles your hardware, picks the best strategy for a model,
prints the exact commands to run it, routes easy jobs away from the big
model, simulates MoE expert caching, and benchmarks your endpoint so you
can verify every claim yourself.

It was built for a dual RTX 3050 (6GB + 8GB) PC with 32GB RAM, but it works
for any single- or dual-GPU Linux or Windows machine with RAM and an SSD.

| Platform | Status | Installer | Commands printed |
|---|---|---|---|
| Linux | measured on reference PC; v1.3 adds the desktop GUI | **`.deb` installer** or `bash install.sh` | bash |
| Windows | **new in v1.1** — unit-tested, not yet measured on real Windows hardware; please report issues | **`.exe` installer** or `.\install.ps1` (no admin) | PowerShell (`$env:` vars, `llama-server.exe`) |

The strategy maths is identical on both platforms — llama.cpp flags are the
same on Windows and Linux; only the binary name, path separators and shell
syntax differ. Use `gx6-turbo plan --os windows|linux` to print commands for
either platform from either machine.

## The honest physics

```
tokens/sec  ≈  memory bandwidth  ÷  bytes read per token
```

A language model answers by reading its own weights, word by word. Your GPU's
memory bandwidth is the ceiling. **No software creates bandwidth**, and no
software runs a data-centre-size frontier model fast on a low-end card.
Splitting a model into smaller chunks does not change this by itself — chunk
size is baked in when a model is trained.

What software *can* do is reduce the bytes read per token and avoid reading
them at all when it doesn't need to:

1. **Read less brain per word**
   - *Quantization* squeezes each weight into fewer bits (Q4, Q3, …).
   - *MoE (Mixture of Experts) models* are split into expert sections; only a
     few sections wake up per token. A 30B MoE model with 3.3B active
     parameters reads roughly a tenth of the bytes per token of a dense 30B.
   - *Expert offloading*: keep the full model in system RAM (the warehouse),
     keep attention and the most-used ("hot") experts in VRAM (the cache),
     stream cold experts over PCIe only when needed.
2. **Guess words ahead** — *speculative decoding*: a tiny draft model guesses
   the next tokens, the big model verifies them in one batch. Same output
   distribution, often 1.2–2.5× faster depending on how predictable the text
   is and the draft acceptance rate.
3. **Don't wake the big brain for easy jobs** — instant shortcuts for obvious
   commands, a fast small model for routine chat, and a response cache. The
   cheapest token is the one you never generate.
4. **Overlap work** — parallel tool calls and streaming answers, so waiting
   time is spent working, not idling.

### Why this works: the DGX Spark lesson

NVIDIA's DGX Spark is a desktop box with 128GB of memory shared between CPU
and GPU, but only 273 GB/s of memory bandwidth — barely faster than one
RTX 3050 (224 GB/s for the 8GB variant). Published measurements show the
pattern clearly:

- gpt-oss-120b (MoE) generates at roughly **41–59 tokens/sec** on DGX Spark.
- Llama 3.1 70B (dense) generates at roughly **2.7 tokens/sec** on the same box.

Same machine, wildly different speed. The lesson: **big memory plus expert
chunks beats raw GPU power.** Boost GX6 applies the same thinking to hardware
people already own — RAM as the warehouse, VRAM as the hot cache, SSD for
cold storage. Sources:
[DGX Spark specs and benchmarks](https://neoxis.ai/blog/nvidia-dgx-spark/) ·
[DGX Spark local LLM guide](https://freakyjolly.com/nvidia-dgx-spark-for-local-ai/) ·
[DGX Spark review](https://dirtystatic.com/articles/nvidia-dgx-spark-review/)

## What v1 does

| Command | What it does |
|---|---|
| `gx6-turbo profile` | Detect GPUs / VRAM / RAM / CPU, compute your bandwidth budget |
| `gx6-turbo plan --model qwen3:30b-a3b` | Pick a strategy (fits-one-GPU / split-both-GPUs / MoE-expert-offload / layer-streaming / does-not-fit), estimate speed, print exact llama.cpp + Ollama commands |
| `gx6-turbo experts` | Simulate an LRU hot-expert cache in VRAM: hit rate, bytes/token, estimated tok/s ceiling |
| `gx6-turbo route "how is my GPU"` | Classify a request: instant shortcut / fast model / big model |
| `gx6-turbo bench` | Benchmark an Ollama endpoint (time-to-first-token, tok/s) |
| `gx6-turbo explain` | The whole idea in simple English |
| `gx6-turbo check-update [--download]` | Check GitHub Releases for a newer version; optionally download the right installer (never run automatically) |
| `gx6-turbo changelog` / `--version` | Show the changelog / version |
| `gx6-turbo gui` | Desktop window (GX design system, same engine; needs Tkinter — standard Python, `python3-tk` on Linux) |
| `gx6-turbo about` | Version, credit, licence, links and trademark notes in one card |
| `gx6-turbo tips [--reset]` | Review or reset the one-time tips |

All speed numbers the tool prints are **estimates** from the physics formula
above, with a 75% efficiency factor and clearly-labelled fudge factors where
real behaviour is hard to model (e.g. MoE offload). Always measure with
`gx6-turbo bench` on your own machine.

## Design, output and accessibility

v1.3 applies one **GX design system** across the CLI, the desktop GUI,
these docs and the banner: gx-black (`#070A12`) background, surface
cards (`#11161F`), GX red (`#E8262D`) accent, amber (`#FACC15`) for
warnings/estimates, green (`#22C55E`) for measured/OK, sky (`#38BDF8`)
for info. The tokens live in `GX_COLORS` in `gx6_turbo.py` and are
mirrored in `assets/generate_banner.py`.

- **Consistent cards and tables.** `profile`, `plan`, `experts`,
  `route`, `bench`, `explain` and `about` all render the same card
  layout; GPUs and benchmark runs render as aligned tables. Copy-paste
  commands are printed in full below the plan card, never truncated.
- **Machine output unchanged.** On a terminal you get the card view;
  piped `profile` / `experts` / `bench` output is still JSON exactly
  as before. `--json` and `--card` force either view.
- **Labelled states, never colour alone.** Loading (`WORKING:` spinner
  on slow steps, stderr only), empty (`EMPTY:` — e.g. no GPU found,
  with what to do next), warning, error (plain message + hint, no
  traceback) and OK states are always written in words; colour is
  only decoration on top.
- **Accessibility.** `--plain` (or `GX6_TURBO_PLAIN=1`) gives
  ASCII-only output with no box-drawing for screen readers and dumb
  terminals. `--no-color`, `NO_COLOR` and `GX6_TURBO_NO_COLOR=1` all
  disable colour. The GUI uses text labels for every action and
  status, a visible keyboard starting point, and high-contrast
  GX colours.
- **One-time tips.** Each command shows its tip once, then never
  again (stored next to the update-check cache; stderr only, so JSON
  stays clean). Review them with `gx6-turbo tips`, reset with
  `gx6-turbo tips --reset`, or turn them off with
  `GX6_TURBO_NO_TIPS=1`.

Screenshots / renders of the v1.3 CLI cards and GUI are in
[`screenshots-v1.3/`](screenshots-v1.3/).

## Example: dual RTX 3050 (6GB + 8GB), 32GB RAM

Estimates from `gx6-turbo plan --reference` (Q4_K_M, speculative decoding on
where a draft model exists). Note the 6GB RTX 3050 has a narrower memory bus
(168 GB/s) than the 8GB variant (224 GB/s) — the tool accounts for this.

| Model | Strategy | Model size | Read/token | Est. tok/s |
|---|---|---:|---:|---:|
| Qwen2.5 14B dense | split both GPUs | 8.8 GB | 8.82 GB | ~25 |
| Qwen3 30B-A3B MoE | expert offload to RAM | 18.3 GB | 1.98 GB | ~39 |
| Qwen3 30B-A3B MoE (Q3) | expert offload to RAM | 14.6 GB | 1.58 GB | ~49 |
| gpt-oss 20B MoE | expert offload to RAM | 12.5 GB | 2.16 GB | ~24 |
| Llama 3.1 70B dense | does not fit | 42.4 GB | 42.36 GB | — |

Expert-cache simulation for the 30B-A3B shape (128 experts, 8 active,
6GB VRAM cache, synthetic skewed routing): **77.5% cache hit rate**,
~0.68 GB/token read from VRAM + ~0.20 GB/token streamed from RAM,
~38 tok/s estimated ceiling. This is a simulation with assumed routing
skew, not a measurement — your mileage will vary by model and workload.

Key point: splitting a model across two GPUs lets it **fit** — layer-split is
a pipeline, so bandwidth does **not** add up. One fast 16GB card will beat
two slow cards passing data to each other.

## Hardware tiers

- **One GPU (6–8GB) + 16GB RAM:** 7–14B dense models split with RAM, or a
  20–30B MoE with experts in RAM. Expect usable chat speed.
- **One GPU (12–16GB) + 32GB RAM:** 14B dense comfortably on-card; 30B-class
  MoE fast with expert offload.
- **Two small GPUs (e.g. 6GB + 8GB) + 32GB RAM:** the reference setup above.
  Splitting helps models fit; MoE offload is where the speed is.
- **Any GPU + 64GB+ RAM:** bigger MoE models (60B+ total) become practical,
  because the warehouse is bigger. Active bytes per token still rule speed.

RAM matters as much as the GPU for MoE: the full model has to live somewhere,
and an SSD is far too slow to stream experts from per token.

## Quickstart

### Copy-paste one-liner

**Linux** — copy, paste, done (user-space, no sudo, safe to re-run):

```sh
curl -fsSL https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.sh | bash
```

Then `gx6-turbo explain`. Prefer to read the script first? It's
[install.sh](install.sh) — same link without the pipe. It only writes to
`~/.local/share/gx6/turbo` and `~/.local/bin/gx6-turbo`, deletes nothing.

**Windows** — in PowerShell (user-space, no admin, safe to re-run):

```powershell
irm https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.ps1 | iex
```

Then open a **new** PowerShell window and run `gx6-turbo explain`.
Needs Python 3.10+ from [python.org](https://www.python.org/downloads/)
(tick "Add python.exe to PATH"). The script is [install.ps1](install.ps1)
if you want to read it first; it only writes to
`%LOCALAPPDATA%\GX6\Turbo` and your user PATH.

### Download installers (.deb / .exe)

Grab the installer for your system from the
[latest release](https://github.com/Geniusx6techtips/gx6-turbo/releases/latest)
(v1.3.0):

- **Linux (Debian/Ubuntu):**
  [gx6-turbo_1.3.0_all.deb](https://github.com/Geniusx6techtips/gx6-turbo/releases/download/v1.3.0/gx6-turbo_1.3.0_all.deb)
  ```sh
  curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/v1.3.0/gx6-turbo_1.3.0_all.deb
  sudo apt install ./gx6-turbo_1.3.0_all.deb
  gx6-turbo explain
  ```
- **Windows:** use the PowerShell one-liner above for v1.3.0 — the
  v1.3.0 `.exe` installer is not attached to the release yet (no
  Windows cross-compiler was available on the build machine; a stale
  installer is never shipped as a new version). `install.ps1` is
  updated for v1.3.0 and installs the same code, GUI included. When attached, the
  `.exe` installs per-user to `%LOCALAPPDATA%\GX6\Turbo` (no admin),
  adds `gx6-turbo` to your user PATH, and registers an uninstaller in
  Settings → Apps. You still need Python 3.10+ from
  [python.org](https://www.python.org/downloads/) (tick "Add python.exe
  to PATH"). The `.exe` is not code-signed yet, so Windows SmartScreen
  may warn on first run — choose "More info → Run anyway" only if you
  trust the download, and verify it against `SHA256SUMS.txt` on the
  release page.

Checksums for the attached installers are in `SHA256SUMS.txt` on the
release. Packaging is reproducible from [`packaging/`](packaging/):
`build-deb.sh`, `build-exe.sh` (+ `installer.c`), `installer.nsi`.
The full publish flow is in [`RELEASING.md`](RELEASING.md).

### Updating

Since v1.2.0, Boost GX6 (then called GX6 Turbo) checks GitHub Releases for a newer version
at most once a day on normal runs — in the background, short
timeout, silent when offline, and it never installs anything by
itself. When an update exists it shows the new version, a summary
of the release notes, and the download link for your platform.
Check right now, and download the installer if you say yes:

```sh
gx6-turbo check-update            # asks before downloading
gx6-turbo check-update --download # downloads, still never auto-installs
gx6-turbo changelog               # what changed, every version
gx6-turbo --version
```

Turn the background check off with `GX6_TURBO_NO_UPDATE_CHECK=1`.
Full history: [`CHANGELOG.md`](CHANGELOG.md).

Prefer no installer? Clone and use the scripts below.

### Linux (from source)

```sh
git clone https://github.com/Geniusx6techtips/gx6-turbo.git
cd gx6-turbo
bash install.sh            # user-space install, no sudo, deletes nothing
gx6-turbo explain
gx6-turbo profile
gx6-turbo plan --model qwen3:30b-a3b
```

### Windows (from source, new in v1.1)

Requires Python 3.10+ from [python.org](https://www.python.org/downloads/)
(tick "Add python.exe to PATH") and an NVIDIA driver (for `nvidia-smi`).
In PowerShell:

```powershell
git clone https://github.com/Geniusx6techtips/gx6-turbo.git
cd gx6-turbo
powershell -ExecutionPolicy Bypass -File .\install.ps1   # user-space, no admin
# open a NEW PowerShell window so PATH updates, then:
gx6-turbo explain
gx6-turbo profile
gx6-turbo plan --model qwen3:30b-a3b
```

Windows notes:

- Profiling finds `nvidia-smi.exe` in `C:\Windows\System32` or the legacy
  NVSMI folder even if it isn't on PATH; RAM is read via
  `GlobalMemoryStatusEx` (PowerShell CIM fallback). No admin rights needed.
- `plan` prints PowerShell commands: `llama-server.exe` with
  `.\models\*.gguf` paths, and `$env:OLLAMA_...` variables. Leave
  `ollama serve` running in one PowerShell window and run `ollama run ...`
  in a second. If the Ollama tray app is already running, quit it first so
  the env vars take effect. Ollama models live in
  `%USERPROFILE%\.ollama\models`.
- **Honesty:** Windows support is new in v1.1 and covered by unit tests
  (mocked Windows paths/commands/profile parsing), but it has not yet been
  measured on a real Windows machine. If something breaks, please open an
  issue with your `gx6-turbo profile` output.

Requires Python 3.10+. No third-party dependencies. You also need an
inference engine to actually run models — [llama.cpp](https://github.com/ggml-org/llama.cpp)
or [Ollama](https://ollama.com) — Boost GX6 prints the commands for both.

Example plan output (v1.3 card view; commands follow in full):

```
╭─ Boost GX6 plan ─────────────────────────────────────────────────────╮
│ Strategy    MoE-expert-offload                                       │
│ Verdict     MoE: only a few expert sections wake per token. Keep     │
│             attention + hot experts in VRAM, cold experts in RAM     │
│             (--cpu-moe). Big brain, small active bytes per token.    │
│ Model       18.3 GB on disk/VRAM, ~1.98 GB read per token            │
│ Est. speed  ~39 tokens/sec (estimate, warm — measure with `gx6-turbo │
│             bench`)                                                  │
╰──────────────────────────────────────────────────────────────────────╯
```

## Flags used

Verified against current llama.cpp / Ollama documentation (December 2026).
llama.cpp changes flags often — always check `llama-server --help` on your
build.

- llama.cpp: `--n-gpu-layers`, `--split-mode layer`, `--tensor-split`
  (proportions per GPU), `--flash-attn on`, `--cache-type-k/v q8_0` (roughly
  halves KV-cache memory vs f16; quantized V cache requires flash attention),
  `--cpu-moe` / `--n-cpu-moe N` (keep MoE expert weights in system RAM),
  `-md` draft model + `--spec-type draft-simple --spec-draft-n-max 3 -ngld all`
  (speculative decoding; the old `--draft-max` family was removed in 2026).
- Ollama: `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`,
  `OLLAMA_KEEP_ALIVE=-1` (keep the model loaded; negative = until stopped or
  evicted).

## Honest limits

- A frontier-size model will not run fast on low-end hardware. Period.
  The realistic target is a 30B-class MoE feeling quick, with routine jobs
  feeling instant because they never touch the big model.
- Estimates are estimates. Engine version, drivers, context length, prompt
  shape and thermals all move real numbers. Benchmark before you believe.
- Lower quantization (Q3, Q2) buys speed and fit at some quality cost.
  Test answer quality, don't just chase tok/s.
- Speculative decoding needs a draft model with the same tokenizer/vocabulary
  as the target, and its gain depends on acceptance rate.
- Expert-cache numbers in v1 come from a simulator with synthetic routing,
  not from instrumenting a real engine. Real integration is v2 (below).

## Roadmap: v1 → v4

### v1 — Planner, router, simulator, benchmark *(released)*
- **What:** hardware profiler, strategy engine with exact llama.cpp/Ollama
  commands, request router + response cache, MoE hot-expert cache simulator,
  Ollama benchmark harness, simple-English explainer.
- **Why:** prove the maths and the strategy choices before touching anyone's
  engine. Every number is labelled estimate vs measurement.
- **Status:** released (v1.0 Linux; measured results at the bottom of this
  README). **v1.1 adds Windows support** — cross-platform profiler,
  PowerShell installer and commands. **v1.2 adds the update check,
  `check-update`/`changelog`/`--version` commands and the
  `RELEASING.md` publish flow. **v1.3 renames the app to Boost GX6** (same app, formerly GX6
  Turbo; command/repo/installer names unchanged) **and adds the GX
  design system** —
  consistent CLI cards/tables, a desktop GUI (`gx6-turbo gui`),
  labelled loading/empty/error states, `--plain`/`--no-color`
  accessibility options, one-time tips, and an `about` card — 46 unit
  tests. Windows is unit-tested
  but not yet measured on real Windows hardware.

### v2 — Auto-tuner and real expert-cache integration
- **What:** one-click installer; an auto-tuner that tries quant / context /
  split / `--n-cpu-moe` combinations on *your* machine and keeps the fastest
  measured config; integration with llama.cpp's MoE expert-cache options so
  the hot-expert cache is real, not simulated; published benchmark results
  from the reference dual-3050 PC.
- **Why:** estimates get you to the right neighbourhood; measured tuning gets
  you the last 20–50%.
- **Status:** planned.

### v3 — Agent harness integration (Hermes) + voice
- **What:** plug the tuned model into an agent harness (e.g. Hermes Agent) as
  the frontline worker: memory, skills, scheduled jobs, computer/server
  maintenance tools with approval gates and audit logs; wake-word voice in
  and out with barge-in (interrupt while it speaks).
- **Why:** speed alone isn't an assistant. The harness is the body and hands;
  Boost GX6 is the legs. Routine jobs stay instant via the v1 router.
- **Status:** planned. Safety rule carried over: read-only checks run freely;
  destructive actions need explicit human approval.

### v4 — Prediction and community profiles
- **What:** expert prefetch predictor (guess which experts the next tokens
  need, load them before they're asked for); EAGLE/MTP draft heads where
  models provide them; community-submitted hardware/model profiles so the
  planner's estimates are calibrated by real measurements from many machines.
- **Why:** hiding PCIe latency behind prediction is the next real speedup
  once caching is in place; shared profiles make estimates honest everywhere.
- **Status:** planned / research.

## FAQ

**Can this run a frontier cloud model on my gaming GPU?**
No. Those are data-centre-scale systems. This runs open models in the
7B–30B+ class (bigger with more RAM) as fast as your memory bandwidth allows.

**I have one GPU. Does this help me?**
Yes — MoE expert offload, quantization choice, speculative decoding, routing
and caching all apply to a single card. Two GPUs mainly help models fit.

**Why is RAM so important?**
For MoE models the full weights live in RAM and only active experts cross
into VRAM. More/faster RAM = bigger models and less streaming pain.

**Why not just split any big model into smaller chunks?**
Chunk (expert) structure is created during training. Re-slicing a trained
dense model doesn't make parts of it skippable. The equivalent levers are:
use an MoE model, quantize harder, wake fewer experts (top-k), or prune.

**Are the tok/s numbers real?**
They are physics estimates with stated assumptions. Run `gx6-turbo bench`
against your own endpoint for real numbers. v2 will publish measured
reference-hardware results.

## Licence and trademarks

Run `gx6-turbo about` for this in the app. MIT — see
[LICENSE](LICENSE). Created by GeniusX6 (Adhip Pandey). No
third-party dependencies: Python 3.10+ standard library only (the GUI
uses Tkinter, part of standard Python).

Boost GX6 by GeniusX6 (Adhip Pandey) is an independent, unofficial
app. It is not affiliated with, endorsed by, or sponsored by
Microsoft, NVIDIA, the Ollama project, or the llama.cpp project.
Windows is a trademark of Microsoft. Linux® is the registered
trademark of Linus Torvalds. All other product and company names
are trademarks of their respective owners and are used only to
describe compatibility.

The MIT licence covers the code; it does not grant any right to use
the Boost GX6, GX6 Turbo or GeniusX6 names or icon to endorse or
promote a fork or derivative. Forks must use their own name and
icon and must not imply they are the official Boost GX6.

Icon and banner provenance: the Boost GX6 icon (unchanged from
GX6 Turbo) is original
code-drawn artwork from the GX6 family icon system (29 Dec 2026);
`assets/banner.png` is generated by
[`assets/generate_banner.py`](assets/generate_banner.py) (Pillow
shapes/text, DejaVu Sans rendered to pixels, font not bundled).

## Measured on Adhip's dual RTX 3050 (26 Dec 2026)

Same prompts, warm, median of 3, think off, Ollama (flash-attn on,
KV q8_0), expert offload automatic (2% CPU / 98% GPU split reported):

| Model | Hard tok/s | Chat tok/s | Tool-JSON | Notes |
|---|---:|---:|---|---|
| Qwen2.5 14B dense Q4 (old) | 19.8 | 20.0 | correct, 0.56s | baseline |
| 14B + speculative draft 0.5B | 18.8 | 19.0 | correct | slower — dual-GPU split eats the gain |
| 14B + speculative draft 1.5B | 15.7 | 15.9 | correct | slower still |
| gpt-oss:20b MoE (think=low) | 31.7 | 31.8 | correct | removed per owner instruction |
| Qwen3-30B-A3B thinking Q4 | 37.1 | 37.5 | FAIL — reasoning leaked instead of JSON | removed |
| **Qwen3-30B-A3B-Instruct-2507 Q4_K_M (kept)** | **37.5** | **38.1** | **correct, 0.30s** | fluent direct answers |
| Qwen3-30B-A3B-Instruct IQ3_M | 39.8 | 40.9 | correct | only +6% vs Q4, quality lower — removed, Q4 kept |

Boost GX6 (then GX6 Turbo) predicted ~44 tok/s ceiling Q4 / ~56 Q3; measured 37.5 / 39.8.
Ceiling assumed hot-expert VRAM caching Ollama does not do; real
expert traffic crosses PCIe/RAM. Top-k expert reduction (8→4 active)
is not exposed by Ollama/llama.cpp for Qwen3 MoE without a fork and
would cut quality — not used. Hermes Agent task (write+run script)
end-to-end: 33s on the kept model at 64k context.
