#!/usr/bin/env bash
# Build gx6-turbo_<version>_all.deb — Debian/Ubuntu package.
# Created by GeniusX6 (Adhip Pandey). MIT licence.
# Usage: packaging/build-deb.sh [version]   (default 1.2.0)
set -euo pipefail

VERSION="${1:-${VERSION:-1.2.0}}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DIST="$ROOT/dist"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
PKG="$STAGE/gx6-turbo_${VERSION}_all"

mkdir -p "$PKG/DEBIAN" \
         "$PKG/usr/bin" \
         "$PKG/usr/share/gx6-turbo" \
         "$PKG/usr/share/doc/gx6-turbo" \
         "$PKG/usr/share/man/man1" \
         "$PKG/usr/share/applications" \
         "$DIST"
for size in 48 72 96 128 192 256 512; do
  mkdir -p "$PKG/usr/share/icons/hicolor/${size}x${size}/apps"
done

cat > "$PKG/DEBIAN/control" <<EOF
Package: gx6-turbo
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: GeniusX6 (Adhip Pandey)
Depends: python3 (>= 3.10)
Homepage: https://github.com/Geniusx6techtips/gx6-turbo
Description: Run a bigger LLM on the GPU you already own
 GX6 Turbo profiles your GPU and RAM, picks the biggest model your
 machine can run well, and prints the exact llama.cpp / Ollama commands
 to run it: MoE expert offloading (RAM as warehouse, VRAM as hot
 cache), speculative decoding, and smart routing. Standard-library
 Python only, no third-party dependencies.
 .
 Created by GeniusX6 (Adhip Pandey).
EOF

# Payload: the tool itself.
install -m 0644 "$ROOT/gx6_turbo.py" "$PKG/usr/share/gx6-turbo/gx6_turbo.py"

# Launcher on PATH.
cat > "$PKG/usr/bin/gx6-turbo" <<'EOF'
#!/bin/sh
exec python3 /usr/share/gx6-turbo/gx6_turbo.py "$@"
EOF
chmod 0755 "$PKG/usr/bin/gx6-turbo"

# Desktop icon (new GX6 family icon, assets/icons/) + launcher entry.
for size in 48 72 96 128 192 256 512; do
  install -m 0644 "$ROOT/assets/icons/icon-${size}.png" \
    "$PKG/usr/share/icons/hicolor/${size}x${size}/apps/gx6-turbo.png"
done
cat > "$PKG/usr/share/applications/gx6-turbo.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=GX6 Turbo
Comment=Run a bigger LLM on the GPU you already own
Exec=gx6-turbo explain
Icon=gx6-turbo
Terminal=true
Categories=Utility;Development;
EOF
chmod 0644 "$PKG/usr/share/applications/gx6-turbo.desktop"

# Docs.
install -m 0644 "$ROOT/README.md"    "$PKG/usr/share/doc/gx6-turbo/README.md"
install -m 0644 "$ROOT/CHANGELOG.md" "$PKG/usr/share/doc/gx6-turbo/CHANGELOG.md"
install -m 0644 "$ROOT/LICENSE"      "$PKG/usr/share/doc/gx6-turbo/copyright"

# Man page.
cat > "$STAGE/gx6-turbo.1" <<EOF
.TH GX6-TURBO 1 "2026" "GX6 Turbo ${VERSION}" "User Commands"
.SH NAME
gx6-turbo \\- run a bigger LLM on the GPU you already own
.SH SYNOPSIS
.B gx6-turbo
.I command
[options]
.SH DESCRIPTION
GX6 Turbo profiles your GPU and RAM, picks the biggest model your machine
can run well, and prints the exact llama.cpp / Ollama commands to run it:
MoE expert offloading, speculative decoding, and smart routing.
Created by GeniusX6 (Adhip Pandey).
.SH COMMANDS
.TP
.B explain
Simple-English explanation of the speed physics.
.TP
.B profile
Show GPUs, VRAM, RAM, CPU and the bandwidth budget.
.TP
.B plan --model NAME
Pick a strategy and print exact run commands.
.TP
.B route, experts, bench
Request routing, expert-cache simulation, endpoint benchmarking.
.TP
.B check-update [--download]
Check GitHub Releases for a newer version; optionally download the
installer (never run automatically).
.TP
.B changelog, version
Show the changelog / version.
.SH SEE ALSO
https://github.com/Geniusx6techtips/gx6-turbo
EOF
gzip -9 -n -c "$STAGE/gx6-turbo.1" > "$PKG/usr/share/man/man1/gx6-turbo.1.gz"
chmod 0644 "$PKG/usr/share/man/man1/gx6-turbo.1.gz"

# dpkg-deb requires sane directory permissions regardless of umask.
find "$PKG" -type d -exec chmod 0755 {} +

# Reproducible-ish build: fixed ownership, no timestamps from the clock in gzip.
dpkg-deb --root-owner-group --build "$PKG" "$DIST/gx6-turbo_${VERSION}_all.deb"
echo "Built: $DIST/gx6-turbo_${VERSION}_all.deb"
dpkg-deb --info "$DIST/gx6-turbo_${VERSION}_all.deb"
