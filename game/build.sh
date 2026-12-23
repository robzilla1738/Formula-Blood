#!/bin/sh
# Builds dist/: index.html, host.js, vermilion.wasm, and vermilion.html (everything in one file).
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p dist
blood build vermilion --emit cdylib --target wasm32-unknown-unknown -o dist/vermilion.wasm "$@"
cp web/index.html web/host.js dist/
ls -l dist/vermilion.wasm
