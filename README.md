# FORMULA BLOOD

A grand prix game written in [Blood](https://blood-lang.org). Play it at **https://formula-blood.vercel.app**

Twenty cars, ten teams and five circuits whose outlines spell B, L, O, O, D:

| | Circuit | Setting |
|---|---|---|
| **B** | Bastion | Harbour town, round the houses |
| **L** | Lionheart | Autumn parkland under a castle |
| **O** | Obsidian Bay | Wet city, midnight, neon |
| **O** | Oldwood | Mountain forest in the rain |
| **D** | Dominion | Red desert at dusk |

Single races, a five-round championship and time trials, with tyre wear, pit stops, slipstream, energy boost,
damage and changing grip. Runs in any browser with WebGL2, on desktop and phone.

## Controls

| | Keyboard | Gamepad | Touch |
|---|---|---|---|
| Steer | A D or left/right | Left stick | The wheel, bottom left: touch near it and slide |
| Throttle / brake | W S or up/down | Triggers | Automatic / BRAKE |
| Boost | Left Shift | A | BOOST |
| Camera / pause | C / Esc | | Buttons, top right |

Full help is on at first. It finds the grip while your steering chooses the line, and holding the racing line is what
makes you quick. Turn it down in the garage for braking help only, or none.

## What is Blood

Everything that makes the game: tyre, aerodynamic and engine physics, rival drivers, race rules, every car, person,
circuit, tree and building (all generated from code, there are no model or image files), the renderer and its shaders,
films, interface, typeface, and the sound mixer with its synthesised engines. That is `src/`, about 14,000 lines.

A browser only starts WebAssembly from JavaScript, and only lets JavaScript reach the GPU, speakers and touch screen, so
`web/` holds a small loader that does just that: it passes input in, replays the GPU commands Blood writes, and hands
Blood's samples to the speakers. It makes no decisions about the game.

## Build

Needs Blood 0.0.19 and LLVM 19 or newer.

    ./build.sh      # compiles src/ to release/formula.wasm, then runs gather.sh
    ./gather.sh     # puts release/, web/ and audio/ together in dist/, ready to serve

Vercel runs `gather.sh` on each push, using the compiled `release/formula.wasm` in the repository.

Voices, effects and music were recorded with ElevenLabs and live in `audio/out/`.

## License

[MIT](LICENSE)
