#!/usr/bin/env sh
# Installs claude-retro-kit without the plugin system (macOS / Linux / Git Bash).
#   From a clone:  ./install.sh [--dry-run | --uninstall [--purge]]
#   One line:      curl -fsSL https://raw.githubusercontent.com/wjrosa/claude-retro-kit/main/install.sh | sh
set -eu
REPO="https://github.com/wjrosa/claude-retro-kit/archive/refs/heads/main.tar.gz"

PY=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' 2>/dev/null; then
    PY="$c"; break
  fi
done
[ -n "$PY" ] || { echo "Python 3.8+ not found. Install it and run this again." >&2; exit 1; }

HERE=$(cd "$(dirname "$0")" 2>/dev/null && pwd || echo "")
INSTALLER="$HERE/plugin/scripts/install.py"
if [ ! -f "$INSTALLER" ]; then
  TMP=$(mktemp -d)
  trap 'rm -rf "$TMP"' EXIT
  curl -fsSL "$REPO" | tar -xz -C "$TMP"
  INSTALLER=$(find "$TMP" -path '*plugin/scripts/install.py' | head -n 1)
fi
"$PY" "$INSTALLER" "$@"
