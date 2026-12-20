"""Synthesizes the additional sound effects used by the Godot project (godot/sound/*.wav).
Run: python3 tools/gen_sounds.py  (needs numpy). All sounds are procedurally generated."""
import numpy as np, wave, os, sys
SR = 22050
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'godot', 'sound')
rng = np.random.default_rng(3000)

def write(name, x, loop=False):
    x = np.asarray(x, dtype=np.float64)
    if loop:  # crossfade tail into head for seamless looping
        n = int(SR * 0.25)
        fade = np.linspace(0, 1, n)
        x[:n] = x[:n] * fade + x[-n:] * (1 - fade)
        x = x[:-n]
    peak = np.max(np.abs(x)) or 1
    x = x / peak * 0.89
    d = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(os.path.join(OUT, name + '.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())
    print(name, len(d) / SR, 's')

def t(sec): return np.arange(int(SR * sec)) / SR

def lowpass(x, cut):
    a = np.exp(-2 * np.pi * cut / SR); y = np.zeros_like(x); s = 0.0
    for i, v in enumerate(x):
        s = (1 - a) * v + a * s; y[i] = s
    return y

def lp_fast(x, cut):  # one-pole via cumulative trick in blocks (vectorised enough)
    from numpy.lib.stride_tricks import sliding_window_view
    k = max(1, int(SR / cut / 2))
    ker = np.ones(k) / k
    return np.convolve(x, ker, mode='same')

def bandnoise(n, lo, hi):
    spec = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    spec[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(spec, n)

def resonator(x, freq, q):
    # two-pole resonant filter
    w = 2 * np.pi * freq / SR; r = np.exp(-w / (2 * q))
    b1, b2 = 2 * r * np.cos(w), -r * r
    y = np.zeros_like(x); y1 = y2 = 0.0
    for i, v in enumerate(x):
        y0 = v + b1 * y1 + b2 * y2; y[i] = y0; y2, y1 = y1, y0
    return y

# Breathing: slow nervous breath inside the cabin (loop, 4.8 s)
T = t(4.8); n = len(T)
env = np.zeros(n)
inh = (T < 1.7); exh = (T >= 2.0) & (T < 4.1)
env[inh] = np.sin(np.pi * T[inh] / 1.7) ** 1.6
env[exh] = 0.8 * np.sin(np.pi * (T[exh] - 2.0) / 2.1) ** 1.2
breath = bandnoise(n, 300, 2600) * env + 0.6 * bandnoise(n, 120, 700) * env
write('breath', breath, loop=True)

# Metal creak: stick-slip pulses through hull resonances (3.2 s)
T = t(3.2); n = len(T)
rate = 18 + 30 * np.sin(np.pi * T / 3.2) ** 2
phase = np.cumsum(rate / SR)
pulses = (np.diff(np.floor(phase), prepend=0) > 0).astype(float) * (0.5 + rng.random(n))
x = sum(resonator(pulses, f, 18) * g for f, g in [(147, 1), (233, .7), (389, .5), (611, .3)])
x *= np.sin(np.pi * T / 3.2) ** .7
write('creak', x)

# Pressure ambience: deep hull load and distant pops (loop 8 s)
T = t(8); n = len(T)
x = bandnoise(n, 25, 140) * (0.7 + 0.3 * np.sin(2 * np.pi * T / 8))
for k in range(5):
    at = int(rng.uniform(0.3, 7.5) * SR); m = min(n - at, int(.5 * SR))
    tick = np.zeros(n); tick[at] = 1
    x += resonator(tick, rng.uniform(90, 180), 25) * 0.6
write('pressure', x, loop=True)

# Hydrophone: hiss, snapping shrimp crackle and a far tonal (loop 6 s)
T = t(6); n = len(T)
x = bandnoise(n, 900, 6000) * 0.25
cr = np.zeros(n); idx = rng.integers(0, n, 900); cr[idx] = rng.uniform(-1, 1, 900)
x += resonator(cr, 3200, 3) * 0.15
x += 0.18 * np.sin(2 * np.pi * (310 + 40 * np.sin(2 * np.pi * T / 6)) * T) * np.sin(np.pi * T / 6) ** 4
write('hydrophone', x, loop=True)

# SCP-3000 infrasonic call: 34 Hz fundamental with audible harmonics (7 s)
T = t(7); n = len(T)
f0 = 34 + 6 * np.sin(2 * np.pi * T / 7) - 4 * T / 7
ph = 2 * np.pi * np.cumsum(f0) / SR
env = np.sin(np.pi * T / 7) ** 1.5
x = sum(np.sin(ph * h) / h ** .8 for h in range(1, 9))
x *= (0.8 + 0.2 * np.sin(2 * np.pi * 0.9 * T))
x += 0.25 * bandnoise(n, 40, 220)
write('infra', x * env)

# Leak: high pressure jet (loop 3 s)
T = t(3); n = len(T)
x = bandnoise(n, 1500, 9000) * (0.85 + 0.15 * np.sin(2 * np.pi * 7 * T)) + 0.4 * bandnoise(n, 200, 900)
write('leak', x, loop=True)

# Flood sloshing (loop 5 s)
T = t(5); n = len(T)
slosh = np.sin(2 * np.pi * T / 2.5) ** 2
x = bandnoise(n, 120, 1600) * (0.3 + 0.7 * slosh)
dr = np.zeros(n); idx = rng.integers(0, n, 60); dr[idx] = 1
x += resonator(dr, 900, 12) * 0.5
write('flood', x, loop=True)

# Bilge pump: motor hum + gurgle (loop 3 s)
T = t(3); n = len(T)
x = 0.5 * np.sign(np.sin(2 * np.pi * 96 * T)) * 0.3 + 0.4 * np.sin(2 * np.pi * 192 * T)
x = lp_fast(x, 900) + bandnoise(n, 200, 1200) * (0.4 + 0.6 * (np.sin(2 * np.pi * 3.3 * T) > 0.4))
write('pump', x, loop=True)

# Radio static (loop 4 s)
T = t(4); n = len(T)
x = bandnoise(n, 400, 4500) * (0.6 + 0.4 * (rng.random(n) > 0.997).astype(float).cumsum() % 2)
write('static', x, loop=True)

# Whisper: formant-filtered noise, very soft hallucination layer (4 s)
T = t(4); n = len(T)
src = bandnoise(n, 300, 5000)
x = sum(resonator(src, f, 9) * g for f, g in [(520, 1), (1180, .7), (2500, .4)])
syll = np.clip(np.sin(2 * np.pi * 2.6 * T + 2 * np.sin(2 * np.pi * .7 * T)), 0, 1) ** 2
write('whisper', x * syll * np.sin(np.pi * T / 4))

# Switch click (0.12 s)
T = t(0.12); n = len(T)
x = resonator((T < .002).astype(float), 2400, 6) * np.exp(-T * 60) + resonator((np.abs(T - .03) < .002).astype(float), 1300, 8) * .6
write('click', x)

# Bubbles (loop 4 s)
T = t(4); n = len(T); x = np.zeros(n)
for k in range(70):
    at = int(rng.uniform(0, 3.8) * SR); f = rng.uniform(350, 1400); m = int(.08 * SR)
    seg = np.arange(min(m, n - at)) / SR
    x[at:at + len(seg)] += np.sin(2 * np.pi * f * (1 + 6 * seg) * seg) * np.exp(-seg * 45)
write('bubbles', x, loop=True)
