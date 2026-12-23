"""Masters Formula Blood's own ElevenLabs takes, adds the shared ones it uses, and writes src/clips.blood.

Usage: python3 master.py RAW_DIR [--music]     (needs numpy, scipy and ffmpeg; --music remakes finished scores)
RAW_DIR holds generate.py's takes: effects and music 48 kHz 16-bit stereo, speech 44.1 kHz mono.
"""
import json, os, re, subprocess, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt, sosfiltfilt

SR, HERE = 48000, os.path.dirname(os.path.abspath(__file__))
OUT, RAW, GAME = os.path.join(HERE, 'out'), sys.argv[1], os.path.join(HERE, '../../game')
PAD = 4800  # loops carry 0.1 s of themselves on either side, so any decoder delay stays seamless

SHARED = 'city sea rain road wind nitro scrape squeal wetslide hit_ crash_ metal_ pop_ shift_ whoosh_ thunder_ lap'.split()
LOOPS = [  # name, take, start, end (s), low cut, level (dB rms), how far to even out swells
    ('gravel', 'gravel_2', 0, 6, 90, -19, .6), ('kerb', 'kerb_2', 0, 4, 45, -18, .5), ('crowd', 'crowd_0', 0, 14, 90, -23, .4), ('harbour', 'harbour_1', 0, 14, 60, -25, .3),
    ('park', 'park_0', 0, 14, 70, -25, .4), ('desert', 'desert_1', 0, 14, 40, -24, .3), ('forest', 'forest_0', 0, 14, 50, -24, .5), ('heli', 'heli_1', 0, 8, 45, -22, .3)]
SHOTS = [  # name, takes, length (s), low cut, peak (dB), tail fade (s), drive (dB of gentle compression)
    ('gun', ['gun_0', 'gun_1', 'gun_2', 'gun_3'], .56, 90, -3, .16, 3), ('jack', ['jack_0', 'jack_1'], .75, 32, -2, .25, 3), ('tyre', ['tyre_1', 'tyre_2'], .60, 40, -3, .25, 2),
    ('carbon', ['carbon_0', 'carbon_1', 'carbon_2', 'carbon_3'], 1.25, 60, -2, .4, 3), ('flap', ['flap_0'], .50, 120, -6, .2, 0), ('roar', ['roar_1', 'roar_2', 'roar_3'], 6.4, 90, -3, 2.2, 4),
    ('horn', ['horn_0', 'horn_1'], 2.2, 180, -6, .6, 2), ('pour', ['pour_0', 'pour_2'], 2.0, 70, -3, .5, 14), ('confetti', ['confetti_0', 'confetti_1'], 2.6, 40, -3, .8, 4),
    ('impact', ['impact_0', 'impact_2'], 3.3, 24, -1.5, 1.2, 4), ('rise', ['rise_1'], 2.9, 28, -4, .06, 5), ('sweep', ['sweep_0', 'sweep_3'], 1.1, 28, -5, .35, 2),
    ('beep', ['beep_1'], .62, 40, -3, .2, 2), ('drop', ['drop_0'], 1.2, 50, -6, .5, 8), ('tick', ['tick_0', 'tick_1'], .20, 500, -12, .08, 0), ('press', ['press_0'], .5, 40, -5, .2, 3),
    ('heart', ['heart_0'], 1.0, 24, -3, .35, 3), ('fire', ['fire_3', 'fire_1'], 3.9, 40, -4, .9, 4), ('blip', ['blip_0', 'blip_3'], 1.9, 60, -5, .7, 3), ('pass', ['pass_4', 'pass_3'], 3.4, 60, -3, .8, 3)]
WHOLE = ('rise', 'sweep', 'fire', 'blip', 'pass', 'roar', 'horn')  # these keep their own approach
SAYS = {'e': 'ready go last record fast box stay out wing worn flap lead up_a up_b up_c down_a down_b close near full wet hit off win podium points none title'.split(),
        'c': 'start_a start_b lead pass crash last win podium fast'.split(), 'n': 'open_0 open_1 open_2 open_3 open_4 title champion'.split()}
SECOND = {'e_go', 'e_last', 'e_stay', 'c_start_b', 'c_crash', 'n_title'}  # where the second reading is the better one
MUSIC = [('title', 0), ('bastion', 1), ('lionheart', 1), ('obsidian', 1), ('oldwood', 0), ('dominion', 1), ('podium', 0)]


def load(take): return np.frombuffer(open(f'{RAW}/{take}.pcm', 'rb').read(), '<i2')
def pair(take):
    s = load(take)
    return s[:len(s) // 2 * 2].reshape(-1, 2).astype(np.float64) / 32768
def mono(take):
    # Fold to the side of phase that keeps the most energy, so wide takes do not hollow out.
    s = pair(take)
    m, l = s.mean(1), s[:, 0]
    return m if np.std(m) > .72 * np.std(l) else l
def band(x, lo, hi, n=2): return sosfiltfilt(butter(n, [lo, hi], 'bp', fs=SR, output='sos'), x)
def cut(x, hz): return sosfiltfilt(butter(2, hz, 'hp', fs=SR, output='sos'), x)
def rms(x): return np.sqrt((x ** 2).mean()) + 1e-9
def level(x, db): return x * 10 ** (db / 20) / rms(x)
def soft(x, ceil=.95):
    k, a = .5, np.abs(x)
    return np.where(a <= k, x, np.sign(x) * (k + (ceil - k) * np.tanh((a - k) / (ceil - k))))
def follow(x, up, down):
    """Envelope with separate attack and release, taken every 32 samples."""
    q = np.abs(x[:len(x) // 32 * 32]).reshape(-1, 32).max(1)
    a, b, e, o = np.exp(-32 / SR / up), np.exp(-32 / SR / down), 0., np.zeros(len(q))
    for i, v in enumerate(q):
        e = v + (e - v) * (a if v > e else b)
        o[i] = e
    return np.interp(np.arange(len(x)), np.arange(len(q)) * 32 + 16, o)
def squeeze(x, amount, up=.004, down=.12):
    """Compression that lifts what is quiet by at most `amount` dB."""
    e = follow(x, up, down) / (np.abs(x).max() + 1e-9)
    return x * np.minimum((e + 1e-4) ** -.5, 10 ** (amount / 20))
def seamless(x, fade):
    k = np.linspace(0, np.pi / 2, fade)
    y = x[:-fade].copy()
    y[:fade] = y[:fade] * np.sin(k) + x[-fade:] * np.cos(k)
    return y
def write(name, x, q=2):
    p = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-codec:a', 'libmp3lame', '-q:a', str(q), f'{OUT}/{name}.mp3'], input=soft(x).astype(np.float32).tobytes(), capture_output=True)
    assert p.returncode == 0, p.stderr
    return len(x)


def loop(l):
    name, take, a, b, hz, db, even = l
    x = cut(mono(take), hz)[int(a * SR):int(b * SR)]
    env = np.sqrt(np.convolve(x ** 2, np.ones(24001) / 24001, 'same')) + 1e-5
    y = level(seamless(x / env ** even, SR), db)
    write(name, np.concatenate([y[-PAD:], y, y[:PAD]]))
    return name, len(y), len(y)


def shot(a):
    name, take, dur, hz, db, tail, drive, base = a
    x = cut(mono(take), hz)
    if base not in WHOLE:
        on = int(np.argmax(np.abs(x) > .10 * np.abs(x).max()))
        x = x[max(0, on - 96):]
    x = x[:int(dur * SR)].copy()
    if drive: x = squeeze(x, drive)
    n = min(int(tail * SR), len(x) - 100)
    x[:48] *= np.linspace(0, 1, 48)
    x[-n:] *= np.linspace(1, 0, n) ** 1.6
    return name, write(name, x * 10 ** (db / 20) / np.abs(x).max()), 0


def speech(a):
    who, what = a
    x = load(f'v_{who}_{what}_{1 if f"{who}_{what}" in SECOND else 0}').astype(np.float64) / 32768
    x = resample_poly(x, 160, 147)
    e = np.convolve(np.abs(x), np.ones(960) / 960, 'same')
    k = np.flatnonzero(e > .03 * e.max())
    x = x[max(0, k[0] - 1900):k[-1] + 4300]
    r = np.random.default_rng(len(x))
    if who == 'e':
        # Team radio: a narrow band, hard levelling, a little carrier hiss, a click as the key goes down and up.
        y = squeeze(band(x, 330, 3300, 3), 16, .002, .08)
        y = np.tanh(y / np.abs(y).max() * 2.6)
        y += band(r.standard_normal(len(y)), 900, 3000) * .016
        key = cut(mono('squelch_2'), 300)
        key = band(key[int(np.argmax(np.abs(key) > .1 * np.abs(key).max())):][:int(.11 * SR)], 400, 3800) if len(key) else key
        key = key / np.abs(key).max() * np.linspace(1, 0, len(key)) ** .7
        y = np.concatenate([key * .30, y, key[: len(key) * 2 // 3] * .24])
        y = level(y, -17)
    else:
        y = squeeze(cut(x, 70), 11 if who == 'c' else 8, .004, .16)
        y = y + .30 * band(y, 2200, 6500) + (.18 if who == 'n' else .05) * band(y, 90, 240)
        n = int((1.5 if who == 'n' else .7) * SR)
        t = np.arange(n) / SR
        hall = band(r.standard_normal(n), 220, 4200) * np.exp(-t * (4.2 if who == 'n' else 8.5))
        hall[: int(.022 * SR)] = 0
        wet = fftconvolve(np.concatenate([y, np.zeros(n)]), hall / np.sqrt((hall ** 2).sum()))[:len(y) + n]
        y = np.concatenate([y, np.zeros(n)]) + wet * (.16 if who == 'n' else .10)
        y[-n // 2:] *= np.linspace(1, 0, n // 2) ** 1.4
        y = y * 10 ** (-17 / 20) / rms(y[:len(y) - n])
    y[:96] *= np.linspace(0, 1, 96)
    y[-480:] *= np.linspace(1, 0, 480)
    return f'{who}_{what}', write(f'{who}_{what}', y, 4), 0


def music(m):
    name, take = m
    if os.path.exists(f'{OUT}/music_{name}.mp3') and '--music' not in sys.argv: return
    x = pair(f'm_{name}_{take}')
    e = np.convolve(np.abs(x).mean(1)[::100], np.ones(48) / 48, 'same')
    k = np.flatnonzero(e > .01 * e.max())
    x = x[max(0, k[0] * 100 - 480):k[-1] * 100 + 4800].astype(np.float32)
    x[:480] *= np.linspace(0, 1, 480, dtype=np.float32)[:, None]
    p = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=12,aresample=48000', '-codec:a', 'libmp3lame', '-b:a', '192k', f'{OUT}/music_{name}.mp3'], input=x.tobytes(), capture_output=True)
    assert p.returncode == 0, p.stderr


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    old = json.load(open(f'{GAME}/audio/out/index.json'))['clips']
    text = open(f'{GAME}/src/clips.blood').read()
    was = {int(a): int(b) for a, b in re.findall(r'^\s+(\d+) => (\d+)\.0$', text, re.M)}
    def seconds(n): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f'{GAME}/audio/out/{n}.mp3'], capture_output=True, text=True).stdout)
    clips = [(n, int(seconds(n) * SR), was.get(i, 0)) for i, n in enumerate(old) if any(n == u or u.endswith('_') and n.startswith(u) for u in SHARED)]
    shared = [c[0] for c in clips]
    with ProcessPoolExecutor(4) as x:
        t = x.map(music, MUSIC)
        clips += x.map(loop, LOOPS)
        clips += x.map(shot, [(f'{n}_{k}' if len(ts) > 1 else n, take, d, hz, db, tl, dr, n) for n, ts, d, hz, db, tl, dr in SHOTS for k, take in enumerate(ts)])
        clips += x.map(speech, [(w, s) for w, ss in SAYS.items() for s in ss])
        list(t)
    names = [c[0] for c in clips]
    json.dump({'clips': names, 'music': [m[0] for m in MUSIC], 'shared': shared}, open(f'{OUT}/index.json', 'w'))
    w = ['/// Generated by audio/master.py: which clip is which, how long each lasts and where loops close.', 'namespace formula', '', f'pub const N_CLIPS: u64 = {len(names)}']
    w += [f'pub const CL_{n.upper()}: u32 = {i}' for i, n in enumerate(names)] + [f'pub const MU_{m[0].upper()}: u32 = {i + 1}' for i, m in enumerate(MUSIC)]
    w += ['', '/// Loop length in samples at 48 kHz, or 0 for a one-shot.', 'pub fn clip_loop(k: u32) -> f32 {', '    match k {'] + [f'        {i} => {lp}.0' for i, (n, ln, lp) in enumerate(clips) if lp] + ['        _ => 0.0', '    }', '}', '']
    w += ['/// Seconds a line of speech takes.', 'pub fn clip_time(k: u32) -> f32 {', '    match k {'] + [f'        {i} => {ln / SR:.2f}' for i, (n, ln, lp) in enumerate(clips) if n[:2] in ('e_', 'c_', 'n_')] + ['        _ => 1.0', '    }', '}', '']
    open(os.path.join(HERE, '..', 'src', 'clips.blood'), 'w').write('\n'.join(w))
    print(len(names), 'clips')
