"""Masters the raw ElevenLabs takes into the clips the game mixes, and writes src/clips.blood.

Usage: python3 master.py RAW_DIR      (needs numpy, scipy and ffmpeg)
RAW_DIR holds 48 kHz 16-bit stereo takes named as in generate.py; speech is 24 kHz mono.
"""
import json, os, subprocess, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from scipy.signal import butter, sosfiltfilt, sosfilt

SR, HERE = 48000, os.path.dirname(os.path.abspath(__file__))
OUT, RAW = os.path.join(HERE, 'out'), sys.argv[1]
PAD = 4800  # loops carry 0.1 s of themselves on either side, so any decoder delay stays seamless

ENGINES = [  # rise take, fall take, idle take, clip name; a sweep is found automatically inside its take
    ('i4', 'i4_15', 'i4_12'), ('v8', 'v8_10', 'v8_6'), ('f6', 'f6_19', 'f6_15'), ('v10', 'v10_11', 'v10_11'),
    ('v12', 'v12_10', 'v12_10'), ('bike', 'bike_10', 'bike_5'), ('ev', 'ev_8', 'ev_8')]
LOOPS = [  # name, take, start, end (s), low cut, level (dB rms)
    ('city', 'l_city_1', 0, 14, 40, -26), ('sea', 'l_sea_0', 0, 14, 40, -26), ('rain', 'l_rain_0', 0, 10, 60, -24), ('road', 'l_road_2', 0, 6, 35, -22),
    ('wind', 'l_wind_1', 0, 8, 50, -22), ('nitro', 'l_nitro_1', 0, 4, 40, -18), ('scrape', 'l_scrape_0', 0, 4, 90, -20), ('siren', 'l_siren_0', 0, 10, 250, -20),
    ('yelp', 'l_yelp_0', 0, 6, 250, -20), ('squeal', 'l_squeal_10', 2.4, 7.0, 180, -20), ('wetslide', 'l_wetslide_0', 0, 5, 80, -22)]
SHOTS = [  # name, takes, length (s), low cut, peak (dB), tail fade (s)
    ('hit', ['o_hit_0', 'o_hit_1', 'o_hit_3', 'o_hit_4'], .9, 45, -3, .3), ('crash', ['o_crash_0', 'o_crash_1', 'o_crash_3', 'o_crash_4'], 2.3, 30, -1, .6),
    ('glass', ['o_glass_0', 'o_glass_1', 'o_glass_2'], 1.4, 200, -6, .4), ('wood', ['o_wood_0', 'o_wood_1', 'o_wood_2'], 1.2, 60, -3, .3),
    ('metal', ['o_metal_0', 'o_metal_1'], 1.7, 60, -4, .4), ('cone', ['o_cone_0', 'o_cone_1'], .8, 60, -5, .2),
    ('pop', ['o_pop_12', 'o_pop_14', 'o_pop_16', 'o_pop_19'], .55, 40, -2, .35), ('crackle', ['o_crackle_11'], 1.35, 50, -4, .25), ('bov', ['o_bov_17', 'o_bov_19'], .85, 300, -6, .5),
    ('shift', ['o_shift_0', 'o_shift_1', 'o_shift_2'], .4, 60, -5, .2), ('nitrohit', ['o_nitro_1', 'o_nitro_3'], 1.6, 35, -2, .6),
    ('whoosh', ['o_whoosh_0', 'o_whoosh_1', 'o_whoosh_2'], 1.1, 50, -4, .3), ('thunder', ['o_thunder_1', 'o_thunder_2'], 5.4, 25, -3, 1.5),
    ('move', ['o_move_1'], .3, 200, -12, .15), ('ok', ['o_ok_1'], .85, 35, -5, .4), ('deny', ['o_deny_0'], .5, 50, -9, .2), ('buy', ['o_buy_0'], 1.7, 28, -2, .6),
    ('count', ['o_count_1'], .5, 40, -5, .2), ('go', ['o_go_1'], 1.5, 30, -2, .5), ('lap', ['o_lap_0'], 1.3, 80, -8, .5), ('win', ['o_win_0'], 4.8, 30, -2, 1.2),
    ('lose', ['o_lose_1'], 3.8, 28, -3, 1.0), ('ignite', ['o_ignite_0'], 3.3, 35, -3, .9)]
RADIO = ['start', 'visual', 'tunnel', 'ram', 'lost', 'box', 'busted', 'escape']
MUSIC = [('garage', 1), ('neon', 0), ('drift', 0), ('gold', 1), ('heat', 0), ('rain', 1), ('final', 0)]


def load(take):
    return np.frombuffer(open(f'{RAW}/{take}.pcm', 'rb').read(), np.int16).reshape(-1, 2).astype(np.float64) / 32768


def mono(take):
    s = load(take)
    # Fold to the side of phase that keeps the most energy, so wide takes do not hollow out.
    m, l = s.mean(1), s[:, 0]
    return m if np.std(m) > .72 * np.std(l) else l


def cut(x, hz): return sosfiltfilt(butter(2, hz, 'hp', fs=SR, output='sos'), x)
def level(x, db): return x * 10 ** (db / 20) / (np.sqrt((x ** 2).mean()) + 1e-9)


def soft(x, ceil=.95):
    """Rounds off peaks above -6 dB instead of clipping them."""
    k, a = .5, np.abs(x)
    return np.where(a <= k, x, np.sign(x) * (k + (ceil - k) * np.tanh((a - k) / (ceil - k))))


def write(name, x):
    p = subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-codec:a', 'libmp3lame', '-q:a', '2', f'{OUT}/{name}.mp3'],
                       input=soft(x).astype(np.float32).tobytes(), capture_output=True)
    assert p.returncode == 0, p.stderr
    return len(x)


# ── engine sweeps ──
HOP, WIN, FR = 480, 4096, np.geomspace(45, 1400, 360)


def track(m):
    """Fundamental of every 10 ms, by dynamic programming over a harmonic sum."""
    w, n = np.hanning(WIN), (len(m) - WIN) // HOP
    fr = np.arange(WIN * 2 + 1) * SR / (WIN * 4)
    s = np.stack([np.interp(FR, fr, np.abs(np.fft.rfft(m[i * HOP:i * HOP + WIN] * w, WIN * 4))[:WIN * 2 + 1]) for i in range(n)])
    st, l = np.log(FR[1] / FR[0]), np.log(s + 1e-6)
    l -= np.median(l, 1, keepdims=True)
    e = np.zeros_like(l)
    for h in range(1, 7):
        k = int(round(np.log(h) / st))
        e[:, :360 - k] += np.maximum(l[:, k:], 0) / h ** .6
    c, b = e.copy(), np.zeros(e.shape, int)
    for i in range(1, n):
        best, arg = c[i - 1].copy(), np.arange(360)
        for d in list(range(-5, 0)) + list(range(1, 6)):
            q = np.full(360, -1e9)
            if d > 0: q[d:] = c[i - 1][:-d] - .25 * d
            else: q[:d] = c[i - 1][-d:] + .25 * d
            u = q > best
            best[u], arg[u] = q[u], np.arange(360)[u] - d
        c[i] += best
        b[i] = arg
    p = np.zeros(n, int)
    p[-1] = c[-1].argmax()
    for i in range(n - 1, 0, -1): p[i - 1] = b[i, p[i]]
    return FR[p]


def segment(f0, up):
    lf = np.log2(f0)
    pk = int(np.argmax(np.convolve(lf, np.ones(9) / 9, 'same')))
    if up:
        a = pk
        while a > 0 and lf[a - 1] <= lf[a] + .012: a -= 1
        while a < pk and lf[a + 1] <= lf[a] + .002: a += 1
        return a, pk
    b = pk
    while b < len(lf) - 1 and lf[b + 1] <= lf[b] + .012: b += 1
    return pk + 2, b


def flatten(take, up):
    """Resamples a rev sweep so its pitch is constant; returns audio, that pitch, and position by log2 pitch."""
    m = cut(mono(take), 30)
    f0 = track(m)
    a, b = segment(f0, up)
    t = (np.arange(a, b) * HOP + WIN / 2) / SR
    lf = np.log2(f0[a:b])
    lf = np.maximum.accumulate(lf) if up else np.minimum.accumulate(lf)
    k = np.hanning(15); k /= k.sum()
    lf = np.convolve(np.pad(lf, 7, 'edge'), k, 'valid')
    fc = float(2 ** lf.mean())
    n = np.arange(int(t[0] * SR), int(t[-1] * SR))
    for turn in range(3):
        f = 2 ** np.interp(n / SR, t, lf)
        ph = np.cumsum(f) / SR
        g = np.arange(ph[0], ph[-1], fc / SR)
        at = np.interp(g, ph, n)
        up4 = np.fft.irfft(np.fft.rfft(m[n[0]:n[-1] + 1]), 4 * len(n)) * 4
        y = np.interp((at - n[0]) * 4, np.arange(len(up4)), up4)
        # Whatever pitch error is left shows as rotation of the strongest harmonic; feed it back.
        best = max(range(1, 5), key=lambda h: np.abs((y * np.exp(-2j * np.pi * fc * h * np.arange(len(y)) / SR))[::8].reshape(-1)[:].mean()) if False else
                   np.abs(np.convolve((y * np.exp(-2j * np.pi * fc * h * np.arange(len(y)) / SR))[::16], np.ones(150) / 150, 'valid')).mean())
        z = sosfiltfilt(butter(2, min(9, fc * .1), fs=SR, output='sos'), (y * np.exp(-2j * np.pi * fc * best * np.arange(len(y)) / SR)).view(float).reshape(-1, 2), axis=0)
        err = np.gradient(np.unwrap(np.arctan2(z[:, 1], z[:, 0]))) * SR / (2 * np.pi * best)
        err = np.clip(err, -.05 * fc, .05 * fc)
        lf = lf + np.interp(t * SR, at, np.log2(1 + err / fc))
        lf = np.convolve(np.pad(lf, 4, 'edge'), np.ones(9) / 9, 'valid')
        lf = np.maximum.accumulate(lf) if up else np.minimum.accumulate(lf)
    env = np.sqrt(np.convolve(y ** 2, np.ones(4801) / 4801, 'same')) + 1e-4
    y = level(y / env ** .75, -17)
    pf = np.log2(2 ** np.interp(at / SR, t, lf))
    lo, hi = float(pf.min()), float(pf.max())
    order = pf if up else pf[::-1]
    pos = np.interp(np.linspace(lo, hi, 25), order + np.arange(len(order)) * 1e-9, np.arange(len(y)) if up else np.arange(len(y))[::-1])
    return y, fc, 2 ** lo, 2 ** hi, pos, float(np.std(err) / fc * 1200 * 1.44)


def engine(e):
    name, rise, fall = e
    r = []
    for tag, take, up in (('on', rise, True), ('off', fall, False)):
        y, fc, lo, hi, pos, wob = flatten('s_' + take, up)
        write(f'{name}_{tag}', np.concatenate([np.zeros(480), y, np.zeros(480)]))
        r.append((f'{name}_{tag}', len(y) + 960, fc, lo, hi, list(pos + 480), wob))
    return r


def seamless(x, fade):
    """Folds the tail of a clip under its head with equal power."""
    k = np.linspace(0, np.pi / 2, fade)
    y = x[:-fade].copy()
    y[:fade] = y[:fade] * np.sin(k) + x[-fade:] * np.cos(k)
    return y


def loop(l):
    name, take, a, b, hz, db = l
    x = cut(mono(take), hz)[int(a * SR):int(b * SR)]
    if name == 'squeal':
        env = np.sqrt(np.convolve(x ** 2, np.ones(9601) / 9601, 'same')) + 1e-3
        x = x / env
    y = level(seamless(x, SR // 2 if len(x) > 3 * SR else SR // 4), db)
    write(name, np.concatenate([y[-PAD:], y, y[:PAD]]))
    return name, len(y)


def idle(name):
    """The steadiest idle take of an engine."""
    best = None
    for k in range(6):
        p = f'e_{name}_idle_{k}'
        if not os.path.exists(f'{RAW}/{p}.pcm'): continue
        m = cut(mono(p), 35)
        r = 20 * np.log10([np.sqrt((q ** 2).mean()) + 1e-9 for q in np.array_split(m, 40)])
        s = np.std(r) + (4 if r.mean() < -30 else 0)
        if best is None or s < best[0]: best = (s, m)
    m = best[1]
    y = level(seamless(m, SR // 2), -21)
    write(f'{name}_idle', np.concatenate([y[-PAD:], y, y[:PAD]]))
    return f'{name}_idle', len(y)


def shot(a):
    name, take, dur, hz, db, tail = a
    x = cut(mono(take), hz)
    on = int(np.argmax(np.abs(x) > .10 * np.abs(x).max()))
    if name.startswith(('whoosh', 'ignite', 'thunder')): on = 0
    x = x[max(0, on - 96):][:int(dur * SR)].copy()
    n = int(tail * SR)
    x[:48] *= np.linspace(0, 1, 48)
    x[-n:] *= np.linspace(1, 0, n) ** 1.7
    x *= 10 ** (db / 20) / np.abs(x).max()
    write(name, x)
    return name, len(x)


def radio(n):
    x = np.frombuffer(open(f'{RAW}/r_{n}.pcm', 'rb').read(), np.int16).astype(np.float64) / 32768
    x = np.interp(np.arange(len(x) * 2) / 2, np.arange(len(x)), x)
    x = sosfilt(butter(4, [420, 3100], 'bp', fs=SR, output='sos'), x)
    x = np.tanh(level(x, -14) * 3.2) * .5
    rng = np.random.default_rng(3)
    hiss = sosfilt(butter(2, [900, 3600], 'bp', fs=SR, output='sos'), rng.standard_normal(len(x) + 16000))
    y = np.zeros(len(x) + 16000)
    y[6000:6000 + len(x)] = x
    gate = np.ones(len(y)); gate[-9000:] = np.linspace(1, 0, 9000)
    y += hiss * .020 * gate
    y[:1800] += hiss[:1800] * .16          # squelch opening
    y[-7000:-4200] += hiss[-7000:-4200] * .20  # and closing
    t = np.arange(2600) / SR
    y[2000:4600] += np.sin(2 * np.pi * 1320 * t) * .10 * np.hanning(2600)
    x = sosfilt(butter(2, [300, 3600], 'bp', fs=SR, output='sos'), y)
    write(f'radio_{n}', x * .7 / np.abs(x).max())
    return f'radio_{n}', len(x)


def music(m):
    name, k = m
    src = ['-f', 's16le', '-ar', str(SR), '-ac', '2', '-i', f'{RAW}/m_{name}_{k}.pcm']
    f = 'highpass=f=26,loudnorm=I=-14:TP=-1.2:LRA=9:print_format=json'
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', *src, '-af', f, '-f', 'null', '-'], capture_output=True, text=True).stderr
    q = json.loads(r[r.rindex('{'):])
    f2 = 'highpass=f=26,loudnorm=I=-14:TP=-1.2:LRA=9:linear=true:' + ':'.join(f'measured_{a}={q["input_" + b]}' for a, b in (('I', 'i'), ('TP', 'tp'), ('LRA', 'lra'), ('thresh', 'thresh')))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', *src, '-af', f2, '-ar', str(SR), '-codec:a', 'libmp3lame', '-q:a', '3', f'{OUT}/music_{name}.mp3'], check=True)
    return name, q['input_i'], q['input_tp']


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    shots = [(f'{n}_{i}' if len(t) > 1 else n, x, *r) for n, t, *r in SHOTS for i, x in enumerate(t)]
    with ProcessPoolExecutor(4) as x:
        fm, fe = x.map(music, MUSIC), x.map(engine, ENGINES)
        fi, fl, fs, fr = x.map(idle, [e[0] for e in ENGINES if e[0] != 'ev']), x.map(loop, LOOPS), x.map(shot, shots), x.map(radio, RADIO)
        sweeps, clips = [s for e in fe for s in e], []
        for n, ln in [*fi, *fl]: clips.append((n, ln, True))
        for n, ln in [*fs, *fr]: clips.append((n, ln, False))
        mus = list(fm)
    names = [s[0] for s in sweeps] + [c[0] for c in clips]
    json.dump({'clips': names, 'music': [m[0] for m in MUSIC]}, open(f'{OUT}/index.json', 'w'))
    w = ['/// Generated by audio/master.py: which clip is which, loop lengths, and how each engine sweep maps pitch to time.', 'namespace vermilion', '']
    w += [f'pub const N_CLIPS: u64 = {len(names)}']
    w += [f'pub const CL_{n.upper()}: u32 = {i}' for i, n in enumerate(names)]
    w += [f'pub const MU_{m[0].upper()}: u32 = {i + 1}' for i, m in enumerate(MUSIC)]
    w += ['', '/// Loop length in samples at 48 kHz, or 0 for a one-shot.', 'pub fn clip_loop(k: u32) -> f32 {', '    match k {']
    w += [f'        {names.index(n)} => {ln}.0' for n, ln, lp in clips if lp] + ['        _ => 0.0', '    }', '}', '']
    w += ['/// A rev sweep flattened to `pitch` Hz; `at` gives sample positions for 25 even steps of log pitch from `lo` to `hi`.', '@derive(Copy)',
          'pub struct Sweep { pub clip: u32, pub pitch: f32, pub lo: f32, pub hi: f32, pub at: [f32; 25] }', '', 'pub fn sweep_of(k: u32) -> Sweep {', '    match k {']
    for i, (n, ln, fc, lo, hi, pos, wob) in enumerate(sweeps):
        w += [f'        {i if i < len(sweeps) - 1 else "_"} => Sweep {{ clip: {i}, pitch: {fc:.3f}, lo: {lo:.2f}, hi: {hi:.2f}, at: [{", ".join(f"{p:.1f}" for p in pos)}] }}']
        print(f'{n:9s} {ln / SR:.2f}s pitch {fc:.0f} range {lo:.0f}-{hi:.0f} Hz residual wobble {wob:.0f} cents')
    w += ['    }', '}', '']
    open(os.path.join(HERE, '..', 'src', 'clips.blood'), 'w').write('\n'.join(w))
    for m in mus: print('music', *m)
    print(len(names), 'clips', sum(os.path.getsize(f'{OUT}/{n}.mp3') for n in names) >> 10, 'KB; music', sum(os.path.getsize(f'{OUT}/music_{m[0]}.mp3') for m in MUSIC) >> 10, 'KB')
