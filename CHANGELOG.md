# Changelog

All notable changes to GX6 Turbo. Speeds quoted are estimates unless marked
"measured".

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
