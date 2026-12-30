#!/usr/bin/env bash
# Boost GX6 1.3.0 installer (formerly GX6 Turbo — same app, new name;
# command gx6-turbo and install paths unchanged) — user-space only,
# no sudo, deletes nothing.
# Created by GeniusX6 (Adhip Pandey).
#
# Works both ways:
#   bash install.sh                      (from a cloned repo)
#   curl -fsSL https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main/install.sh | bash
# Safe to re-run: it just refreshes the same two files and the launcher.
set -euo pipefail

VERSION="1.3.0"
RAW="https://raw.githubusercontent.com/Geniusx6techtips/gx6-turbo/main"
DEST="${HOME}/.local/share/gx6/turbo"
BIN="${HOME}/.local/bin"
mkdir -p "$DEST" "$BIN"

# Local files next to this script? Use them. Piped via curl? Download.
SRC=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

fetch() { # fetch <name> <dest>
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$RAW/$1" -o "$2"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO "$2" "$RAW/$1"
  else
    echo "Need curl or wget to download $1." >&2
    exit 1
  fi
}

for f in gx6_turbo.py README.md CHANGELOG.md; do
  if [ -n "$SRC" ] && [ -f "$SRC/$f" ]; then
    cp "$SRC/$f" "$DEST/$f"
  else
    echo "Downloading $f ..."
    fetch "$f" "$DEST/$f"
  fi
done

cat > "$BIN/gx6-turbo" <<EOF
#!/usr/bin/env bash
exec python3 "$DEST/gx6_turbo.py" "\$@"
EOF
chmod +x "$BIN/gx6-turbo"
echo "Boost GX6 $VERSION installed (formerly GX6 Turbo; command unchanged): $BIN/gx6-turbo"
echo "Try: gx6-turbo gui        (desktop window)"
echo "     gx6-turbo explain"
echo "     gx6-turbo about"
echo "     gx6-turbo check-update"
echo "     gx6-turbo plan --model qwen3:30b-a3b"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "Note: add $BIN to your PATH if gx6-turbo is not found." ;;
esac
