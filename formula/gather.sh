#!/bin/sh
# Puts the compiled game, its page and its recordings together in dist/. Vercel runs this; it needs no compiler.
set -e
cd "$(dirname "$0")"
rm -rf dist
mkdir -p dist/audio
cp release/formula.wasm web/* dist/
cp audio/out/* dist/audio/
