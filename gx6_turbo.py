#!/usr/bin/env python3
"""
Created by GeniusX6 (Adhip Pandey). MIT licence — see LICENSE.

Boost GX6 (formerly GX6 Turbo) — a Linux and Windows software layer
that helps low-end GPU(s) run a bigger LLM as fast as possible.
Same app, new name from v1.3.0: the command stays `gx6-turbo`, and
the repository, package and installer filenames are unchanged, so
updates, settings and scripts keep working.

Honest physics first:
    tokens/sec  ≈  memory bandwidth  ÷  bytes read per token

Software cannot create bandwidth. It wins only by:
  (a) reading fewer bytes per token
      (quantization, MoE active experts, hot-expert caching in VRAM),
  (b) guessing tokens ahead (speculative decoding),
  (c) not using the big model at all for easy jobs (routing + cache),
  (d) overlapping work (parallel tools, streaming).

A frontier-size model on a low-end GPU is impossible — it needs a
data centre. A 30B-class MoE model *feeling* fast on two small cards is
the realistic target. This tool profiles your hardware, picks the best
strategy, prints exact llama.cpp / Ollama commands, routes requests,
simulates MoE expert caching, and benchmarks endpoints.

Stdlib only. No heavy dependencies.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import math
import os
import platform
import random
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from dataclasses import dataclass, field, asdict
from pathlib import Path

# --------------------------------------------------------------------------
# Version + updates
# --------------------------------------------------------------------------

VERSION = "1.3.0"
DISPLAY_NAME = "Boost GX6"   # display name from v1.3.0 (was GX6 Turbo)
FORMER_NAME = "GX6 Turbo"    # same app, old name — alias notes only
COMMAND = "gx6-turbo"        # CLI command, repo and asset names unchanged
# The updater reads GitHub Releases: publishing a release tagged vX.Y.Z
# with the .deb/.exe assets attached is how updates reach users
# (see RELEASING.md). No account, no tracking, stdlib only.
UPDATE_API_URL = ("https://api.github.com/repos/Geniusx6techtips/"
                  "gx6-turbo/releases/latest")
RELEASES_PAGE_URL = "https://github.com/Geniusx6techtips/gx6-turbo/releases/latest"
CHANGELOG_URL = "https://github.com/Geniusx6techtips/gx6-turbo/blob/main/CHANGELOG.md"
UPDATE_CHECK_INTERVAL_S = 24 * 60 * 60   # background check at most once a day
UPDATE_FETCH_TIMEOUT_S = 3.0             # short: never hold the tool up

# --------------------------------------------------------------------------
# GX design system (v1.3) — one look across CLI, GUI, docs and banner.
#
# Colours match the GX6 family icon/banner (assets/generate_banner.py):
# gx-black tile, GX red, amber bolt, green = measured/OK, sky = info.
# Accessibility rules, everywhere:
#   * meaning is never carried by colour alone — every status also has
#     a text label (OK / NOTE / WARNING / ERROR);
#   * colour is used only on a real terminal, and never when NO_COLOR
#     or GX6_TURBO_NO_COLOR is set, TERM=dumb, or --no-color/--plain
#     is passed;
#   * --plain (or GX6_TURBO_PLAIN=1) gives ASCII-only output with no
#     box-drawing, for screen readers and dumb terminals;
#   * piped output stays machine-readable (JSON) exactly as before.
# --------------------------------------------------------------------------

GX_COLORS = {
    "gx-black": "#070A12",   # app tile / GUI background
    "surface": "#11161F",    # card surface on gx-black
    "border": "#334155",
    "text": "#F2F5F9",
    "muted": "#A8B3C2",
    "red": "#E8262D",        # GX red: brand accent, errors
    "amber": "#FACC15",      # bolt: warnings, estimates
    "green": "#22C55E",      # measured / OK
    "sky": "#38BDF8",        # info / links
}
_ANSI = {"red": "31", "amber": "33", "green": "32", "sky": "36",
         "muted": "90", "text": "97", "bold": "1"}
# Set by main() from --no-color/--plain; read by the render helpers.
_PLAIN = False
_NO_COLOR = False


def plain_mode() -> bool:
    return _PLAIN or bool(os.environ.get("GX6_TURBO_PLAIN"))


def colour_enabled(stream=None) -> bool:
    if plain_mode() or _NO_COLOR:
        return False
    if os.environ.get("NO_COLOR") or os.environ.get("GX6_TURBO_NO_COLOR"):
        return False
    if os.environ.get("TERM") == "dumb":
        return False
    stream = stream if stream is not None else sys.stdout
    return bool(getattr(stream, "isatty", lambda: False)())


def _paint(text: str, colour: str, stream=None) -> str:
    if colour not in _ANSI or not colour_enabled(stream):
        return text
    return f"\033[{_ANSI[colour]}m{text}\033[0m"


def _ascii(text: str) -> str:
    """Plain mode is truly ASCII: swap typographic characters."""
    return (str(text).replace("—", "-").replace("–", "-")
            .replace("•", "-").replace("…", "...")
            .replace("≈", "~").replace("÷", "/")
            .encode("ascii", "replace").decode("ascii"))


def _wrap(text: str, width: int, indent: str = "") -> list[str]:
    import textwrap
    return textwrap.wrap(str(text), width=max(20, width),
                         initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False) or [""]


def render_card(title: str, rows=(), sections=(), footer: str = "",
                width: int = 72, stream=None) -> str:
    """One consistent output card: title, label/value rows, then
    optional (heading, [lines]) sections and a footer line.

    Plain mode renders the same content as simple indented text."""
    width = max(40, min(width, 100))
    inner = width - 4
    body: list[str] = []
    label_w = max((len(str(k)) for k, _ in rows), default=0)
    for key, value in rows:
        wrapped = _wrap(str(value), inner - label_w - 2)
        body.append(f"{str(key):<{label_w}}  {wrapped[0]}")
        body += [" " * (label_w + 2) + line for line in wrapped[1:]]
    for heading, lines in sections:
        if body:
            body.append("")
        body.append(str(heading))
        for line in lines:
            body += _wrap(str(line), inner - 2, indent="  ") \
                if not str(line).startswith("  ") else [str(line)]
    if footer:
        if body:
            body.append("")
        body += _wrap(footer, inner)
    if plain_mode():
        out = [_ascii(title), "-" * min(len(title), width)]
        out += [_ascii(line) for line in body]
        return "\n".join(out)
    top = "╭─ " + title + " " + "─" * max(0, width - len(title) - 5) + "╮"
    bottom = "╰" + "─" * (width - 2) + "╯"
    title_line = "╭─ " + _paint(title, "bold", stream) + " " + \
        "─" * max(0, width - len(title) - 5) + "╮"
    lines = [title_line if colour_enabled(stream) else top]
    for line in body:
        for part in ([line] if len(line) <= inner
                     else _wrap(line, inner)):
            lines.append(f"│ {part:<{inner}} │")
    lines.append(bottom)
    return "\n".join(lines)


def render_table(headers, rows, stream=None) -> str:
    """Aligned plain-text table; ASCII rules in plain mode."""
    headers = [str(h) for h in headers]
    rows = [[str(c) for c in row] for row in rows]
    if not rows:
        return format_empty("Nothing to show yet.")
    widths = [max(len(headers[i]), *(len(r[i]) for r in rows))
              for i in range(len(headers))]
    sep = "-+-" if plain_mode() else "─┼─"
    rule = sep.join("-" * w for w in widths) if plain_mode() else \
        sep.join("─" * w for w in widths)
    fmt = lambda cells: (" | " if plain_mode() else " │ ").join(
        cells[i].ljust(widths[i]) for i in range(len(headers)))
    return "\n".join([fmt(headers), rule] + [fmt(r) for r in rows])


_STATUS = {  # kind -> (label, colour, plain marker)
    "ok": ("OK", "green", "[OK]"),
    "info": ("NOTE", "sky", "[NOTE]"),
    "warn": ("WARNING", "amber", "[WARNING]"),
    "error": ("ERROR", "red", "[ERROR]"),
    "loading": ("WORKING", "sky", "[...]"),
    "empty": ("EMPTY", "muted", "[EMPTY]"),
    "tip": ("TIP", "amber", "[TIP]"),
}


def format_status(kind: str, message: str, stream=None) -> str:
    """Status line whose meaning survives without colour: the text
    label is always present, colour is only decoration."""
    label, colour, marker = _STATUS.get(kind, _STATUS["info"])
    tag = marker if plain_mode() else f"{label}:"
    if plain_mode():
        message = _ascii(message)
    return f"{_paint(tag, colour, stream)} {message}"


def format_empty(message: str, hint: str = "") -> str:
    lines = [format_status("empty", message)]
    if hint:
        lines.append(f"  {hint}")
    return "\n".join(lines)


def format_error(message: str, hint: str = "") -> str:
    lines = [format_status("error", message)]
    if hint:
        lines.append(f"  {hint}")
    return "\n".join(lines)


def format_loading(message: str) -> str:
    return format_status("loading", message)


class Loading:
    """Loading state for slow steps (profile / bench / check-update).

    On a terminal it shows a small animated spinner on stderr and
    clears it afterwards; piped or plain, it prints nothing, so
    machine-readable stdout is never polluted."""

    _FRAMES = "|/-\\"  # ASCII spinner: safe in every terminal/font

    def __init__(self, message: str, stream=None):
        self.message = message
        self.stream = stream if stream is not None else sys.stderr
        self._stop = threading.Event()
        self._thread = None

    def __enter__(self):
        if colour_enabled(self.stream) or (
                getattr(self.stream, "isatty", lambda: False)()
                and not plain_mode()):
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        return self

    def _spin(self):
        i = 0
        while not self._stop.wait(0.12):
            frame = self._FRAMES[i % len(self._FRAMES)]
            self.stream.write(f"\r{frame} {self.message} ")
            self.stream.flush()
            i += 1

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self.stream.write("\r" + " " * (len(self.message) + 4) + "\r")
            self.stream.flush()
        return False


# One-time tips: each command shows its tip once, then never again
# (state file next to the update-check cache). Tips go to stderr so
# JSON on stdout stays clean, only on a terminal, and can be turned
# off with GX6_TURBO_NO_TIPS=1 or reviewed/reset with `gx6-turbo tips`.
TIPS = {
    "profile": "Pipe profile to a file or add --json for machine-readable "
               "output; on a terminal you get the card view.",
    "plan": "Estimates are physics, not promises — verify with "
            "`gx6-turbo bench` on your own machine.",
    "experts": "A bigger VRAM cache budget raises the hit rate; try "
               "--vram-gb with your card's free VRAM.",
    "route": "Instant routes need no model at all — the cheapest token "
             "is the one you never generate.",
    "bench": "Warm the model first (one throwaway run) so cold-load "
             "time does not skew tokens/sec.",
    "explain": "Run `gx6-turbo about` for version, licence and links.",
    "check-update": "Updates are only ever downloaded with your yes — "
                    "the installer is never run automatically.",
    "gui": "Every GUI button runs the same code as the CLI command of "
           "the same name.",
}


def tips_state_path() -> Path:
    override = os.environ.get("GX6_TURBO_TIPS_STATE")
    if override:
        return Path(override)
    return update_state_path().with_name("tips-seen.json")


def _read_tips_seen(path: Path | None = None) -> set:
    try:
        data = json.loads((path or tips_state_path()).read_text())
        return set(data) if isinstance(data, list) else set()
    except (OSError, ValueError):
        return set()


def maybe_show_tip(command: str, stream=None, force: bool = False) -> bool:
    """Show command's one-time tip; returns True if it was shown."""
    tip = TIPS.get(command)
    if not tip or os.environ.get("GX6_TURBO_NO_TIPS"):
        return False
    stream = stream if stream is not None else sys.stderr
    if not force and not getattr(stream, "isatty", lambda: False)():
        return False
    seen = _read_tips_seen()
    if command in seen and not force:
        return False
    print(format_status("tip", tip, stream), file=stream)
    seen.add(command)
    try:
        target = tips_state_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(sorted(seen)))
    except OSError:
        pass  # tips are best-effort; never break the tool over them
    return True

# --------------------------------------------------------------------------
# Constants / physics
# --------------------------------------------------------------------------

# Bytes per parameter for common GGUF quantizations (approx, incl. scales).
QUANT_BYTES = {
    "f16": 2.0, "bf16": 2.0, "q8_0": 1.06, "q6_k": 0.82, "q5_k_m": 0.71,
    "q4_k_m": 0.60, "q4_0": 0.56, "q3_k_m": 0.48, "q2_k": 0.34,
    "iq4_xs": 0.53, "iq3_m": 0.42, "iq2_m": 0.32, "mxfp4": 0.53,
}
# Rough VRAM memory bandwidth (GB/s) for common low-end cards.
GPU_BANDWIDTH_GBS = {
    "rtx 3050": 224,  # 8GB variant; 6GB variant is 168 (handled below) "rtx 3060": 360, "rtx 4060": 272, "rtx 4070": 504,
    "rtx 5070 ti": 896, "rx 9060 xt": 322, "rx 6600": 224, "gtx 1660": 192,
}
RAM_BANDWIDTH_GBS = 40.0      # dual-channel DDR4/DDR5, realistic sustained
PCIE_BANDWIDTH_GBS = 12.0     # PCIe 3.0/4.0 x16 effective, host<->GPU
EFFICIENCY = 0.75             # real engines reach ~70-85% of the ceiling


def quant_bytes(quant: str) -> float:
    q = quant.lower().replace("-", "_")
    aliases = {"q4": "q4_k_m", "q8": "q8_0", "q5": "q5_k_m", "q3": "q3_k_m",
               "q2": "q2_k", "fp16": "f16"}
    q = aliases.get(q, q)
    if q not in QUANT_BYTES:
        raise ValueError(f"unknown quant '{quant}' — known: {sorted(QUANT_BYTES)}")
    return QUANT_BYTES[q]


def model_size_gb(params_b: float, quant: str) -> float:
    return params_b * quant_bytes(quant)


def speed_ceiling_tok_s(bandwidth_gbs: float, bytes_per_token_gb: float,
                        efficiency: float = EFFICIENCY) -> float:
    """The physics ceiling: bandwidth divided by bytes read per token."""
    if bytes_per_token_gb <= 0:
        return float("inf")
    return bandwidth_gbs / bytes_per_token_gb * efficiency


# --------------------------------------------------------------------------
# 1. Hardware profiler
# --------------------------------------------------------------------------

@dataclass
class GPU:
    name: str
    vram_gb: float
    free_gb: float | None = None

    @property
    def bandwidth_gbs(self) -> float:
        n = self.name.lower()
        if "rtx 3050" in n and self.vram_gb <= 6.5:
            return 168.0  # 6GB variant: narrower 96-bit bus
        for key, bw in GPU_BANDWIDTH_GBS.items():
            if key in n:
                return float(bw)
        return 250.0  # unknown low-end card guess


def detect_os(os_name: str | None = None) -> str:
    """Normalise OS name to 'windows', 'linux', or the lowercased value."""
    name = (os_name or platform.system() or sys.platform).lower()
    if name.startswith(("win", "cygwin", "msys")):
        return "windows"
    if name.startswith("linux"):
        return "linux"
    return name


def is_windows(os_name: str | None = None) -> bool:
    return detect_os(os_name) == "windows"


def nvidia_smi_candidates(os_name: str | None = None) -> list[str]:
    """Where to look for nvidia-smi. Windows drivers install it in
    System32 (newer) or the legacy NVSMI folder; it may not be on PATH."""
    if is_windows(os_name):
        return [r"C:\Windows\System32\nvidia-smi.exe",
                r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe",
                "nvidia-smi.exe", "nvidia-smi"]
    return ["nvidia-smi"]


@dataclass
class Hardware:
    gpus: list[GPU] = field(default_factory=list)
    ram_gb: float = 0.0
    cpu_cores: int = 0
    cpu_name: str = ""
    os_name: str = ""

    @property
    def total_vram_gb(self) -> float:
        return sum(g.vram_gb for g in self.gpus)

    @property
    def usable_vram_gb(self) -> float:
        # Leave headroom for KV cache, compute buffers, display.
        return max(0.0, self.total_vram_gb - 1.5)

    @property
    def combined_bandwidth_gbs(self) -> float:
        # Layer-split is a pipeline: each token traverses BOTH cards in
        # sequence, so bandwidth does NOT add. Effective bandwidth is the
        # harmonic-style result — roughly one card's bandwidth when split
        # proportionally. (True tensor parallelism adds bandwidth but needs
        # fast interconnect low-end cards don't have.)
        if not self.gpus:
            return 0.0
        total_vram = self.total_vram_gb or 1
        time_per_gb = sum((g.vram_gb / total_vram) / g.bandwidth_gbs
                          for g in self.gpus)
        return 1.0 / time_per_gb if time_per_gb else 0.0


def parse_nvidia_smi(csv_text: str) -> list[GPU]:
    """Parse: nvidia-smi --query-gpu=name,memory.total,memory.free
    --format=csv,noheader,nounits  (MiB values)."""
    gpus = []
    for line in csv_text.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2 or not parts[0]:
            continue
        try:
            total_mib = float(parts[1])
            free_mib = float(parts[2]) if len(parts) > 2 else None
        except ValueError:
            continue
        gpus.append(GPU(name=parts[0], vram_gb=round(total_mib / 1024, 2),
                        free_gb=round(free_mib / 1024, 2) if free_mib else None))
    return gpus


def parse_powershell_ram_bytes(text: str) -> float:
    """Parse TotalPhysicalMemory bytes from PowerShell/CIM output -> GB."""
    for token in re.findall(r"\d{6,}", text or ""):
        return round(int(token) / 1024 ** 3, 1)
    return 0.0


def windows_ram_gb() -> float:
    """Total physical RAM on Windows, stdlib only.

    Primary: GlobalMemoryStatusEx via ctypes. Fallback: PowerShell CIM
    (Win32_ComputerSystem.TotalPhysicalMemory). wmic is deprecated/removed
    on newer Windows, so it is not used."""
    try:
        class _MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong),
                        ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong),
                        ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong),
                        ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong),
                        ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        status = _MemStatus()
        status.dwLength = ctypes.sizeof(_MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
            return round(status.ullTotalPhys / 1024 ** 3, 1)
    except (AttributeError, OSError, ValueError):
        pass
    try:
        out = subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command",
             "(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory"],
            capture_output=True, text=True, timeout=15)
        if out.returncode == 0:
            return parse_powershell_ram_bytes(out.stdout)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return 0.0


def detect_ram_gb(os_name: str | None = None) -> float:
    if is_windows(os_name):
        return windows_ram_gb()
    try:
        with open("/proc/meminfo") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    return round(int(line.split()[1]) / 1024 / 1024, 1)
    except OSError:
        pass
    return 0.0


def detect_cpu_name(os_name: str | None = None) -> str:
    if is_windows(os_name):
        return (platform.processor()
                or os.environ.get("PROCESSOR_IDENTIFIER", "")).strip()
    try:
        with open("/proc/cpuinfo") as fh:
            for line in fh:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor().strip()


def profile_hardware(os_name: str | None = None) -> Hardware:
    detected = detect_os(os_name)
    hw = Hardware(cpu_cores=os.cpu_count() or 0, os_name=detected)
    for candidate in nvidia_smi_candidates(detected):
        try:
            out = subprocess.run(
                [candidate, "--query-gpu=name,memory.total,memory.free",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=10)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
        if out.returncode == 0 and out.stdout.strip():
            hw.gpus = parse_nvidia_smi(out.stdout)
            if hw.gpus:
                break
    hw.ram_gb = detect_ram_gb(detected)
    hw.cpu_name = detect_cpu_name(detected)
    return hw


def reference_hardware(os_name: str | None = None) -> Hardware:
    """Reference low-end dual-GPU setup: RTX 3050 6GB + 8GB, 32GB RAM."""
    return Hardware(
        gpus=[GPU("NVIDIA GeForce RTX 3050", 6.0),   # GPU0
              GPU("NVIDIA GeForce RTX 3050", 8.0)],  # GPU1
        ram_gb=32.0, cpu_cores=12, cpu_name="AMD Ryzen 5 5600",
        os_name=detect_os(os_name) if os_name else "")


# --------------------------------------------------------------------------
# 2. Model catalogue + strategy engine
# --------------------------------------------------------------------------

@dataclass
class Model:
    name: str
    params_b: float                 # total parameters (billions)
    active_params_b: float | None = None   # MoE: active per token
    experts: int = 0
    experts_active: int = 0
    draft_for: str = ""             # family a small draft model belongs to
    ollama_tag: str = ""
    gguf: str = ""

    @property
    def is_moe(self) -> bool:
        return self.active_params_b is not None and self.active_params_b < self.params_b

    @property
    def active_b(self) -> float:
        return self.active_params_b or self.params_b


CATALOGUE = {
    "qwen2.5:14b": Model("Qwen2.5 14B", 14.7, draft_for="qwen2.5",
                          ollama_tag="qwen2.5:14b", gguf="Qwen2.5-14B-Instruct-Q4_K_M.gguf"),
    "qwen2.5:32b": Model("Qwen2.5 32B", 32.5, draft_for="qwen2.5",
                          ollama_tag="qwen2.5:32b", gguf="Qwen2.5-32B-Instruct-Q4_K_M.gguf"),
    "qwen3:30b-a3b": Model("Qwen3 30B-A3B (MoE)", 30.5, active_params_b=3.3,
                            experts=128, experts_active=8, draft_for="qwen3",
                            ollama_tag="qwen3:30b-a3b", gguf="Qwen3-30B-A3B-Q4_K_M.gguf"),
    "gpt-oss:20b": Model("gpt-oss 20B (MoE)", 20.9, active_params_b=3.6,
                          experts=32, experts_active=4, draft_for="gpt-oss",
                          ollama_tag="gpt-oss:20b", gguf="gpt-oss-20b-mxfp4.gguf"),
    "llama3.1:70b": Model("Llama 3.1 70B", 70.6, draft_for="llama3",
                           ollama_tag="llama3.1:70b", gguf="Llama-3.1-70B-Instruct-Q4_K_M.gguf"),
}
DRAFT_MODELS = {"qwen2.5": ("qwen2.5:0.5b", "Qwen2.5-0.5B-Instruct-Q4_K_M.gguf"),
                "qwen3": ("qwen3:0.6b", "Qwen3-0.6B-Q4_K_M.gguf"),
                "llama3": ("llama3.2:1b", "Llama-3.2-1B-Instruct-Q4_K_M.gguf")}


def parse_model_spec(spec: str) -> Model:
    """Accept catalogue name, or '30b-a3b', '14b', '70b' style specs."""
    key = spec.strip().lower()
    if key in CATALOGUE:
        return CATALOGUE[key]
    m = re.fullmatch(r"(?:[\w.\-]+[:\-])?(\d+(?:\.\d+)?)b(?:-a(\d+(?:\.\d+)?)b)?", key)
    if m:
        total = float(m.group(1))
        active = float(m.group(2)) if m.group(2) else None
        return Model(name=spec, params_b=total, active_params_b=active,
                     experts=128 if active else 0,
                     experts_active=8 if active else 0,
                     ollama_tag=spec, gguf=f"{spec}.gguf")
    raise ValueError(f"unknown model '{spec}' — catalogue: {sorted(CATALOGUE)} "
                     f"or use a spec like 14b / 30b-a3b")


@dataclass
class Plan:
    strategy: str
    verdict: str
    model_gb: float
    active_bytes_per_token_gb: float
    est_tok_s: float
    commands: list[str]
    notes: list[str]

    def render(self) -> str:
        return render_card(
            "Boost GX6 plan",
            rows=[("Strategy", self.strategy),
                  ("Verdict", self.verdict),
                  ("Model", f"{self.model_gb:.1f} GB on disk/VRAM, "
                            f"~{self.active_bytes_per_token_gb:.2f} GB "
                            f"read per token"),
                  ("Est. speed", f"~{self.est_tok_s:.0f} tokens/sec "
                                 f"(estimate, warm — measure with "
                                 f"`gx6-turbo bench`)")],
            sections=[("Notes", [f"- {n}" for n in self.notes])]) + \
            "\n\nCommands (copy-paste):\n" + \
            "\n".join(f"  {c}" for c in self.commands)


def tensor_split_ratio(hw: Hardware) -> str:
    """Proportions by VRAM, e.g. 6GB+8GB -> '0.43,0.57' (GPU order)."""
    total = hw.total_vram_gb or 1
    return ",".join(f"{g.vram_gb / total:.2f}" for g in hw.gpus)


def plan_model(model: Model, hw: Hardware, quant: str = "q4_k_m",
               ctx: int = 8192, speculative: bool = True,
               os_name: str | None = None) -> Plan:
    # Explicit os_name wins, then the profiled hardware, then this machine.
    # Default stays Linux-shaped when nothing is known (back-compat).
    target_os = detect_os(os_name or hw.os_name or "linux")
    win = target_os == "windows"
    size_gb = model_size_gb(model.params_b, quant)
    active_gb = model_size_gb(model.active_b, quant)
    usable = hw.usable_vram_gb
    biggest = max((g.vram_gb for g in hw.gpus), default=0)
    notes: list[str] = []
    draft = DRAFT_MODELS.get(model.draft_for) if speculative else None

    # --- decide strategy -------------------------------------------------
    if size_gb <= biggest - 1.0:
        strategy = "fits-one-GPU"
        verdict = "Fits on your biggest card alone — fastest, simplest."
        bw = max(g.bandwidth_gbs for g in hw.gpus)
        est = speed_ceiling_tok_s(bw, active_gb)
    elif size_gb <= usable:
        strategy = "split-both-GPUs"
        verdict = ("Too big for one card, fits split across both. Splitting "
                   "lets it FIT — it does not double speed; the cards pass "
                   "data between layers and memory bandwidth still rules.")
        est = speed_ceiling_tok_s(hw.combined_bandwidth_gbs, active_gb)
    elif model.is_moe and size_gb <= usable + hw.ram_gb * 0.7:
        strategy = "MoE-expert-offload"
        verdict = ("MoE: only a few expert sections wake per token. Keep "
                   "attention + hot experts in VRAM, cold experts in RAM "
                   "(--cpu-moe). Big brain, small active bytes per token.")
        # Effective bytes: active experts partly from RAM over PCIe.
        est = speed_ceiling_tok_s(hw.combined_bandwidth_gbs, active_gb) * 0.35  # rough offload penalty factor, not measured
        notes.append("Estimate assumes ~half the active experts are VRAM-cached; "
                     "run `gx6-turbo experts` to simulate your cache hit rate.")
    elif size_gb <= usable + hw.ram_gb * 0.7:
        strategy = "layer-streaming (last resort)"
        verdict = ("Dense model bigger than VRAM: layers stream from RAM "
                   "(AirLLM-style). It RUNS, but every token reads most of "
                   "the model over the slow RAM/PCIe path. Expect slow.")
        spill = size_gb - usable
        eff_bw = 1.0 / ((usable / size_gb) / max(hw.combined_bandwidth_gbs, 1)
                        + (spill / size_gb) / RAM_BANDWIDTH_GBS)
        est = speed_ceiling_tok_s(eff_bw, active_gb)
        notes.append("Better idea: smaller quant (q3/q2) or an MoE model "
                     "with the same total size but tiny active size.")
    else:
        strategy = "does-not-fit"
        verdict = ("Too big even for VRAM+RAM at this quant. Lower the quant "
                   "or pick a smaller/MoE model — no software fixes physics.")
        est = 0.0

    if draft and strategy in ("fits-one-GPU", "split-both-GPUs", "MoE-expert-offload"):
        notes.append(f"Speculative decoding: tiny draft {draft[0]} guesses "
                     f"tokens, big model verifies in bulk — same answers, "
                     f"often 1.2-2.5x depending on text/acceptance rate. Draft must "
                     f"share the family vocabulary.")
        est *= 1.5  # conservative mid-range, labelled as estimate

    # --- commands ---------------------------------------------------------
    # llama.cpp flags are identical on Windows and Linux; only the binary
    # name (.exe) and path separators differ.
    gguf = model.gguf or f"{model.name}.gguf"
    if win:
        gguf = ".\\models\\" + gguf
    server = "llama-server.exe" if win else "llama-server"
    llama = [f"{server} -m {gguf} --ctx-size {ctx} --flash-attn on",
             "             --cache-type-k q8_0 --cache-type-v q8_0"]
    if strategy == "fits-one-GPU":
        llama.append("             --n-gpu-layers all --split-mode none")
    elif strategy == "split-both-GPUs":
        llama.append(f"             --n-gpu-layers all --split-mode layer "
                     f"--tensor-split {tensor_split_ratio(hw)}")
    elif strategy == "MoE-expert-offload":
        llama.append(f"             --n-gpu-layers all --cpu-moe "
                     f"--tensor-split {tensor_split_ratio(hw)}")
        notes.append("--cpu-moe keeps MoE expert tensors in RAM; "
                     "--n-cpu-moe N offloads only the first N layers' experts "
                     "if you have VRAM to spare for hot experts.")
    elif strategy == "layer-streaming (last resort)":
        llama.append(f"             --n-gpu-layers auto --tensor-split {tensor_split_ratio(hw)}")
    if draft and strategy != "does-not-fit":
        draft_path = ".\\models\\" + draft[1] if win else draft[1]
        llama.append(f"             -md {draft_path} --spec-type draft-simple "
                     f"--spec-draft-n-max 3 -ngld all")
    commands = [" ".join(llama)]

    if model.ollama_tag:
        if win:
            # PowerShell: env vars are set per-session with $env:, then the
            # server is started in that same terminal (Ollama's Windows app
            # may already be running as a tray service — quit it first, or
            # set these as user environment variables and restart Ollama).
            commands.append('$env:OLLAMA_FLASH_ATTENTION="1"; '
                            '$env:OLLAMA_KV_CACHE_TYPE="q8_0"; '
                            '$env:OLLAMA_KEEP_ALIVE="-1"; ollama serve')
            notes.append("Windows: run the $env: line in PowerShell, leave "
                         "`ollama serve` running, then run the next command "
                         "in a second PowerShell window. If the Ollama tray "
                         "app is already running, quit it first so the env "
                         "vars take effect. Models live in "
                         "%USERPROFILE%\\.ollama\\models.")
        else:
            env = ("OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 "
                   "OLLAMA_KEEP_ALIVE=-1 ollama serve")
            commands.append(env)
        commands.append(f"ollama run {model.ollama_tag}")
        notes.append("Ollama splits layers across GPUs automatically; "
                     "keep-alive -1 stops the cold-reload wait.")
    notes.append("KV cache q8_0 halves context memory — often the flag that "
                 "turns 'doesn't fit' into 'fits'.")
    return Plan(strategy, verdict, size_gb, active_gb, round(est, 1),
                commands, notes)


# --------------------------------------------------------------------------
# 3. Router layer + response cache
# --------------------------------------------------------------------------

INSTANT_PATTERNS = [
    (r"\b(gpu|graphics card|vram|temperature)\b", "gpu_status"),
    (r"\b(videos? waiting|inbox|outbox|review)\b", "editor_status"),
    (r"\b(disk|storage|space left)\b", "disk_status"),
    (r"\b(what time|the time|what day|the date)\b", "time_now"),
    (r"^\s*remind me\b", "add_reminder"),
    (r"^\s*remember (that|this)\b", "remember"),
    (r"\b(my reminders|list reminders)\b", "list_reminders"),
]
HARD_HINTS = ("why", "explain", "plan", "design", "write", "code", "debug",
              "compare", "analyse", "analyze", "strategy", "edit plan",
              "summarise", "summarize", "brainstorm")


def classify_request(text: str) -> tuple[str, str]:
    """Return (route, reason): instant / fast / big."""
    t = text.lower().strip()
    for pattern, tool in INSTANT_PATTERNS:
        if re.search(pattern, t):
            return "instant", f"obvious command -> {tool}, no model needed"
    if len(t.split()) <= 6 and not any(h in t for h in HARD_HINTS):
        return "fast", "short simple ask -> fast model / shortcut phrasing"
    if any(h in t for h in HARD_HINTS) or len(t.split()) > 40:
        return "big", "hard thinking -> big model earns its wait"
    return "fast", "routine chat -> fast model"


class ResponseCache:
    """Exact + normalised prompt cache with TTL. The cheapest token is
    the one you never generate."""

    def __init__(self, ttl_s: float = 3600, max_entries: int = 512):
        self.ttl_s, self.max_entries = ttl_s, max_entries
        self._store: OrderedDict[str, tuple[float, str]] = OrderedDict()

    @staticmethod
    def _key(prompt: str) -> str:
        norm = re.sub(r"\s+", " ", prompt.lower().strip().strip("?.! "))
        return hashlib.sha256(norm.encode()).hexdigest()

    def get(self, prompt: str) -> str | None:
        item = self._store.get(self._key(prompt))
        if not item:
            return None
        ts, value = item
        if time.time() - ts > self.ttl_s:
            del self._store[self._key(prompt)]
            return None
        self._store.move_to_end(self._key(prompt))
        return value

    def put(self, prompt: str, value: str) -> None:
        self._store[self._key(prompt)] = (time.time(), value)
        self._store.move_to_end(self._key(prompt))
        while len(self._store) > self.max_entries:
            self._store.popitem(last=False)


# --------------------------------------------------------------------------
# 4. Expert-cache simulator (the "split into smaller chunks" core)
# --------------------------------------------------------------------------

def simulate_expert_cache(experts: int = 128, experts_active: int = 8,
                          expert_size_gb: float = 0.11, vram_budget_gb: float = 6.0,
                          tokens: int = 20000, zipf: float = 1.1,
                          seed: int = 42, gpu_bandwidth_gbs: float = 224.0) -> dict:
    """
    MoE routing is skewed: a minority of experts handle most tokens.
    Simulate an LRU hot-expert cache in VRAM; cold experts stream from RAM.
    Returns hit rate + effective bytes/token + tok/s ceiling estimate.
    """
    rng = random.Random(seed)
    weights = [1.0 / (i + 1) ** zipf for i in range(experts)]
    total_w = sum(weights)
    cdf, acc = [], 0.0
    for w in weights:
        acc += w / total_w
        cdf.append(acc)

    def pick() -> int:
        r = rng.random()
        lo, hi = 0, experts - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if cdf[mid] < r:
                lo = mid + 1
            else:
                hi = mid
        return lo

    capacity = max(1, int(vram_budget_gb / expert_size_gb))
    cache: OrderedDict[int, None] = OrderedDict()
    hits = misses = 0
    for _ in range(tokens):
        chosen = {pick() for _ in range(experts_active)}
        for e in chosen:
            if e in cache:
                hits += 1
                cache.move_to_end(e)
            else:
                misses += 1
                cache[e] = None
                if len(cache) > capacity:
                    cache.popitem(last=False)
    hit_rate = hits / max(1, hits + misses)
    # Bytes/token: hit experts read from VRAM, misses cross PCIe from RAM.
    vram_bytes = experts_active * expert_size_gb * hit_rate
    ram_bytes = experts_active * expert_size_gb * (1 - hit_rate)
    # Time per token = vram part at GPU bw + ram part at PCIe bw.
    t = vram_bytes / gpu_bandwidth_gbs + ram_bytes / PCIE_BANDWIDTH_GBS
    est = (1.0 / t * EFFICIENCY) if t > 0 else 0.0
    return {"experts": experts, "experts_active": experts_active,
            "expert_size_gb": expert_size_gb,
            "cache_capacity_experts": min(capacity, experts),
            "vram_budget_gb": vram_budget_gb, "tokens": tokens,
            "hit_rate": round(hit_rate, 3),
            "vram_gb_per_token": round(vram_bytes, 3),
            "ram_gb_per_token": round(ram_bytes, 3),
            "est_tok_s_ceiling": round(est, 1)}


# --------------------------------------------------------------------------
# 5. Benchmark harness
# --------------------------------------------------------------------------

BENCH_PROMPTS = [
    "Explain in two sentences why the sky is blue.",
    "Write a haiku about a home server.",
    "What is 17% of 240? Show one line of working.",
]


def bench_endpoint(endpoint: str, model: str, prompts=BENCH_PROMPTS,
                   mock: bool = False) -> dict:
    """Benchmark an Ollama /api/generate endpoint. Mock mode for tests."""
    results = []
    for prompt in prompts:
        if mock:
            results.append({"prompt": prompt, "ttft_s": 0.21,
                            "tok_s": 42.0, "total_s": 1.4, "tokens": 59})
            continue
        payload = json.dumps({"model": model, "prompt": prompt,
                              "stream": True}).encode()
        req = urllib.request.Request(endpoint.rstrip("/") + "/api/generate",
                                     data=payload,
                                     headers={"Content-Type": "application/json"})
        start = time.time()
        ttft, tokens = None, 0
        with urllib.request.urlopen(req, timeout=300) as resp:
            for raw in resp:
                chunk = json.loads(raw)
                if chunk.get("response"):
                    if ttft is None:
                        ttft = time.time() - start
                    tokens += 1
                if chunk.get("done"):
                    tokens = chunk.get("eval_count", tokens)
        total = time.time() - start
        gen_time = max(total - (ttft or 0), 0.001)
        results.append({"prompt": prompt, "ttft_s": round(ttft or total, 2),
                        "tok_s": round(tokens / gen_time, 1),
                        "total_s": round(total, 2), "tokens": tokens})
    avg_tok = sum(r["tok_s"] for r in results) / max(1, len(results))
    return {"model": model, "endpoint": endpoint, "mock": mock,
            "avg_tok_s": round(avg_tok, 1), "runs": results}


# --------------------------------------------------------------------------
# 6. Update check + changelog (v1.2)
#
# Same pattern as the GX6 Find in-app updater, adapted for desktop:
# pure version-compare / release-JSON / asset-selection logic (unit
# tested), a throttled background check on normal runs that can never
# break or meaningfully delay the tool, and an explicit check-update
# command. Downloading is offered, never forced; the installer is
# NEVER run automatically — the user runs it themselves.
# --------------------------------------------------------------------------

def version_parts(raw) -> tuple[int, ...] | None:
    """'v1.10', '1.10.1', 'V1.2-beta' -> (1, 10) / (1, 10, 1) / (1, 2).
    Suffixes after the numeric part are ignored. None if unparseable."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if s[:1] in ("v", "V"):
        s = s[1:].strip()
    m = re.match(r"(\d+(?:\.\d+)*)", s)
    if not m:
        return None
    return tuple(int(p) for p in m.group(1).split("."))


def clean_version(raw) -> str:
    parts = version_parts(raw)
    if parts:
        return ".".join(str(p) for p in parts)
    return str(raw or "").strip().lstrip("vV")


def compare_versions(a, b) -> int | None:
    """Numeric compare: 1.10 > 1.9, 1.2.1 > 1.2, 1.2 == v1.2.0.
    Negative/0/positive, or None if either side is unparseable."""
    pa, pb = version_parts(a), version_parts(b)
    if pa is None or pb is None:
        return None
    for i in range(max(len(pa), len(pb))):
        x = pa[i] if i < len(pa) else 0
        y = pb[i] if i < len(pb) else 0
        if x != y:
            return -1 if x < y else 1
    return 0


def is_newer(latest, current=VERSION) -> bool:
    return (compare_versions(latest, current) or 0) > 0


def select_release_asset(assets, os_name: str | None = None) -> dict | None:
    """Pick the installer for this platform from release assets.

    Linux: prefer gx6-turbo_<ver>_all.deb, then any gx6-turbo*.deb,
    then any .deb. Windows: prefer gx6-turbo-<ver>-setup.exe, then any
    gx6-turbo*.exe, then any .exe. Only https download URLs count.
    Assets may be raw GitHub dicts or normalised {name,url,size}."""
    target = detect_os(os_name)
    ext = ".exe" if target == "windows" else ".deb"
    candidates = []
    for a in assets or []:
        if not isinstance(a, dict):
            continue
        name = a.get("name") or ""
        url = a.get("browser_download_url") or a.get("url") or ""
        if name.lower().endswith(ext) and url.startswith("https://"):
            try:
                size = int(a.get("size") or 0)
            except (TypeError, ValueError):
                size = 0
            candidates.append({"name": name, "url": url, "size": size})
    if not candidates:
        return None
    if target == "windows":
        preferred = re.compile(r"(?i)^gx6-turbo-.+-setup\.exe$")
    else:
        preferred = re.compile(r"(?i)^gx6-turbo_.+_all\.deb$")
    for c in candidates:
        if preferred.match(c["name"]):
            return c
    for c in candidates:
        if c["name"].lower().startswith("gx6-turbo"):
            return c
    return candidates[0]


def notes_summary(body, max_lines: int = 8, max_chars: int = 600) -> str:
    """Short plain-text summary of markdown release notes for the
    update prompt: headings/bold/code markers stripped, bullets kept."""
    lines = []
    for raw in str(body or "").replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        line = re.sub(r"^#{1,6}\s*", "", line)
        line = re.sub(r"^[-*]\s+", "• ", line)
        line = line.replace("**", "").replace("__", "").replace("`", "")
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line).strip()
        if line:
            lines.append(line)
    if not lines:
        return ""
    out = "\n".join(lines[:max_lines])
    truncated = len(lines) > max_lines
    if len(out) > max_chars:
        out = out[:max_chars].rsplit(" ", 1)[0]
        truncated = True
    return out + ("\n…" if truncated else "")


def parse_release(payload, os_name: str | None = None) -> dict | None:
    """Parse a GitHub releases/latest payload (dict or JSON text).
    Returns {tag, version, title, notes, page_url, asset} or None on
    malformed input / missing or unparseable tag_name."""
    if isinstance(payload, (str, bytes)):
        try:
            payload = json.loads(payload)
        except (ValueError, UnicodeDecodeError):
            return None
    if not isinstance(payload, dict):
        return None
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or version_parts(tag) is None:
        return None
    return {
        "tag": tag,
        "version": clean_version(tag),
        "title": str(payload.get("name") or "").strip(),
        "notes": str(payload.get("body") or "").strip(),
        "page_url": str(payload.get("html_url") or RELEASES_PAGE_URL),
        "asset": select_release_asset(payload.get("assets"), os_name),
    }


def fetch_latest_release(timeout: float = UPDATE_FETCH_TIMEOUT_S,
                         os_name: str | None = None,
                         opener=None) -> tuple[dict | None, str | None]:
    """GET releases/latest. Returns (release, None) on success or
    (None, plain-language error) — offline, rate-limited, no release
    yet, or unexpected payload. Never raises."""
    req = urllib.request.Request(UPDATE_API_URL, headers={
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        # GitHub requires a User-Agent; no personal data in it.
        "User-Agent": f"Boost-GX6/{VERSION}",
    })
    open_url = opener or urllib.request.urlopen
    try:
        with open_url(req, timeout=timeout) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            return None, ("Couldn't check for updates right now — GitHub "
                          "is rate-limiting checks from this network. "
                          "Try again later.")
        if e.code == 404:
            return None, "No Boost GX6 release found on GitHub yet."
        return None, (f"Couldn't check for updates — GitHub answered "
                      f"{e.code}. Try again later.")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None, ("Couldn't check for updates. Check your internet "
                      "connection and try again.")
    release = parse_release(body, os_name)
    if release is None:
        return None, ("Couldn't check for updates — GitHub sent "
                      "something unexpected. Try again later.")
    return release, None


def update_state_path() -> Path:
    """Where the once-a-day check timestamp + last result are cached.
    GX6_TURBO_UPDATE_STATE overrides it (used by tests)."""
    override = os.environ.get("GX6_TURBO_UPDATE_STATE")
    if override:
        return Path(override)
    if is_windows():
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
        return base / "GX6" / "Turbo" / "update-check.json"
    cache = os.environ.get("XDG_CACHE_HOME")
    base = Path(cache) if cache else Path.home() / ".cache"
    return base / "gx6-turbo" / "update-check.json"


def _read_update_state(path: Path | None = None) -> dict:
    try:
        data = json.loads((path or update_state_path()).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_update_state(state: dict, path: Path | None = None) -> None:
    try:
        target = path or update_state_path()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(state))
    except OSError:
        pass  # cache is best-effort; never break the tool over it


def update_check_due(state: dict, now: float | None = None,
                     interval_s: float = UPDATE_CHECK_INTERVAL_S) -> bool:
    if os.environ.get("GX6_TURBO_NO_UPDATE_CHECK"):
        return False
    try:
        last = float(state.get("last_check") or 0)
    except (TypeError, ValueError):
        last = 0.0
    return (now if now is not None else time.time()) - last >= interval_s


def format_update_notice(release: dict, current: str = VERSION) -> str:
    """The 'new version available' message: version, changelog summary
    from the release notes, and the right installer download link."""
    lines = [format_status("info", f"Boost GX6 {release['version']} is "
                           f"available (you have {current}).")]
    summary = notes_summary(release.get("notes", ""))
    if summary:
        lines += ["", "What's new:", summary]
    asset = release.get("asset")
    if asset:
        lines += ["", f"Download for your system: {asset['url']}"]
    lines.append(f"Release page: {release.get('page_url') or RELEASES_PAGE_URL}")
    lines.append("Run `gx6-turbo check-update` to download it. "
                 "Nothing is installed automatically.")
    return "\n".join(lines)


class _BackgroundUpdateCheck:
    """Once-a-day check on a daemon thread. The main command runs
    first; finish() waits only a few seconds at most (the fetch has a
    short timeout), then prints a notice to stderr if a newer release
    exists. Any failure is silent — offline never breaks the tool."""

    def __init__(self):
        self._result: dict | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        try:
            if not update_check_due(_read_update_state()):
                return
        except Exception:
            return

        def work():
            try:
                release, _err = fetch_latest_release()
                state = {"last_check": time.time()}
                if release:
                    state["latest_version"] = release["version"]
                _write_update_state(state)
                self._result = release
            except Exception:
                pass  # background check must never break the tool

        self._thread = threading.Thread(target=work, daemon=True,
                                        name="gx6-turbo-update-check")
        self._thread.start()

    def finish(self, wait_s: float = UPDATE_FETCH_TIMEOUT_S + 0.5) -> None:
        if self._thread is None:
            return
        self._thread.join(timeout=wait_s)
        try:
            if self._result and is_newer(self._result["version"]):
                print("\n" + format_update_notice(self._result),
                      file=sys.stderr)
        except Exception:
            pass


def download_asset(asset: dict, dest_dir, opener=None) -> Path:
    """Download an installer asset to dest_dir. Written to a .part
    sibling first and renamed only after a size sanity check, so a
    half-download is never mistaken for the installer. Returns the
    final path; raises OSError/ValueError on failure. The file is
    NOT run — installing stays the user's explicit step."""
    url = asset.get("url") or ""
    name = Path(asset.get("name") or "").name
    if not url.startswith("https://") or not name:
        raise ValueError("refusing to download: asset has no https URL")
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / name
    part = dest_dir / (name + ".part")
    req = urllib.request.Request(url, headers={
        "User-Agent": f"Boost-GX6/{VERSION}",
        "Accept": "application/octet-stream",
    })
    open_url = opener or urllib.request.urlopen
    done = 0
    try:
        with open_url(req, timeout=60) as resp, open(part, "wb") as fh:
            while True:
                chunk = resp.read(64 * 1024)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
        expected = int(asset.get("size") or 0)
        if done == 0 or (expected > 0 and done != expected):
            raise ValueError(f"download incomplete ({done} bytes"
                             + (f", expected {expected}" if expected else "")
                             + ") — not keeping it")
        part.replace(dest)
    except BaseException:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return dest


def run_check_update(download: bool = False, download_dir=None,
                     input_fn=input, out=None) -> int:
    """Explicit `gx6-turbo check-update`: live check, plain result,
    offer to download the right installer. Never auto-installs."""
    out = out or sys.stdout
    release, error = fetch_latest_release(timeout=10.0)
    _write_update_state({"last_check": time.time(),
                         **({"latest_version": release["version"]}
                            if release else {})})
    if error:
        print(format_error(error), file=out)
        print(f"You have Boost GX6 {VERSION}. "
              f"Releases: {RELEASES_PAGE_URL}", file=out)
        return 1
    if not is_newer(release["version"]):
        if compare_versions(release["version"], VERSION) == 0:
            print(format_status("ok", f"You're up to date — Boost GX6 "
                                f"{VERSION} is the latest release."),
                  file=out)
        else:
            print(format_status("ok", f"You're up to date — Boost GX6 "
                                f"{VERSION} is newer than the latest "
                                f"published release "
                                f"({release['version']})."), file=out)
        return 0
    print(format_update_notice(release), file=out)
    asset = release.get("asset")
    if not asset:
        print("No installer for your system is attached to that release "
              "yet — use the release page above.", file=out)
        return 0
    want = download
    if not want and sys.stdin.isatty():
        try:
            answer = input_fn(f"Download {asset['name']} now? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        want = answer.strip().lower() in ("y", "yes")
    if not want:
        print(format_status("info", "Not downloaded. Run "
                            "`gx6-turbo check-update --download` when "
                            "you're ready."), file=out)
        return 0
    dest_dir = Path(download_dir) if download_dir else (
        Path.home() / "Downloads"
        if (Path.home() / "Downloads").is_dir() else Path.cwd())
    try:
        saved = download_asset(asset, dest_dir)
    except Exception as e:  # network, disk, size mismatch — say so plainly
        print(format_error(f"Download failed: {e}"), file=out)
        print(f"Get it manually: {asset['url']}", file=out)
        return 1
    print(format_status("ok", f"Downloaded: {saved}"), file=out)
    if is_windows():
        print("To install: double-click that file. It is not "
              "code-signed yet, so Windows SmartScreen may warn — "
              "choose 'More info → Run anyway' only if you trust it, "
              "and verify it against SHA256SUMS.txt on the release "
              "page. Boost GX6 never installs updates by itself.",
              file=out)
    else:
        print(f"To install: sudo apt install ./{saved.name}  "
              f"(from {saved.parent})", file=out)
        print("Verify it against SHA256SUMS.txt on the release page. "
              "Boost GX6 never installs updates by itself.", file=out)
    return 0


# Embedded fallback so `gx6-turbo changelog` always shows something,
# even when CHANGELOG.md isn't installed next to the script.
BUNDLED_CHANGELOG = f"""Boost GX6 {VERSION} — changelog (summary)

v1.3.0 — new name Boost GX6 (formerly GX6 Turbo) + GX design polish
  • Same app, new name: Boost GX6. The command stays gx6-turbo and
    the repo/package/installer filenames are unchanged, so updates
    and settings keep working. Icon and credit unchanged.
  • One GX look everywhere: consistent output cards and tables,
    labelled OK / NOTE / WARNING / ERROR / EMPTY states (never
    colour alone), loading spinner on slow steps, one-time tips.
  • New: gx6-turbo gui (desktop window, same engine), about,
    tips; --json / --card output choice; --plain and --no-color
    for screen readers and dumb terminals (NO_COLOR honoured).
  • Piped profile/experts/bench output is still JSON, exactly as
    before. Updates still never install automatically.

v1.2.0 — update check + changelog
  • Checks GitHub Releases for a newer version at most once a day
    in the background (silent offline; GX6_TURBO_NO_UPDATE_CHECK=1
    turns it off). check-update [--download], --version, changelog.

Full changelog: {CHANGELOG_URL}
"""


def changelog_text() -> str:
    """Bundled CHANGELOG.md if installed next to the script (or in the
    .deb doc dir / current folder), else the embedded summary."""
    here = Path(__file__).resolve().parent
    for candidate in (here / "CHANGELOG.md",
                      # .deb layout: /usr/share/gx6-turbo/gx6_turbo.py,
                      # docs in /usr/share/doc/gx6-turbo/
                      here.parent / "doc" / "gx6-turbo" / "CHANGELOG.md",
                      Path.cwd() / "CHANGELOG.md"):
        try:
            if candidate.is_file():
                return candidate.read_text(errors="replace")
        except OSError:
            continue
    return BUNDLED_CHANGELOG


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

EXPLAIN = """Boost GX6 in simple English
============================
A language model answers by reading its own brain, word by word.
Speed = how fast your GPU memory can be read, divided by how much
brain it must read for each word. That is physics. No software
creates memory speed.

So Boost GX6 wins four honest ways:
1. Read less brain per word — squeeze the model (quantization), or
   use an MoE model split into expert sections where only a few
   sections wake up per word, keeping hot sections in GPU memory.
2. Guess words ahead — a tiny model drafts, the big model checks
   in bulk (speculative decoding). Same answers, faster.
3. Don't wake the big brain for easy jobs — shortcuts, a fast
   model, and a cache answer routine things instantly.
4. Overlap work — tools in parallel, answers streaming.

What it cannot do: run a data-centre-size frontier model fast on a
low-end card. What it can do: make a 30B-class expert model feel
quick on two small cards, and make everything routine feel instant.
"""


def about_text() -> str:
    """About / licences card — the tidy single place for credit,
    licence, links and trademark notes (also shown in the GUI)."""
    return render_card(
        f"About {DISPLAY_NAME} {VERSION}",
        rows=[("Created by", "GeniusX6 (Adhip Pandey)"),
              ("Formerly", "GX6 Turbo — same app, new name from "
                           "v1.3.0. The command stays gx6-turbo; "
                           "repo and installer filenames unchanged, "
                           "so updates and settings keep working."),
              ("What", "Run a bigger LLM on the GPU you already own — "
                       "as fast as physics allows."),
              ("Price", "Free and unlimited. No account, no tracking."),
              ("Licence", "MIT — see LICENSE. The MIT licence covers "
                          "the code; it does not grant any right to use "
                          "the Boost GX6, GX6 Turbo or GeniusX6 names or "
                          "icon to "
                          "endorse a fork. Forks use their own name/icon."),
              ("Built with", "Python 3.10+ standard library only — no "
                             "third-party dependencies. The GUI uses "
                             "Tkinter, part of standard Python."),
              ("Artwork", "Icon and banner are original code-drawn GX6 "
                          "artwork (assets/generate_banner.py; banner "
                          "text rendered to pixels with DejaVu Sans, "
                          "font not bundled)."),
              ("Releases", RELEASES_PAGE_URL),
              ("Changelog", CHANGELOG_URL)],
        footer="Boost GX6 is an independent, unofficial app. It is not "
               "affiliated with, endorsed by, or sponsored by Microsoft, "
               "NVIDIA, the Ollama project, or the llama.cpp project. "
               "All product and company names are trademarks of their "
               "respective owners, used only to describe compatibility.")


def explain_text() -> str:
    return render_card(
        "Boost GX6 in simple English",
        sections=[
            ("The physics", [
                "A language model answers by reading its own brain, word "
                "by word. Speed = how fast your GPU memory can be read, "
                "divided by how much brain it must read for each word. "
                "No software creates memory speed."]),
            ("Four honest ways Boost GX6 wins", [
                "1. Read less brain per word — squeeze the model "
                "(quantization), or use an MoE model split into expert "
                "sections where only a few wake per word, hot sections "
                "kept in GPU memory.",
                "2. Guess words ahead — a tiny model drafts, the big "
                "model checks in bulk (speculative decoding). Same "
                "answers, faster.",
                "3. Don't wake the big brain for easy jobs — shortcuts, "
                "a fast model, and a cache answer routine things "
                "instantly.",
                "4. Overlap work — tools in parallel, answers streaming."]),
            ("Honest limits", [
                "It cannot run a data-centre-size frontier model fast on "
                "a low-end card. It can make a 30B-class expert model "
                "feel quick on two small cards, and routine jobs feel "
                "instant."])],
        footer="Next: gx6-turbo profile, then "
               "gx6-turbo plan --model qwen3:30b-a3b")


def profile_dict(hw: Hardware) -> dict:
    return {"os": hw.os_name or detect_os(),
            "gpus": [asdict(g) for g in hw.gpus],
            "total_vram_gb": hw.total_vram_gb,
            "usable_vram_gb": round(hw.usable_vram_gb, 1),
            "combined_bandwidth_gbs": round(hw.combined_bandwidth_gbs),
            "ram_gb": hw.ram_gb, "cpu": hw.cpu_name,
            "cpu_cores": hw.cpu_cores}


def render_profile(hw: Hardware, reference_fallback: bool = False) -> str:
    if hw.gpus:
        gpu_rows = [[f"GPU {i}", g.name, f"{g.vram_gb:.1f} GB",
                     f"{g.bandwidth_gbs:.0f} GB/s"]
                    for i, g in enumerate(hw.gpus)]
        gpu_section = render_table(
            ["", "GPU", "VRAM", "Bandwidth"], gpu_rows).splitlines()
    else:
        gpu_section = [format_empty(
            "No NVIDIA GPU detected on this machine.",
            "Install the NVIDIA driver (for nvidia-smi), or use "
            "--reference to plan for the reference dual-3050 PC.")]
    card = render_card(
        "Boost GX6 profile",
        rows=[("OS", hw.os_name or detect_os()),
              ("CPU", f"{hw.cpu_name or 'unknown'} "
                      f"({hw.cpu_cores} cores)"),
              ("RAM", f"{hw.ram_gb:.1f} GB"),
              ("Total VRAM", f"{hw.total_vram_gb:.1f} GB "
                             f"({hw.usable_vram_gb:.1f} GB usable)"),
              ("Bandwidth", f"~{hw.combined_bandwidth_gbs:.0f} GB/s "
                            f"combined (layer-split pipeline)")],
        sections=[("Graphics cards", gpu_section)],
        footer="Next: gx6-turbo plan --model qwen3:30b-a3b")
    if reference_fallback:
        card = format_status(
            "warn", "No NVIDIA GPU detected here — showing the "
                    "reference dual-3050 PC instead.") + "\n" + card
    return card


def render_experts(result: dict) -> str:
    return render_card(
        "Boost GX6 expert-cache simulation",
        rows=[("Experts", f"{result['experts']} total, "
                          f"{result['experts_active']} active per token"),
              ("VRAM cache", f"{result['vram_budget_gb']:.1f} GB "
                             f"(holds {result['cache_capacity_experts']} "
                             f"experts)"),
              ("Hit rate", f"{result['hit_rate'] * 100:.1f}% "
                           f"over {result['tokens']} simulated tokens"),
              ("Read/token", f"{result['vram_gb_per_token']:.2f} GB from "
                             f"VRAM + {result['ram_gb_per_token']:.2f} GB "
                             f"from RAM"),
              ("Est. ceiling", f"~{result['est_tok_s_ceiling']:.0f} "
                               f"tokens/sec (simulation, not a "
                               f"measurement)")],
        footer="Synthetic skewed routing — real hit rates vary by "
               "model and workload. Measure with gx6-turbo bench.")


def render_bench(result: dict) -> str:
    rows = [[f"Run {i + 1}", f"{r['ttft_s']:.2f} s",
             f"{r['tok_s']:.1f}", f"{r['total_s']:.2f} s",
             str(r["tokens"])]
            for i, r in enumerate(result["runs"])]
    table = render_table(["", "First token", "tok/s", "Total", "Tokens"],
                         rows).splitlines() if rows else \
        [format_empty("No benchmark runs completed.",
                      "Check the endpoint is running, then try again.")]
    return render_card(
        "Boost GX6 benchmark" + (" (mock data)" if result["mock"] else ""),
        rows=[("Model", result["model"]),
              ("Endpoint", result["endpoint"]),
              ("Average", f"{result['avg_tok_s']:.1f} tokens/sec"
                          + (" (mock — not measured)" if result["mock"]
                             else " (measured)"))],
        sections=[("Runs", table)])


def _hw_from_args(args) -> tuple[Hardware, bool]:
    """(hardware, used_reference_fallback)"""
    os_name = getattr(args, "os", None)
    if os_name == "auto":
        os_name = None
    if getattr(args, "reference", False):
        return reference_hardware(os_name), False
    with Loading("Detecting GPUs, RAM and CPU…"):
        hw = profile_hardware(os_name)
    if not hw.gpus:
        return reference_hardware(os_name), True
    return hw, False


def _want_json(args) -> bool:
    """JSON when asked (--json) or when piped (scripts keep working
    exactly as before); cards/tables on a terminal or with --card."""
    if getattr(args, "json", False):
        return True
    if getattr(args, "card", False):
        return False
    return not sys.stdout.isatty()


def _add_output_flags(sp):
    group = sp.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true",
                       help="machine-readable JSON (default when piped)")
    group.add_argument("--card", action="store_true",
                       help="human card/table view (default on a terminal)")


# --------------------------------------------------------------------------
# Desktop GUI (v1.3) — same engine, GX design system, stdlib Tkinter.
# Optional: if Tkinter/a display is missing, `gui` says so plainly and
# points at the CLI instead of crashing. Every button runs the same
# code as the CLI command of the same name.
# --------------------------------------------------------------------------

def gui_text_for(action: str, model_spec: str = "qwen3:30b-a3b") -> str:
    """Plain-text result for a GUI action (unit-testable headless)."""
    if action == "explain":
        return explain_text()
    if action == "about":
        return about_text()
    if action == "changelog":
        return changelog_text()
    hw, fallback = _hw_from_args(type("A", (), {"os": "auto",
                                                "reference": False})())
    if action == "profile":
        return render_profile(hw, fallback)
    if action == "plan":
        model = parse_model_spec(model_spec)
        plan = plan_model(model, hw)
        head = render_card(
            "Model", rows=[("Model", f"{model.name} "
                                     f"({model.params_b}B total"
                                     + (f", {model.active_b}B "
                                        f"active/token" if model.is_moe
                                        else "") + ")"),
                           ("Hardware", ", ".join(
                               f"{g.name} {g.vram_gb:.0f}GB"
                               for g in hw.gpus)
                            + f"; RAM {hw.ram_gb:.0f}GB")])
        return head + "\n\n" + plan.render()
    raise ValueError(f"unknown GUI action '{action}'")


def run_gui() -> int:
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        print(format_error(
            "The desktop GUI needs Tkinter (part of standard Python), "
            "which is not installed here.",
            "Linux: install python3-tk. Or use the CLI: "
            "gx6-turbo explain / profile / plan."))
        return 1
    try:
        root = tk.Tk()
    except Exception as e:  # no display, etc. — say so, don't crash
        print(format_error(f"Could not open a window ({e}).",
                           "Use the CLI instead: gx6-turbo explain"))
        return 1

    root.title(f"{DISPLAY_NAME} {VERSION} — GeniusX6 (Adhip Pandey)")
    root.configure(bg=GX_COLORS["gx-black"])
    root.minsize(760, 560)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("GX.TFrame", background=GX_COLORS["gx-black"])
    style.configure("GX.TLabel", background=GX_COLORS["gx-black"],
                    foreground=GX_COLORS["text"], font=("TkDefaultFont", 11))
    style.configure("GXMuted.TLabel", background=GX_COLORS["gx-black"],
                    foreground=GX_COLORS["muted"], font=("TkDefaultFont", 10))
    style.configure("GX.TButton", background=GX_COLORS["surface"],
                    foreground=GX_COLORS["text"], font=("TkDefaultFont", 11),
                    padding=(12, 8))
    style.map("GX.TButton",
              background=[("active", GX_COLORS["border"]),
                          ("disabled", GX_COLORS["gx-black"])],
              foreground=[("disabled", GX_COLORS["muted"])])

    frame = ttk.Frame(root, style="GX.TFrame", padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text=DISPLAY_NAME, style="GX.TLabel",
              font=("TkDefaultFont", 22, "bold")).pack(anchor="w")
    ttk.Label(frame, text="Run a bigger LLM on the GPU you already own. "
                          "Same app, new name — formerly GX6 Turbo; "
                          "the command stays gx6-turbo. Free and "
                          "unlimited — created by GeniusX6 "
                          "(Adhip Pandey).",
              style="GXMuted.TLabel", wraplength=720).pack(anchor="w",
                                                           pady=(0, 12))

    buttons = ttk.Frame(frame, style="GX.TFrame")
    buttons.pack(fill="x", pady=(0, 8))
    status = ttk.Label(frame, text="Ready. Pick an action above.",
                       style="GXMuted.TLabel")
    output = tk.Text(frame, wrap="word", height=24,
                     bg=GX_COLORS["surface"], fg=GX_COLORS["text"],
                     insertbackground=GX_COLORS["text"],
                     font=("TkFixedFont", 10), padx=10, pady=10,
                     relief="flat", highlightthickness=1,
                     highlightbackground=GX_COLORS["border"])
    # Empty state: labelled text, not a blank box.
    output.insert("1.0", format_empty(
        "Nothing here yet.",
        "Choose Profile to see your hardware, or Plan for a model "
        "strategy with exact run commands."))
    output.configure(state="disabled")

    model_var = tk.StringVar(value="qwen3:30b-a3b")
    ttk.Label(buttons, text="Model:", style="GX.TLabel").pack(side="left")
    model_entry = ttk.Entry(buttons, textvariable=model_var, width=22)
    model_entry.pack(side="left", padx=(4, 12))

    action_buttons = []

    def show(action):
        for b in action_buttons:
            b.configure(state="disabled")
        status.configure(text=f"WORKING: running {action}…")
        root.update_idletasks()

        def work():
            try:
                text = gui_text_for(action, model_var.get().strip()
                                    or "qwen3:30b-a3b")
                done = f"OK: {action} finished."
            except Exception as e:  # error state, in words
                text = format_error(str(e),
                                    "Check the model name, e.g. "
                                    "qwen3:30b-a3b or 14b.")
                done = f"ERROR: {action} failed — see details below."

            def apply():
                output.configure(state="normal")
                output.delete("1.0", "end")
                output.insert("1.0", text)
                output.configure(state="disabled")
                status.configure(text=done)
                for b in action_buttons:
                    b.configure(state="normal")
            root.after(0, apply)
        threading.Thread(target=work, daemon=True).start()

    for label, action in (("Profile", "profile"), ("Plan model", "plan"),
                          ("Explain", "explain"), ("Changelog", "changelog"),
                          ("About / licences", "about")):
        btn = ttk.Button(buttons, text=label, style="GX.TButton",
                         command=lambda a=action: show(a))
        btn.pack(side="left", padx=(0, 8))
        action_buttons.append(btn)
    status.pack(anchor="w", pady=(0, 8))
    output.pack(fill="both", expand=True)
    ttk.Label(frame, text="Tip: every button runs the same code as the "
                          "CLI command of the same name. Updates are "
                          "never installed automatically "
                          "(gx6-turbo check-update).",
              style="GXMuted.TLabel", wraplength=720).pack(anchor="w",
                                                           pady=(8, 0))
    action_buttons[0].focus_set()  # keyboard-first: visible starting point
    root.mainloop()
    return 0


HELP_EPILOG = """examples:
  gx6-turbo explain                     the idea in simple English
  gx6-turbo profile                     your GPUs / RAM / bandwidth
  gx6-turbo plan --model qwen3:30b-a3b  strategy + exact commands
  gx6-turbo experts                     MoE expert-cache simulation
  gx6-turbo bench --model qwen2.5:14b   measure a real endpoint
  gx6-turbo gui                         desktop window (same engine)
  gx6-turbo check-update                newer version? (never auto-installs)
  gx6-turbo about                       version, licence, links

output & accessibility:
  On a terminal you get GX cards/tables; piped output is JSON, as
  before (--json / --card force either). Status is always labelled
  in words (OK / NOTE / WARNING / ERROR), never colour alone.
  --plain or GX6_TURBO_PLAIN=1: ASCII only, for screen readers.
  --no-color, NO_COLOR or GX6_TURBO_NO_COLOR=1: no colour.

one-time tips:
  Each command shows its tip once, then never again. Review them
  with `gx6-turbo tips`, reset with `gx6-turbo tips --reset`, or
  turn them off with GX6_TURBO_NO_TIPS=1.

name:
  Boost GX6 (formerly GX6 Turbo) — same app, new name from v1.3.0.
  The command stays gx6-turbo; repository, package and installer
  filenames are unchanged, so updates and settings keep working.

Created by GeniusX6 (Adhip Pandey). Free and unlimited. MIT licence.
"""


def main(argv=None) -> int:
    global _PLAIN, _NO_COLOR
    p = argparse.ArgumentParser(
        prog="gx6-turbo",
        description="Boost GX6 (formerly GX6 Turbo) — run a bigger LLM "
                    "on the GPU you already "
                    "own, as fast as physics allows. Profiles your "
                    "hardware, picks a strategy, prints exact llama.cpp "
                    "/ Ollama commands, routes easy jobs, simulates MoE "
                    "expert caching, and benchmarks endpoints.",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", action="version",
                   version=f"{DISPLAY_NAME} {VERSION} — created by "
                           f"GeniusX6 "
                           f"(Adhip Pandey)")
    p.add_argument("--plain", action="store_true",
                   help="ASCII-only output, no colour/box-drawing "
                        "(screen readers, dumb terminals)")
    p.add_argument("--no-color", action="store_true",
                   help="disable colour (NO_COLOR is also honoured)")
    p.add_argument("--about", action="store_true",
                   help="show about / licences")
    p.add_argument("--check-update", action="store_true",
                   help="check GitHub Releases for a newer Boost GX6")
    p.add_argument("--download", action="store_true",
                   help="with --check-update: download the installer "
                        "without asking (it is never run automatically)")
    p.add_argument("--changelog", action="store_true",
                   help="show the changelog")
    sub = p.add_subparsers(dest="cmd")
    sp = sub.add_parser("profile", help="detect GPUs/RAM/CPU")
    sp.add_argument("--reference", action="store_true", help="reference dual-3050 PC")
    sp.add_argument("--os", choices=["auto", "linux", "windows"], default="auto",
                    help="target OS for profiling/commands (default: this machine)")
    _add_output_flags(sp)
    sp = sub.add_parser("plan", help="strategy + exact commands for a model")
    sp.add_argument("--model", required=True,
                    help="catalogue name (qwen3:30b-a3b) or spec (14b, 30b-a3b)")
    sp.add_argument("--quant", default="q4_k_m")
    sp.add_argument("--ctx", type=int, default=8192)
    sp.add_argument("--no-speculative", action="store_true")
    sp.add_argument("--reference", action="store_true", help="reference dual-3050 PC")
    sp.add_argument("--os", choices=["auto", "linux", "windows"], default="auto",
                    help="print Linux or Windows (PowerShell) commands")
    sp = sub.add_parser("experts", help="simulate MoE hot-expert VRAM cache")
    sp.add_argument("--experts", type=int, default=128)
    sp.add_argument("--active", type=int, default=8)
    sp.add_argument("--expert-gb", type=float, default=0.11)
    sp.add_argument("--vram-gb", type=float, default=6.0)
    _add_output_flags(sp)
    sp = sub.add_parser("route", help="classify a request: instant/fast/big")
    sp.add_argument("text")
    sp = sub.add_parser("bench", help="benchmark an Ollama endpoint")
    sp.add_argument("--endpoint", default="http://127.0.0.1:11434")
    sp.add_argument("--model", default="qwen2.5:14b")
    sp.add_argument("--mock", action="store_true",
                    help="mock data only — clearly labelled, not measured")
    _add_output_flags(sp)
    sub.add_parser("explain", help="simple-English explanation")
    sub.add_parser("gui", help="desktop window (same engine as the CLI)")
    sub.add_parser("about", help="version, credit, licence and links")
    sp = sub.add_parser("tips", help="show the one-time tips / reset them")
    sp.add_argument("--reset", action="store_true",
                    help="forget which tips were shown (they show once more)")
    sp = sub.add_parser("check-update",
                        help="check for a newer Boost GX6 on GitHub")
    sp.add_argument("--download", action="store_true",
                    help="download the installer without asking "
                         "(never run automatically)")
    sp.add_argument("--download-dir",
                    help="folder to download into (default: ~/Downloads)")
    sub.add_parser("changelog", help="show the changelog")
    sub.add_parser("version", help="show the Boost GX6 version")
    args = p.parse_args(argv)
    _PLAIN = bool(args.plain)
    _NO_COLOR = bool(args.no_color)

    if args.about or args.cmd == "about":
        print(about_text())
        return 0
    if args.check_update:
        with Loading("Checking GitHub Releases for updates…"):
            return run_check_update(download=args.download)
    if args.changelog or args.cmd == "changelog":
        print(changelog_text())
        return 0
    if args.cmd == "version":
        print(f"{DISPLAY_NAME} {VERSION} — created by GeniusX6 "
              f"(Adhip Pandey)")
        return 0
    if args.cmd == "tips":
        if args.reset:
            try:
                tips_state_path().unlink(missing_ok=True)
            except OSError:
                pass
            print(format_status("ok", "Tips reset — each will show "
                                      "once more."))
            return 0
        print(render_card("Boost GX6 tips",
                          sections=[("One tip per command, shown once",
                                     [f"{cmd}: {tip}"
                                      for cmd, tip in TIPS.items()])],
                          footer="Turn tips off: GX6_TURBO_NO_TIPS=1. "
                                 "Reset: gx6-turbo tips --reset"))
        return 0
    if args.cmd == "check-update":
        with Loading("Checking GitHub Releases for updates…"):
            rc = run_check_update(download=args.download,
                                  download_dir=args.download_dir)
        maybe_show_tip("check-update")
        return rc
    if args.cmd == "gui":
        return run_gui()
    if not args.cmd:
        p.print_help()
        return 2

    # Normal run: throttled background update check (once a day, short
    # timeout, silent offline). Notice goes to stderr so JSON output
    # on stdout stays clean.
    update_check = _BackgroundUpdateCheck()
    update_check.start()
    try:
        rc = _run_command(args)
    except ValueError as e:
        print(format_error(str(e),
                           "Try `gx6-turbo plan --model qwen3:30b-a3b` "
                           "or `gx6-turbo --help`."), file=sys.stderr)
        rc = 2
    except (urllib.error.URLError, OSError) as e:
        print(format_error(f"Could not reach the endpoint ({e}).",
                           "Is Ollama running? Check --endpoint, or "
                           "try `gx6-turbo bench --mock` to see the "
                           "output shape."), file=sys.stderr)
        rc = 1
    finally:
        update_check.finish()
    if rc == 0:
        maybe_show_tip(args.cmd)
    return rc


def _run_command(args) -> int:
    if args.cmd == "profile":
        hw, fallback = _hw_from_args(args)
        if _want_json(args):
            if fallback:
                print(format_status(
                    "warn", "No NVIDIA GPU detected here — showing "
                            "the reference dual-3050 PC."),
                    file=sys.stderr)
            print(json.dumps(profile_dict(hw), indent=2))
        else:
            print(render_profile(hw, fallback))
    elif args.cmd == "plan":
        hw, fallback = _hw_from_args(args)
        model = parse_model_spec(args.model)
        plan = plan_model(model, hw, quant=args.quant, ctx=args.ctx,
                          speculative=not args.no_speculative,
                          os_name=None if args.os == "auto" else args.os)
        if fallback:
            print(format_status(
                "warn", "No NVIDIA GPU detected here — planning for "
                        "the reference dual-3050 PC."), file=sys.stderr)
        print(render_card(
            "Model",
            rows=[("Model", f"{model.name} ({model.params_b}B total"
                            + (f", {model.active_b}B active/token"
                               if model.is_moe else "")
                            + f"), quant {args.quant}"),
                  ("Hardware", ", ".join(
                      f"{g.name} {g.vram_gb:.0f}GB" for g in hw.gpus)
                   + f"; RAM {hw.ram_gb:.0f}GB")]))
        print()
        print(plan.render())
    elif args.cmd == "experts":
        if args.experts < 1 or args.active < 1 or args.expert_gb <= 0 \
                or args.vram_gb <= 0:
            raise ValueError("experts/active/expert-gb/vram-gb must all "
                             "be positive")
        with Loading("Simulating expert cache…"):
            result = simulate_expert_cache(
                experts=args.experts, experts_active=args.active,
                expert_size_gb=args.expert_gb, vram_budget_gb=args.vram_gb)
        print(json.dumps(result, indent=2) if _want_json(args)
              else render_experts(result))
    elif args.cmd == "route":
        route, reason = classify_request(args.text)
        print(render_card("Boost GX6 route",
                          rows=[("Request", args.text),
                                ("Route", route),
                                ("Why", reason)]))
    elif args.cmd == "bench":
        with Loading(f"Benchmarking {args.model} at {args.endpoint}…"):
            result = bench_endpoint(args.endpoint, args.model,
                                    mock=args.mock)
        print(json.dumps(result, indent=2) if _want_json(args)
              else render_bench(result))
    elif args.cmd == "explain":
        print(explain_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
