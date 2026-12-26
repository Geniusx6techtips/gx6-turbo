#!/usr/bin/env bash
# GX6 Turbo installer — user-space only, no sudo, deletes nothing.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="${HOME}/.local/share/gx6/turbo"
BIN="${HOME}/.local/bin"
mkdir -p "$DEST" "$BIN"
cp "$SRC/gx6_turbo.py" "$SRC/README.md" "$DEST/"
cat > "$BIN/gx6-turbo" <<EOF
#!/usr/bin/env bash
exec python3 "$DEST/gx6_turbo.py" "\$@"
EOF
chmod +x "$BIN/gx6-turbo"
echo "GX6 Turbo installed: $BIN/gx6-turbo"
echo "Try: gx6-turbo explain"
echo "     gx6-turbo plan --model qwen3:30b-a3b"
case ":$PATH:" in
  *":$BIN:"*) ;;
  *) echo "Note: add $BIN to your PATH if gx6-turbo is not found." ;;
esac
