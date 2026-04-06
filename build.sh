#!/usr/bin/env bash
set -euo pipefail

echo "==> Building frontend"
cd "$(dirname "$0")"
npm run build

echo "==> Syncing Python dependencies"
uv sync

echo "==> Preparing sidecar source bundle"
rm -rf sidecar-bundle
mkdir sidecar-bundle
cp sidecar/*.py sidecar-bundle/

echo "==> Building Tauri app"
source ~/.cargo/env
cargo tauri build

echo ""
echo "Done! Output:"
ls src-tauri/target/release/bundle/dmg/ 2>/dev/null || \
  ls src-tauri/target/release/bundle/macos/ 2>/dev/null || \
  echo "Check src-tauri/target/release/bundle/"
