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
# Names carry a fingerprint of the build, so browsers keep files for good and never mix two versions.
v=$(cat release/formula.wasm web/*.js web/index.html dist/audio/index.json dist/audio/clips.bin | cksum | cut -d' ' -f1)
# The page carries its own scripts: once it has arrived, the game itself is the only other file it needs to start.
rm dist/*.js
sed -e "s/{v}/$v/g" -e '/^{mixer.js}$/{r web/mixer.js
d
}' -e '/^{host.js}$/{r web/host.js
d
}' web/index.html > dist/index.html
