#!/bin/sh
# Compiles Formula Blood to WebAssembly and gathers the page.
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p dist/audio
blood build formula --emit cdylib --target wasm32-unknown-unknown -o dist/formula.wasm
cp web/* dist/
cp ../game/audio/out/* dist/audio/ 2>/dev/null || true
ls -la dist | head -20
