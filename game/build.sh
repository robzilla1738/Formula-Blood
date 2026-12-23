#!/bin/sh
# Builds dist/, a plain static site: index.html, host.js, mixer.js, vermilion.wasm and audio/.
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p dist/audio
blood build vermilion --emit cdylib --target wasm32-unknown-unknown -o dist/vermilion.wasm "$@"
cp web/index.html web/host.js web/mixer.js dist/
cp audio/out/* dist/audio/
rm -f dist/vermilion.html
ls -l dist/vermilion.wasm
