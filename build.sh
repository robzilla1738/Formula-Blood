#!/bin/sh
# Compiles Formula Blood to WebAssembly, then gathers the page into dist/.
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p release
blood build formula --emit cdylib --target wasm32-unknown-unknown -o release/formula.wasm
rm -f release/formula.html
sh gather.sh
