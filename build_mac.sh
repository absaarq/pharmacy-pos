#!/bin/bash
# build_mac.sh
# Builds a standalone Mac application (PharmacyPOS.app) that runs
# without needing Python installed on the machine that opens it.
#
# HOW TO USE (run on your Mac, inside your activated venv, from the
# project folder that contains main.py):
#
#   chmod +x build_mac.sh
#   ./build_mac.sh
#
# When it finishes, find the app at: dist/PharmacyPOS.app
# Double-click it to test, or drag it to /Applications to install it.

set -e  # stop immediately if any command fails

echo "Installing PyInstaller..."
pip install pyinstaller

echo "Building PharmacyPOS.app ..."
pyinstaller \
  --name "PharmacyPOS" \
  --windowed \
  --onedir \
  --clean \
  --noconfirm \
  main.py

echo ""
echo "=================================================="
echo "  Build complete!"
echo "  App location: dist/PharmacyPOS.app"
echo "=================================================="
echo ""
echo "NOTE: pharmacy.db is created fresh next to wherever"
echo "the app is run from the first time it launches."
