"""Asks ElevenLabs for every raw take in the game. Usage: ELEVENLABS_API_KEY=... python3 generate.py RAW_DIR

Existing files are kept, so an interrupted run can be resumed. master.py then picks and masters the takes.
"""
import concurrent.futures as cf, json, os, sys, time, urllib.error, urllib.request

API, KEY, RAW = 'https://api.elevenlabs.io/v1/', os.environ['ELEVENLABS_API_KEY'], sys.argv[1]
VOICES = ('onwK4e9ZLuTAKqWW03F9', 'XrExE9yKIg1WjnnlVkGX')  # Daniel and Matilda, both stock voices


def post(path, body, out):
    out = f'{RAW}/{out}.pcm'
    if os.path.exists(out) and os.path.getsize(out) > 2000: return 'have'
    for t in range(7):
        try:
            r = urllib.request.Request(API + path, json.dumps(body).encode(), {'xi-api-key': KEY, 'content-type': 'application/json'})
            d = urllib.request.urlopen(r, timeout=400).read()
            open(out + '.t', 'wb').write(d); os.rename(out + '.t', out)
            return len(d)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503): return f'error {e.code} {e.read()[:300]}'
            time.sleep(3 + 4 * t)
        except OSError: time.sleep(3)
    return 'gave up'


L,O=True,False
S=[]
def s(n,takes,dur,loop,text,pi=.55):
    for k in range(takes): S.append((f'{n}_{k}',dur,loop,text,pi))
eng={
 'i4':'turbocharged inline four cylinder Japanese tuner sports car engine with a sport exhaust, raspy buzzy four cylinder tone',
 'v8':'big block American V8 muscle car engine with a straight pipe exhaust, deep throaty burbling V8 tone',
 'f6':'naturally aspirated flat six sports car engine, metallic howling racing flat six tone',
 'v10':'naturally aspirated V10 supercar engine, screaming exotic high pitched V10 tone',
 'v12':'naturally aspirated V12 Italian grand tourer engine, smooth rich operatic V12 tone',
 'bike':'inline four 1000cc superbike motorcycle engine with a race exhaust, screaming superbike tone'}
rng={'idle':'idling steadily at idle speed, standing still','low':'held at a constant steady low 2500 RPM under load','mid':'held at a constant steady 4500 RPM under full load','high':'held at a constant steady very high RPM near redline under full load, loud'}
for e,d in eng.items():
    for r,x in rng.items(): s(f'e_{e}_{r}',6,6,L,f'{d}, {x}. Onboard exhaust recording, unchanging constant engine speed and constant pitch, no gear changes, no revving, no music, dry, close microphone, high fidelity.',.7)
for r,x in {'low':'low speed, deep smooth hum','mid':'medium speed, rising electric motor whine','high':'very high speed, intense futuristic electric motor scream with harmonics'}.items():
    s(f'e_ev_{r}',6,6,L,f'High performance electric hypercar motor and inverter, {x}, constant steady speed and constant pitch, seamless, clean, powerful, cinematic, no music.',.7)
s('l_squeal',4,5,L,'Car tires screeching in a long continuous powerslide drift on dry asphalt, sustained tire squeal, close, high fidelity, no engine, no music.')
s('l_wetslide',3,5,L,'Car tires sliding and hissing on a wet road, continuous water spray and tire scrub, close, no engine, no music.')
s('l_road',3,6,L,'Car interior road noise at high speed, smooth continuous tire rumble on asphalt, no engine, no music, deep and steady.')
s('l_wind',3,8,L,'Strong rushing wind at very high speed past a car, continuous smooth airflow roar, no engine, no music.')
s('l_rain',3,10,L,'Heavy rain falling on a city street at night, rich detailed droplets on asphalt and metal, continuous, no thunder, no music.')
s('l_city',3,14,L,'Night city ambience, distant traffic hum, faint far away sirens and horns, soft neon buzz, warm evening air, spacious stereo, no music, no voices.')
s('l_sea',3,14,L,'Gentle ocean waves on a beach promenade at night, soft breeze in palm trees, calm spacious stereo, no music, no birds.')
s('l_nitro',4,4,L,'Nitrous oxide boost flame jet, continuous powerful roaring pressurized blast like an afterburner, cinematic, no music.')
s('l_scrape',3,4,L,'Car body scraping along a concrete barrier at high speed, continuous grinding metal with sparks, no engine, no music.')
s('l_siren',4,10,L,'American police car siren wail, a single slow rising and falling electronic siren, clean, outdoors, no engine, no voices.')
s('l_yelp',3,6,L,'American police car siren yelp mode, fast rising and falling electronic siren, clean, outdoors, no engine, no voices.')
s('o_nitro',4,1.8,O,'Nitrous boost activation, sharp pressurized gas hit then a whooshing launch, punchy, cinematic, no music.')
s('o_bov',4,1.0,O,'Turbo blow off valve, crisp flutter psshh release, close microphone, tuner car.')
s('o_shift',4,.6,O,'Racing sequential gearbox shift, tight mechanical clunk, short, close, punchy.')
s('o_pop',6,.7,O,'Loud exhaust backfire pop and crackle, sharp gunshot like bang from a race car exhaust, short.')
s('o_hit',5,1.0,O,'Car bumper bump, light plastic and metal impact, short dry thud with body panel rattle.')
s('o_crash',5,2.4,O,'Violent car crash into a concrete wall, heavy crunching metal, deep impact, debris falling, cinematic high fidelity.')
s('o_glass',3,1.5,O,'Car window glass shattering, bright tinkling shards scattering on asphalt.')
s('o_wood',3,1.3,O,'Wooden bench smashed by a fast car, splintering planks tumbling on pavement.')
s('o_metal',3,1.8,O,'Metal street sign and trash can hit by a fast car, clanging and tumbling on pavement.')
s('o_cone',3,.8,O,'Plastic traffic cone knocked by a car, hollow bouncing plastic.')
s('o_whoosh',4,1.1,O,'Fast car passing extremely close, airy doppler whoosh, clean, short, cinematic.')
s('o_thunder',3,6,O,'Deep distant rolling thunder over a city, rich low end, long natural tail.')
s('o_move',3,.5,O,'Premium video game menu tick, soft refined glassy click, subtle, elegant.')
s('o_ok',3,.9,O,'Premium racing game menu confirm, deep soft impact with a metallic shimmer, elegant, short.')
s('o_deny',2,.6,O,'Premium video game menu denied, muted low double thud, subtle, short.')
s('o_buy',3,2.0,O,'Luxurious car purchase confirmation, car unlock chirp, deep cinematic impact and a warm shimmer tail.')
s('o_count',3,.7,O,'Race countdown beep, single deep clean electronic tone with a punchy low impact, modern arcade racing.')
s('o_go',3,1.6,O,'Race start signal, bright powerful electronic tone with a huge cinematic bass impact, modern arcade racing.')
s('o_lap',2,1.4,O,'Lap completed chime, clean bright rising two note synth bell with soft reverb, modern racing game.')
s('o_win',3,5,O,'Victory stinger, triumphant uplifting synthwave brass and drums hit with shimmering tail, modern racing game.')
s('o_lose',3,4,O,'Defeat stinger, somber deep synth fall with a heavy low drum and fading reverb, modern racing game.')
s('o_ignite',3,3.5,O,'Sports car engine starting, starter motor crank then a loud confident ignition roar settling to idle, close exhaust microphone.')
M={
 'm_garage':(120,'Late night downtempo synthwave, 92 BPM, warm analog pads, smooth round bass, soft crisp drums, dreamy electric guitar with long reverb, elegant, neon rain on empty streets, luxurious and calm, polished master, instrumental.'),
 'm_neon':(165,'High energy darksynth racing music, 128 BPM, driving sidechained analog bass, punchy live sounding drums, soaring lead synth melody, big anthemic drops, night highway, polished modern master, instrumental.'),
 'm_drift':(165,'Tokyo drift phonk, 140 BPM, gritty distorted cowbell melody, huge 808 bass, crisp trap drums, dark vocal chop textures without words, stylish and hypnotic, polished master, instrumental.'),
 'm_gold':(165,'Golden hour melodic house, 124 BPM, warm plucks, sun drenched chords, funky live bass guitar, uplifting build and euphoric drop, coastal road at sunset, polished master, instrumental.'),
 'm_heat':(165,'Intense police pursuit music, 172 BPM drum and bass with distorted electric guitars, aggressive reese bass, tense strings, relentless energy, hybrid rock and electronic, cinematic, polished master, instrumental.'),
 'm_rain':(165,'Liquid drum and bass, 174 BPM, emotional piano and airy pads, rolling breakbeats, deep warm sub bass, rain soaked neon city at midnight, beautiful and fast, polished master, instrumental.'),
 'm_final':(170,'Epic final race anthem, 130 BPM cyberpunk electro rock, massive distorted synth bass, live drums, heroic synth brass lead, orchestral tension, explosive drops, polished master, instrumental.')}
R={'r_start':'All units, we have a street race in progress on the Vermilion Ring. Move to intercept.','r_visual':'Unit twelve, I have visual on the suspect. Vehicle is moving at extreme speed.','r_tunnel':'Suspect is entering the tunnel. Close off the exit.','r_ram':'Suspect just rammed one of our units! Requesting backup.','r_lost':'We are losing them. All units, keep on that vehicle.','r_box':'Box them in. Do not let that car get through.','r_busted':'Suspect is stopped. We have them. Good work, everyone.','r_escape':'Dispatch, we have lost the suspect. I repeat, suspect is gone.'}

# Rev sweeps: the engines are rebuilt from these.
D={'i4':'Turbocharged inline four cylinder Japanese tuner car with sport exhaust','v8':'Big block American V8 muscle car with straight pipe exhaust','f6':'Naturally aspirated flat six sports car with race exhaust','v10':'Naturally aspirated V10 supercar with open exhaust','v12':'Naturally aspirated V12 Italian supercar with open exhaust','bike':'Inline four 1000cc superbike with race exhaust','ev':'Electric hypercar motor and inverter whine'}
PULL='{} , one single long smooth pull at full throttle on a dyno, engine speed rising continuously and evenly from low idle to screaming redline, one gear only, no shifting, close clean exhaust recording, no music, no voices.'
T=['{} revving up slowly in neutral from idle all the way to the rev limiter, one continuous rising sweep of pitch, clean close microphone, dry, no music.',
'{} in neutral: idle, then one long gradual rev taking five seconds to climb smoothly to redline, then a slow fall back down to idle. Clean close exhaust microphone, dry studio recording, no music.',
'{}, a single very slow throttle blip, pitch glides up steadily to a screaming redline and glides down again, close exhaust microphone, dry, high fidelity, no music.']
for e,d in D.items():
    for k in range(5): S.append((f's_{e}_{k}',8,O,PULL.format(d).replace(' ,',','),.6))
    for k in range(5,8): S.append((f's_{e}_{k}',8,O,T[0].format(d),.6))
    for i,t in enumerate(T):
        for k in range(5): S.append((f's_{e}_{8+3*k+i}',8,O,t.format(d),.6))
# Second round for sounds whose first takes broke up.
P=[('o_pop',10,1.5,False,'One single sharp exhaust backfire bang from a race car, explosive crack then silence, close, punchy, dry.'),
('o_crackle',6,2.0,False,'Race car overrun crackle, rapid burst of exhaust pops and bangs after lifting the throttle, close exhaust microphone, dry.'),
('o_bov',10,1.5,False,'Turbocharger blow off valve releasing, single loud pshhh with a quick flutter, then silence, close microphone, dry, no engine.'),
('l_squeal',9,8,False,'Continuous sustained tire screech of a car drifting around a long bend on dry asphalt, steady unbroken squeal, close microphone, no engine, no music.'),
('l_wetslide',5,8,False,'Continuous wet tire hiss, car sliding through standing water with steady spray, unbroken, close microphone, no engine, no music.')]
for n,c,d,l,t in P:
    for k in range(c): S.append((f'{n}_{10+k}',d,l,t,.6))

if __name__=='__main__':
    os.makedirs(RAW,exist_ok=True)
    jobs=[('sound-generation?output_format=pcm_48000',dict(text=t,duration_seconds=d,loop=l,prompt_influence=p,model_id='eleven_text_to_sound_v3'),n) for n,d,l,t,p in S]
    jobs+=[('music?output_format=pcm_48000',dict(prompt=t,music_length_ms=d*1000,model_id='music_v2_5',force_instrumental=True),f'{n}_{k}') for n,(d,t) in M.items() for k in range(2)]
    jobs+=[(f'text-to-speech/{VOICES[0 if i in (0,4,5) else 1]}?output_format=pcm_24000',dict(text=t,model_id='eleven_multilingual_v2',voice_settings=dict(stability=.35,similarity_boost=.8,style=.35)),n) for i,(n,t) in enumerate(R.items())]
    with cf.ThreadPoolExecutor(6) as x:
        for j,r in zip(jobs,x.map(lambda j:post(*j),jobs)): print(j[2],r,flush=True)
