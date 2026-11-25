#!/usr/bin/env bash
# KPOPS Omarchy plugin - installer
# Adds "Paediatric Priority Score" to the Omarchy app launcher (Super + Space).
# The page opens in its own window (Chromium app mode).
#
#   bash install_plugin.sh              install (or update) the launcher entry
#   bash install_plugin.sh --uninstall  remove it again
#
# Student project, Digital Health - not for clinical use.

set -euo pipefail

DESKTOP_FILE="$HOME/.local/share/applications/kpops.desktop"

if [[ "${1:-}" == "--uninstall" ]]; then
  rm -f "$DESKTOP_FILE"
  echo "Removed KPOPS from the launcher."
  exit 0
fi

# The project folder = the folder this script is in (works wherever it was downloaded to)
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PAGE="$PROJECT_DIR/ui/index.html"

if [[ ! -f "$PAGE" ]]; then
  echo "Error: $PAGE not found. Run this script from inside the KPOPS project folder." >&2
  exit 1
fi

# Make sure the page has its data (created by the inference layer)
if [[ ! -f "$PROJECT_DIR/ui/kpops_data.js" ]]; then
  echo "Creating the data for the page (python cli.py export) ..."
  (cd "$PROJECT_DIR" && python cli.py export)
fi

# Turn the folder path into a file:// address (spaces -> %20 etc.)
URL="file://$(python -c 'import sys, urllib.parse; print(urllib.parse.quote(sys.argv[1]))' "$PAGE")"

# In a .desktop file a literal % must be written as %%
EXEC_URL="${URL//%/%%}"

if command -v chromium >/dev/null 2>&1; then
  EXEC="chromium --app=\"$EXEC_URL\""
else
  echo "Note: chromium not found - the page will open in your default browser instead."
  EXEC="xdg-open \"$EXEC_URL\""
fi

mkdir -p "$(dirname "$DESKTOP_FILE")"
cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Name=Paediatric Priority Score
Comment=Paediatric Observation Priority Score - student project, not for clinical use
Exec=$EXEC
Icon=applications-science
Terminal=false
Type=Application
Categories=Education;
EOF

echo "Installed. Press Super + Space and type Priority."
echo "Launcher entry: $DESKTOP_FILE"
echo "Opens: $URL"
