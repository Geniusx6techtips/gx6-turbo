# GX6 Turbo v1.1.0 — Linux + Windows

**Run a bigger LLM on the GPU you already own.**

Created by GeniusX6 (Adhip Pandey).

GX6 Turbo profiles your GPU and RAM, picks the biggest model your machine can run well, and gives you the exact commands to run it — MoE expert offloading (RAM as warehouse, VRAM as hot cache), speculative decoding, and smart routing. No new hardware, no cloud, no hype.

Proven on the creator's own desk: dual RTX 3050s (8GB + 6GB) running a 30B MoE model at ~37 tokens/sec.

## What's in v1.1.0

- **Windows support (new):** GPU profiling via `nvidia-smi.exe`, RAM detection, `llama-server.exe` commands, PowerShell `$env:` variables for Ollama, and a user-space PowerShell installer (`install.ps1`, no admin needed).
- **Linux support:** Bash installer (`install.sh`), full profiling and command generation.
- **Cross-platform planner:** `--os windows|linux|auto` prints either platform's commands from either machine.
- **Hardware profiler:** GPUs, VRAM, RAM, CPU → a realistic bandwidth budget.
- **Strategy engine:** fits-one-GPU / split-both / MoE expert offload / layer streaming, with exact llama.cpp + Ollama commands.
- **Router + cache:** instant / fast / big request classification so easy jobs never wake the big model.
- **Expert-cache simulator:** estimates hit rate and tokens/sec ceiling before you download anything.
- **Benchmark harness:** measure real TTFT and tokens/sec against your Ollama endpoint.
- 21/21 unit tests passing.

## Install

**Copy-paste one-liner — Linux** (user-space, no sudo, safe to re-run):
```sh
curl -fsSL https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.sh | bash
```

**Copy-paste one-liner — Windows PowerShell** (user-space, no admin; needs Python 3.10+):
```powershell
irm https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.ps1 | iex
```

**Installer downloads:** `gx6-turbo_1.1.0_all.deb` (Debian/Ubuntu) and
`gx6-turbo-1.1.0-setup.exe` (Windows, per-user, no admin; not code-signed
yet so SmartScreen may warn — verify against `SHA256SUMS.txt` attached to
this release). The .exe is a verified Windows binary with the payload
embedded, but has not yet been run on a real Windows machine — please
report issues.

```sh
curl -LO https://github.com/Geniusx6techtips/gx6-turbo/releases/download/v1.1.0/gx6-turbo_1.1.0_all.deb
sudo apt install ./gx6-turbo_1.1.0_all.deb
```

**From source — Linux**
```bash
git clone https://github.com/Geniusx6techtips/gx6-turbo
cd gx6-turbo && ./install.sh
gx6-turbo profile
```

**From source — Windows (PowerShell)**
```powershell
git clone https://github.com/Geniusx6techtips/gx6-turbo
cd gx6-turbo; .\install.ps1
gx6-turbo profile
```

Then `gx6-turbo plan` for your model pick and exact run commands.

## Honest limits

- Speed still depends on your card. Software reads fewer bytes per token; it cannot invent memory bandwidth.
- Windows support is new in v1.1: unit-tested, not yet measured on a wide range of real Windows hardware. Please open an issue with your GPU and results.
- v1 is the planner/router/simulator/benchmark layer. The one-click auto-tuner is v2 on the roadmap.

## Roadmap

- **v2:** one-click auto-tuner, real expert-cache integration
- **v3:** agent harness integration (memory, skills, scheduled maintenance)
- **v4:** expert prefetch predictor, smarter draft models, community hardware profiles

⭐ Star the repo if it helped — and open an issue if it didn't.

📺 Watch it built and tested: [Geniusx6 Tech on YouTube](https://www.youtube.com/@geniusx6)

*Created by GeniusX6 (Adhip Pandey). MIT licence.*
