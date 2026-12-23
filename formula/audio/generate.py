"""Asks ElevenLabs for every raw take Formula Blood adds to the shared library.

Usage: ELEVENLABS_API_KEY=... python3 generate.py RAW_DIR [sfx|voice|music]
Takes that exist are kept, so an interrupted run can be resumed. master.py picks and masters them.
"""
import concurrent.futures as cf, json, os, sys, time, urllib.error, urllib.request

API, KEY, RAW = 'https://api.elevenlabs.io/v1/', os.environ.get('ELEVENLABS_API_KEY', ''), sys.argv[1] if len(sys.argv) > 1 else '.'
# Stock voices: the race engineer, the lead commentator, the broadcaster who opens each circuit.
ENGINEER, CALLER, OPENER = 'Xb7hH8MSUJpSbSDYk0k2', 'IKne3meq5aSn9XLyUdCD', 'JBFqnCBsd6RMkjVDRZzb'


def post(path, body, out):
    out = f'{RAW}/{out}.pcm'
    if os.path.exists(out) and os.path.getsize(out) > 2000: return 'have'
    for t in range(6):
        try:
            r = urllib.request.Request(API + path, json.dumps(body).encode(), {'xi-api-key': KEY, 'content-type': 'application/json'})
            d = urllib.request.urlopen(r, timeout=300).read()
            open(out + '.t', 'wb').write(d); os.rename(out + '.t', out)
            return len(d)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): return f'error {e.code} {e.read()[:300]}'
            time.sleep(3 + 4 * t)
        except OSError: time.sleep(3)
    return 'gave up'


SFX = {  # name: (takes, seconds, loop, prompt)
 'gun': (4, 1.2, 0, 'Formula racing pit stop wheel gun, one extremely fast high torque pneumatic burst tightening a wheel nut, sharp metallic ratchet zip, close microphone, dry, no music, no voices.'),
 'jack': (3, 1.4, 0, 'Race car dropped off its pit jack onto the ground, heavy suspension thud, tyres slap concrete, jack clanks, close, dry.'),
 'tyre': (3, 1.0, 0, 'Racing slick tyre and wheel slammed onto an axle hub in a pit stop, rubbery thump with a metal click, close, dry.'),
 'carbon': (5, 1.6, 0, 'Carbon fibre front wing smashing against a racing car tyre, brittle sharp crack and splintering shards skittering across asphalt, close, dry, no engine.'),
 'gravel': (3, 6, 1, 'Racing car sliding fast through a deep gravel trap, continuous spray of small stones hitting carbon floor, dense, close, no engine, no music.'),
 'kerb': (3, 4, 1, 'Racing car tyres running over serrated ribbed kerbs at high speed, continuous rapid deep rumbling buzz, close, no engine, no music.'),
 'flap': (3, .7, 0, 'Hydraulic rear wing flap snapping open on a racing car, tight mechanical clack with a short hiss, close, dry.'),
 'roar': (4, 7, 0, 'Enormous grandstand crowd erupting in a roar at a motor race as the leader crosses the line, tens of thousands of people cheering, swelling then settling, wide stereo, outdoors, no music, no commentary.'),
 'crowd': (3, 14, 1, 'Large motor race crowd in open grandstands between passes, steady excited murmur, distant cheers, a few whistles and air horns, wide stereo, outdoors, no music, no engine, no announcer.'),
 'horn': (3, 2.5, 0, 'Handheld gas air horns blown by race fans in a distant grandstand, echoing outdoors, no music.'),
 'pour': (3, 3.5, 0, 'Champagne bottle shaken and popped, cork bang then a long pressurised foamy spray, close, celebration outdoors, no music, no voices.'),
 'confetti': (3, 3, 0, 'Confetti cannons firing on a podium, two powerful air blasts followed by soft paper flutter, outdoors, no music, no voices.'),
 'heli': (3, 8, 1, 'Television helicopter hovering high above, steady rotor chop at medium distance, outdoors, no music.'),
 'heart': (4, 4, 1, 'Slow deep human heartbeat, intimate, cinematic, tense, huge sub bass double thump at sixty beats per minute, dry, no music.'),
 'desert': (3, 14, 1, 'Desert canyon wind at dusk, warm dry gusts sweeping over sand and red rock, faint sand hiss, vast and quiet, wide stereo, no music, no animals.'),
 'forest': (3, 14, 1, 'Steady rain in a tall pine forest, drops falling through needles, soft distant thunder, misty and deep, wide stereo, no music.'),
 'harbour': (3, 14, 1, 'Sunny Mediterranean yacht harbour, small waves against hulls, rigging pinging on masts, distant seagulls, wide stereo, no music, no voices.'),
 'park': (3, 14, 1, 'Autumn English parkland in late afternoon, wind moving through dry leaves, a few distant rooks calling, calm, wide stereo, no music.'),
 'impact': (4, 3.5, 0, 'Colossal cinematic trailer impact, one deep sub boom with a dark metallic strike and a long black reverb tail, no melody.'),
 'rise': (4, 4, 0, 'Cinematic tension riser, dark reversed strings and metal swelling over four seconds then stopping dead, no melody.'),
 'sweep': (4, 1.4, 0, 'Fast dark cinematic transition whoosh with low end and a crisp airy tail, clean, broadcast graphics.'),
 'beep': (3, .8, 0, 'Starting light relay, single solid heavy electrical clunk with a short low electronic tone, precise, tense.'),
 'drop': (3, 1.6, 0, 'Single heavy drop of thick liquid falling into a deep still pool, intimate, resonant, cinematic reverb, dark.'),
 'tick': (3, .4, 0, 'Premium racing game menu tick, tiny precise carbon click, dry, soft.'),
 'press': (3, .9, 0, 'Premium racing game menu confirm, tight carbon latch snap with a deep short sub thump, expensive, dry.'),
 'fire': (4, 4.5, 0, 'Formula racing car V10 engine fired up by an external starter in a garage, whirring spin then a violent barking ignition and a high frantic idle, close, no music, no voices.'),
 'blip': (4, 2.0, 0, 'Formula racing car V10 engine, one savage throttle blip in the pit lane, screaming up to very high revs and dropping instantly, close, no music.'),
 'pass': (5, 4, 0, 'Formula racing car with a screaming naturally aspirated V10 passing the microphone at full speed, piercing approach, violent doppler drop, long fade, trackside, no music, no commentary.'),
 'squelch': (3, .5, 0, 'Motor racing team radio push to talk click with a very short burst of static, dry.'),
}
ENGINEER_SAYS = {
 'ready': 'Radio check. Loud and clear. Clutch in, watch the lights.', 'go': 'Go, go, go!',
 'last': 'Last lap. Last lap. Everything you have.', 'record': 'That is a new lap record. Superb.', 'fast': 'Fastest lap of the race. Lovely work.',
 'box': 'Box, box. Box this lap. Tyres are ready.', 'stay': 'Stay out, stay out.', 'out': 'Good stop. You are clear. Push now.',
 'wing': 'We have wing damage. Think about boxing.', 'worn': 'Tyres are going off. Box when you are ready.', 'flap': 'Wing is enabled. Stay within a second.',
 'lead': 'You lead the race. Stay calm. Hit your marks.', 'up_a': 'Good move! Next one is just ahead.', 'up_b': 'Lovely. That is another place.', 'up_c': 'Yes! Mega move. Keep going.',
 'down_a': 'We lost one there. Head down, get it back.', 'down_b': 'Okay. Place lost. Plenty of race left.', 'close': 'Car behind is within a second. Defend the inside.',
 'near': 'You are catching the car ahead. Half a second.', 'full': 'Battery is full. Use it on the straight.', 'wet': 'It is slippery out there. Stay off the white lines.',
 'hit': 'Big hit. Are you okay? Talk to me.', 'off': 'Easy. Bring it back on the track.',
 'win': 'P one! P one! You have won the race! What a drive!', 'podium': 'That is a podium! Brilliant job. Brilliant job.', 'points': 'Good points today. Well done.', 'none': 'Okay. Not our day. We come back stronger.',
 'title': 'You are the champion! You are the Formula Blood world champion!'}
CALLER_SAYS = {
 'start_a': 'Five red lights... and they are racing!', 'start_b': 'Out go the lights! Twenty cars, one corner!',
 'lead': 'And there is a new leader! What a move!', 'pass': 'Oh, that is beautiful! Straight down the inside!', 'crash': 'Oh! That is a huge hit! Carbon everywhere!',
 'last': 'We are on the final lap! It all comes down to this!', 'win': 'Across the line, and that is victory! Magnificent! Absolutely magnificent!',
 'podium': 'Three drivers on the podium, and nobody who was here will ever forget it.', 'fast': 'Purple! The fastest lap of the race!'}
OPENER_SAYS = {
 'open_0': 'Bastion. A harbour town with a race track for a high street. The walls do not move. The sea is waiting.',
 'open_1': 'Lionheart. Autumn, old stone, and the fastest corners anyone has ever dared to draw.',
 'open_2': 'Obsidian Bay. Two thousand lamps, a wet road, and a city that never once looks away.',
 'open_3': 'Oldwood. Seven kilometres of mountain, rain and pine. She takes something from everyone.',
 'open_4': 'Dominion. Red rock, red dust, red sky. One long day in the desert, and one car goes home first.',
 'title': 'Formula. Blood.', 'champion': 'Five circuits. Five letters. One name written in blood.'}
MUSIC = {
 'title': (100, 'Main title theme for a prestige motor racing epic, 88 BPM, begins with a slow deep heartbeat drum and solo cello, dark analog synth pulse, low brass swells, choir without words rising, gigantic taiko and orchestra climax, elegant, dangerous, blood red, polished cinematic master, instrumental.'),
 'bastion': (110, 'Elegant Mediterranean racing score, 126 BPM, rapid nylon string guitar and palmas handclaps over a driving modern electronic pulse, warm strings, glamorous and dangerous, sunlit harbour, cinematic, polished master, instrumental.'),
 'lionheart': (110, 'Noble autumn racing score, 132 BPM, soaring french horns and galloping strings over modern driving drums and synth bass, heroic, golden, windswept, cinematic, polished master, instrumental.'),
 'obsidian': (110, 'Dark neon racing score, 128 BPM, black analog bass sequence, sharp industrial drums, icy synth arpeggios, distant wordless vocal, sleek and nocturnal, cinematic, polished master, instrumental.'),
 'oldwood': (110, 'Brooding mountain forest racing score, 140 BPM half time, low cellos and bowed bass, huge wooden drums, nyckelharpa, cold atmospheric synths, relentless and mysterious, rain, cinematic, polished master, instrumental.'),
 'dominion': (110, 'Epic desert racing score, 124 BPM, duduk and distorted slide guitar over tribal frame drums and massive sub bass, scorched red dusk, menacing and vast, cinematic, polished master, instrumental.'),
 'podium': (60, 'Victory podium anthem, 100 BPM, triumphant brass, full orchestra, thundering drums and choir without words, emotional and enormous from the first second, cinematic, polished master, instrumental.')}

if __name__ == '__main__':
    os.makedirs(RAW, exist_ok=True)
    want, jobs = sys.argv[2:] or ['sfx', 'voice', 'music'], []
    if 'voice' in want:
        for who, says, st in ((ENGINEER, ENGINEER_SAYS, .30), (CALLER, CALLER_SAYS, .18), (OPENER, OPENER_SAYS, .42)):
            tag = {ENGINEER: 'e', CALLER: 'c', OPENER: 'n'}[who]
            jobs += [(f'text-to-speech/{who}?output_format=pcm_44100', dict(text=t, model_id='eleven_multilingual_v2', voice_settings=dict(stability=st, similarity_boost=.8, style=.55 if tag != 'n' else .3, use_speaker_boost=True)), f'v_{tag}_{n}_{k}') for n, t in says.items() for k in range(2)]
    if 'sfx' in want:
        jobs += [('sound-generation?output_format=pcm_48000', dict(text=t, duration_seconds=d, loop=bool(l), prompt_influence=.6, model_id='eleven_text_to_sound_v3'), f'{n}_{k}') for n, (c, d, l, t) in SFX.items() for k in range(c)]
    if 'music' in want:
        jobs += [('music?output_format=pcm_48000', dict(prompt=t, music_length_ms=d * 1000, model_id='music_v2_5', force_instrumental=True), f'm_{n}_{k}') for n, (d, t) in MUSIC.items() for k in range(2)]
    with cf.ThreadPoolExecutor(6) as x:
        for j, r in zip(jobs, x.map(lambda j: post(*j), jobs)): print(j[2], r, flush=True)
