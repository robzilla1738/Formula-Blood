#!/bin/sh
# Puts the compiled game, its page and its recordings together in dist/. Vercel runs this; it needs no compiler.
set -e
cd "$(dirname "$0")"
rm -rf dist
mkdir -p dist/audio
cp release/formula.wasm web/* dist/
cp audio/out/music_*.mp3 dist/audio/
# One request instead of a hundred and twenty: every clip end to end, in the order Blood numbers them.
sizes=
for name in $(tr -d ' "\n' < audio/out/index.json | sed 's/.*clips:\[\([^]]*\)\].*/\1/' | tr ',' ' '); do
  cat "audio/out/$name.mp3" >> dist/audio/clips.bin
  sizes="$sizes,$(wc -c < "audio/out/$name.mp3" | tr -d ' ')"
done
sed "s/}[[:space:]]*\$/, \"sizes\": [${sizes#,}]}/" audio/out/index.json > dist/audio/index.json
