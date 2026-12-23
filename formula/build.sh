#!/bin/sh
# Compiles Formula Blood to WebAssembly and gathers the page.
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p dist/audio
blood build formula --emit cdylib --target wasm32-unknown-unknown -o dist/formula.wasm
cp web/* dist/
# Its own recordings and the ones it shares with the first game.
python3 - <<'PY'
import json, os, shutil
own, game = 'audio/out/', '../game/audio/out/'
d = json.load(open(own + 'index.json'))
want = {n + '.mp3' for n in d['clips']} | {'music_' + m + '.mp3' for m in d['music']}
for f in os.listdir('dist/audio'):
    if f not in want: os.remove('dist/audio/' + f)
for n in want: shutil.copy((game if n[:-4] in d['shared'] else own) + n, 'dist/audio/')
json.dump({k: d[k] for k in ('clips', 'music')}, open('dist/audio/index.json', 'w'))
PY
ls -la dist | head -20
