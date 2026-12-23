"""Synthesizes the sounds added for the Y-909 mission (godot/sound/*.wav): manipulator servo,
drill, suction, radio babble, knock and heartbeat illusions, gulp, gill bubbles.
Run: python3 tools/gen_sounds_y909.py  (needs numpy). Only these files are written."""
import numpy as np, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
spec = importlib.util.spec_from_file_location('base', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gen_sounds.py'))
# Reuse helpers without re-running the base generator: copy the helper source only.
src = open(spec.origin, encoding='utf-8').read().split('# Breathing:')[0]
ns = {'__file__': spec.origin}
exec(src, ns)
SR, write, t, bandnoise, resonator, lp_fast = ns['SR'], ns['write'], ns['t'], ns['bandnoise'], ns['resonator'], ns['lp_fast']
rng = np.random.default_rng(909)

# Servo: geared electric motor whine with a rising then settling pitch (1.4 s)
T = t(1.4); f = 180 + 90 * np.sin(np.pi * T / 1.4)
ph = 2 * np.pi * np.cumsum(f) / SR
servo = (np.sin(ph) + .45 * np.sin(2 * ph) + .25 * np.sign(np.sin(6 * ph))) * .5
servo += .3 * bandnoise(len(T), 800, 4000) * (1 + np.sin(2 * np.pi * 37 * T)) * .5
servo *= np.minimum(1, T / .08) * np.minimum(1, (1.4 - T) / .2)
write('servo', servo)

# Drill: grinding loop, low motor plus gritty band noise with chatter (3 s)
T = t(3.0); n = len(T)
grind = bandnoise(n, 300, 2400) * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 11 * T)))
motor = np.sin(2 * np.pi * 92 * T) + .5 * np.sin(2 * np.pi * 184 * T)
drill = .7 * grind + .5 * motor + .3 * bandnoise(n, 40, 160)
write('drill', drill, loop=True)

# Suction: wet slurp through the hose, loop (2.6 s)
T = t(2.6); n = len(T)
gurgle = sum(np.exp(-((T - c) / .05) ** 2) * np.sin(2 * np.pi * rng.uniform(140, 380) * T)
             for c in rng.uniform(0, 2.6, 26))
suction = .8 * bandnoise(n, 120, 900) * (.6 + .4 * np.sin(2 * np.pi * .9 * T)) + .6 * gurgle
write('suction', suction, loop=True)

# Radio babble: formant-like voice-shaped noise in syllables, no words (2.4 s)
T = t(2.4); n = len(T)
syl = np.zeros(n); c = 0.05
while c < 2.3:
    d = rng.uniform(.08, .2); m = (T > c) & (T < c + d)
    syl[m] = np.sin(np.pi * (T[m] - c) / d) ** 1.5
    c += d + rng.uniform(.02, .12)
pitch = 120 + 25 * np.sin(2 * np.pi * .7 * T)
src = np.sign(np.sin(2 * np.pi * np.cumsum(pitch) / SR)) * .5 + .3 * rng.standard_normal(n)
voice = resonator(src, 600, 5) + .7 * resonator(src, 1200, 6) + .4 * resonator(src, 2400, 7)
voice = voice * syl
write('voice', voice)

# Knock: three dull knocks on the hull from outside (2.2 s)
T = t(2.2); knock = np.zeros(len(T))
for c in (.15, .75, 1.35):
    k = (T > c); e = np.exp(-(T - c) * 22) * k
    knock += e * (np.sin(2 * np.pi * 85 * (T - c)) + .4 * np.sin(2 * np.pi * 223 * (T - c))) + .2 * e * rng.standard_normal(len(T))
write('knock', lp_fast(knock, 1600))

# Heartbeat: lub-dub at 70 bpm, loop (1.714 s)
T = t(60 / 35); hb = np.zeros(len(T))
for c, a in ((.05, 1.), (.32, .7), (.91, 1.), (1.18, .7)):
    k = T > c; e = np.exp(-(T - c) * 28) * k
    hb += a * e * np.sin(2 * np.pi * 48 * (T - c))
write('heartbeat', hb, loop=True)

# Gulp: deep wet swallow of the creature, pitched down (2.0 s)
T = t(2.0); n = len(T)
sweep = np.sin(2 * np.pi * np.cumsum(70 - 35 * T / 2) / SR)
env = np.exp(-((T - .7) / .35) ** 2)
gulp = env * (sweep + .6 * bandnoise(n, 60, 500)) + .4 * np.exp(-((T - 1.3) / .2) ** 2) * bandnoise(n, 100, 700)
write('gulp', gulp)

# Gill bubbles: soft burst of bubbles (1.6 s)
T = t(1.6); gb = np.zeros(len(T))
for c in rng.uniform(0, 1.4, 40):
    fr = rng.uniform(500, 1400); k = T > c; e = np.exp(-(T - c) * 40) * k
    gb += e * np.sin(2 * np.pi * fr * (1 + 2 * (T - c)) * (T - c))
write('gill', gb)
