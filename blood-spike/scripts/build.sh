#!/bin/sh
# Check, test and build the Blood WASM module, then run the Node integration tests.
set -eu
cd "$(dirname "$0")/.."
ROOT="$PWD"
BLOOD="$ROOT/.tools/blood/bin/blood"
if [ ! -x "$BLOOD" ]; then
  echo "Blood 0.0.23 is not installed at $BLOOD" >&2
  echo "Install it with: sh tools/install-blood.sh --version 0.0.23 --root .tools/blood" >&2
  exit 1
fi
export PATH="$ROOT/.tools/blood/bin:$PATH"
cd engine
blood check
blood test
mkdir -p ../web/wasm
blood build spike.root --emit cdylib --target wasm32-unknown-unknown -o ../web/wasm/spike.wasm
cd ..
node --test tests/engine.test.mjs tests/input.test.mjs tests/render.test.mjs tests/feedback.test.mjs tests/contracts.test.mjs tests/profile.test.mjs tests/vitals.test.mjs tests/killers.test.mjs tests/bosses.test.mjs
echo "build and tests ok: web/wasm/spike.wasm ($(wc -c < web/wasm/spike.wasm) bytes)"
