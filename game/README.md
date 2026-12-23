# VERMILION

A night street racer written in [Blood](https://blood-lang.org). Eight events through the rain-soaked city of
Port Vermilion, ten vehicles including a superbike, police, weather and a full day of light. Runs in any
browser with WebGL2, on desktop and phone.

Blood does the work: the city and every vehicle are generated from code, and physics, rivals, police, camera, the
renderer (its command stream and all GLSL), the interface, and the sound mixer live in `src/`. `web/host.js` only
passes input in, replays GPU commands, and hands samples to the speakers.

## Play

| | Keyboard | Gamepad | Touch |
|---|---|---|---|
| Steer | A D or left/right | Left stick | Drag on the left half |
| Throttle / brake | W S or up/down | Triggers | Automatic / BRAKE |
| Drift | Space | B or RB | DRIFT |
| Nitrous | Left Shift | A | NOS |
| Look back / change view / reset to road | R / C / T | | |
| Pause | Esc | | Pause button |

## Build

Needs Blood 0.0.19 and LLVM 20 (`env.sh` sets the paths).

    ./build.sh
    cd dist && python3 -m http.server

## Sound

Every recording comes from ElevenLabs. `audio/generate.py` holds the prompts, `audio/master.py` picks, cleans and
levels the takes into `audio/out/` and writes `src/clips.blood`. Engines are rev sweeps flattened to a constant
pitch, then rebuilt in 30 ms grains at the exact revs by `src/audio.blood`, which also does distance, Doppler, the
tunnel, the police radio and the limiter.
