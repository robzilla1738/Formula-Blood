#!/bin/sh
# Compiles Formula Blood to WebAssembly and gathers the page.
set -e
cd "$(dirname "$0")"
. ./env.sh
mkdir -p dist/audio
blood build formula --emit cdylib --target wasm32-unknown-unknown -o dist/formula.wasm
cp web/* dist/
# Only the recordings this game plays. The names keep their places so clip numbers stay the same.
python3 - <<'PY'
import json, shutil
src = '../game/audio/out/'
d = json.load(open(src + 'index.json'))
use = ('city sea rain road wind nitro scrape squeal wetslide hit_ crash_ metal_ pop_ shift_ whoosh_ thunder_ move ok count go lap win lose ignite').split()
d['clips'] = [n if any(n == u or u.endswith('_') and n.startswith(u) for u in use) else None for n in d['clips']]
json.dump(d, open('dist/audio/index.json', 'w'))
for n in [c for c in d['clips'] if c] + ['music_' + m for m in d['music']]:
    shutil.copy(src + n + '.mp3', 'dist/audio/')
PY
ls -la dist | head -20
