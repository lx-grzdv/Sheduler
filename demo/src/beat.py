#!/usr/bin/env python3
"""Synthesised trap beat for dprofile-demo.mp4 (140 BPM, F minor, half-time).
Every sound is generated from scratch with numpy/scipy. Deterministic (seed 7).
Usage: python3 beat.py [out.wav]
Arrangement: 0-1.714s intro (low-passed melody + riser), drop at bar 1 (1.714s),
bars 1-17 full drums, bar 18 (30.857s) end card: melody + one big 808, fade-out."""
import sys, numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
DUR = 33.133333
N = int(round(DUR * SR))
BPM = 140.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT
STEP = BEAT / 4
DROP_BAR, END_BAR = 1, 18
MASTER_DRIVE_DB = 0.0
TRIM_DB = -2.7  # final trim to land near -14 LUFS (peak stays < -1 dBFS)  # pushes into soft clip to land near -14 LUFS
rng = np.random.default_rng(7)

L = np.zeros(N); R = np.zeros(N)       # dry stereo bus
bass = np.zeros(N)                     # mono bass bus (kick + 808)
mel_l = np.zeros(N); mel_r = np.zeros(N)  # melody bus (ducked, reverb send)
fx_l = np.zeros(N); fx_r = np.zeros(N)    # risers etc
rev_snd = np.zeros(N)                  # clap/snare reverb send (mono)

def mtof(m): return 440.0 * 2 ** ((m - 69) / 12)
def add(buf, x, t):
    i = int(round(t * SR))
    if i >= N or i + len(x) <= 0: return
    j = min(N, i + len(x)); buf[i:j] += x[:j - i]
def pan(x, p):  # p -1..1 constant-power
    a = (p + 1) * np.pi / 4
    return x * np.cos(a), x * np.sin(a)
def sos(kind, fc, order=4):
    return signal.butter(order, fc, btype=kind, fs=SR, output='sos')
def tt(d): return np.arange(int(d * SR)) / SR

# ---------------- drums ----------------
def kick():
    t = tt(0.35)
    f = 48 + 120 * np.exp(-t / 0.025)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-t / 0.11)
    click = signal.sosfilt(sos('high', 2000), rng.standard_normal(len(t))) * np.exp(-t / 0.003) * 0.25
    return np.tanh(1.6 * (y + click)) * 0.9
def clap():
    t = tt(0.4)
    n = signal.sosfilt(sos('band', [900, 3200], 2), rng.standard_normal(len(t)))
    env = np.zeros_like(t)
    for k, o in enumerate([0, 0.011, 0.023]):
        m = t >= o
        env[m] += np.exp(-(t[m] - o) / 0.006) * (0.7 if k < 2 else 1.0)
    env += np.exp(-t / 0.09) * 0.35 * (t > 0.023)
    return n * env * 0.9
def snare_body():
    t = tt(0.2)
    tone = np.sin(2 * np.pi * (185 + 60 * np.exp(-t / 0.02)) * t) * np.exp(-t / 0.05)
    return tone * 0.35
def hat(open_=False, vel=1.0):
    d = 0.35 if open_ else 0.05
    t = tt(d)
    n = signal.sosfilt(sos('high', 7500, 4), rng.standard_normal(len(t)))
    # metallic ring via a few square-ish partials
    for f in (6100, 8300, 9700):
        n += 0.15 * np.sign(np.sin(2 * np.pi * f * t))
    n = signal.sosfilt(sos('high', 6500, 2), n)
    env = np.exp(-t / (0.11 if open_ else 0.014))
    return n * env * 0.22 * vel
def reverse_cymbal(d):
    t = tt(d)
    n = rng.standard_normal(len(t))
    # sweep highpass upward by blending bands
    out = np.zeros(len(t))
    for fc in (500, 1200, 2500, 5000, 9000):
        band = signal.sosfilt(sos('high', fc, 2), n)
        w = np.clip((t / d) * 5 - (fc_idx := (500, 1200, 2500, 5000, 9000).index(fc)) + 0.0, 0, 1)
        out += band * w * 0.5
    return out * (t / d) ** 2.2

# ---------------- 808 ----------------
def sub808(notes, dur, glide_to=None, glide_t=0.12):
    """notes: midi; optional slide to glide_to over final glide_t secs."""
    t = tt(dur)
    f = mtof(notes) * (1 + 0.9 * np.exp(-t / 0.018))  # tiny pitch drop at attack
    if glide_to is not None:
        g = np.clip((t - (dur - glide_t - 0.02)) / glide_t, 0, 1)
        g = g * g * (3 - 2 * g)
        f = f * (mtof(glide_to) / mtof(notes)) ** g
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph)
    env = np.minimum(t / 0.004, 1) * np.exp(-t / (dur * 0.85 + 0.08))
    rel = np.clip((dur - t) / 0.03, 0, 1)
    y = y * env * rel
    sat = np.tanh(2.2 * y) / np.tanh(2.2) * 0.8 + 0.2 * y
    # a little 2nd/3rd harmonic so it translates on small speakers
    return sat + 0.12 * np.tanh(3 * np.sin(2 * ph)) * env * rel

# ---------------- melody ----------------
def bell(f, d=0.9, vel=1.0):
    t = tt(d)
    idx = 2.2 * np.exp(-t / 0.18)
    y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * f * 3.5 * t))
    y += 0.35 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / 0.12)
    env = np.minimum(t / 0.003, 1) * np.exp(-t / 0.28)
    return y * env * 0.5 * vel
def pad(freqs, d):
    t = tt(d)
    y = np.zeros(len(t))
    for f in freqs:
        for det in (-0.006, 0.0, 0.007):
            y += signal.sawtooth(2 * np.pi * f * (1 + det) * t + rng.uniform(0, 6.28))
    y = signal.sosfilt(sos('low', 1100, 2), y) / (len(freqs) * 3)
    env = np.minimum(t / 0.25, 1) * np.minimum((d - t) / 0.3, 1).clip(0, 1)
    return y * env

# chords (midi), roots for 808 (low), per bar of the 4-bar loop: Fm | Db | Bbm | Cm
CH = [[65, 68, 72, 75], [61, 65, 68, 72], [58, 61, 65, 68], [60, 63, 67, 70]]
ROOT = [29, 25, 34, 36]
ARP = [0, 1, 2, 3, 2, 1, 2, 3]

# ---------------- sequence ----------------
kick_times = []
def bar_t(b): return b * BAR

for b in range(0, int(DUR / BAR) + 1):
    t0 = bar_t(b)
    c = b % 4
    if t0 >= DUR: break
    # ----- melody & pad: whole timeline (intro, body, end) -----
    chord = CH[c]
    for k, ci in enumerate(ARP):
        ts = t0 + k * 2 * STEP
        # little variation: extra 16th ghost note on last step of every 2nd bar
        f = mtof(chord[ci] + (12 if (k % 4 == 3 and b % 2 == 1) else 0))
        v = 1.0 if k % 2 == 0 else 0.7
        x = bell(f, 1.0, v)
        l, r = pan(x, -0.35 if k % 2 == 0 else 0.35)
        add(mel_l, l, ts); add(mel_r, r, ts)
    p = pad([mtof(m - 12) for m in chord[:3]], BAR + 0.1)
    add(mel_l, p * 0.55, t0); add(mel_r, p * 0.55, t0)

    drums_on = DROP_BAR <= b < END_BAR
    if drums_on:
        fill = (b % 4 == 3) and b != DROP_BAR
        roll = (b % 4 == 3) or (b % 8 == 5)
        # kick pattern (16th steps), half-time with syncopation
        ks = [0, 7, 10] if c in (0, 2) else [0, 6, 10, 13] if c == 1 else [0, 7, 11]
        if b == DROP_BAR: ks = [0]
        if fill: ks = [0, 7, 10]
        for s in ks:
            kt = t0 + s * STEP
            add(bass, kick(), kt); kick_times.append(kt)
        # snare/clap on beat 3 (step 8)
        st = t0 + 8 * STEP
        cl = clap(); add(L, cl * 0.8, st); add(R, cl * 0.8, st)
        sb = snare_body(); add(L, sb, st); add(R, sb, st)
        add(rev_snd, cl, st)
        if fill:  # snare stutter fill into next bar
            for k in range(6):
                ft = t0 + (12 + k * 0.67) * STEP if k < 6 else 0
                v = 0.4 + 0.12 * k
                x = clap() * v * 0.5
                add(L, x, ft); add(R, x, ft)
        # hats
        for s in range(16):
            ht = t0 + s * STEP
            if s % 2 == 0:
                x = hat(vel=1.0 if s % 4 == 0 else 0.7 + 0.1 * rng.random())
                l, r = pan(x, 0.25 if (s // 2) % 2 == 0 else -0.2)
                add(L, l, ht); add(R, r, ht)
            elif (b % 2 == 1 and s in (7, 15)) or (b % 4 == 1 and s == 11):
                x = hat(vel=0.45); l, r = pan(x, 0.3); add(L, l, ht); add(R, r, ht)
        # rolls in last beat on every 4th bar: 1/16 then 1/32 then 1/32 triplets
        if roll and b % 4 in (3, 1):
            rs = t0 + 12 * STEP
            ticks = [rs + k * STEP for k in range(2)]            # 1/16
            ticks += [rs + 2 * STEP + k * STEP / 2 for k in range(2)]  # 1/32
            ticks += [rs + 3 * STEP + k * STEP / 3 for k in range(3)]  # 1/32T
            # remove the straight hat at step 12/14 by overlaying; keep subtle
            for k, tk in enumerate(ticks):
                x = hat(vel=0.5 + 0.08 * k)
                l, r = pan(x, 0.35 * (-1) ** k); add(L, l, tk); add(R, r, tk)
        if b % 4 == 2 or b == 5:
            x = hat(open_=True, vel=0.8); l, r = pan(x, -0.3)
            add(L, l, t0 + 14 * STEP); add(R, r, t0 + 14 * STEP)
        # 808 riff: (step, length in steps, midi note, slide-target or None)
        RIFF = {
            0: [(0, 6, 29, None), (7, 3, 29, None), (10, 6, 32, None)],
            1: [(0, 7, 25, None), (8, 3, 25, None), (11, 5, 25, 29)],
            2: [(0, 6, 34, None), (7, 2, 34, None), (10, 6, 32, None)],
            3: [(0, 6, 36, None), (7, 3, 36, None), (11, 5, 31, None)],
        }[c]
        for s_, ln, nt, gl in RIFF:
            d = ln * STEP
            # slide only every 4th bar-group (small variation), else plain note
            gl_to = gl if (b % 4 == 1 and b % 8 in (1, 5)) else None
            if gl is not None and gl_to is None and b % 4 == 1: gl_to = None
            y = sub808(nt, d + (0.1 if gl_to else 0), gl_to)
            add(bass, y, t0 + s_ * STEP)
        if b == DROP_BAR:  # drop: big 808 on the one
            pass
    if b == END_BAR:
        # end card: one big 808 + kick, melody continues
        add(bass, sub808(29, 2.4), t0)
        add(bass, kick() * 1.1, t0)
        kick_times.append(t0)
        x = clap() * 0.0

# intro riser + reverse cymbal into the drop
drop_t = DROP_BAR * BAR
riser_d = 1.15
t = tt(riser_d)
nz = rng.standard_normal(len(t))
f_sweep = 300 * (12000 / 300) ** (t / riser_d)
# time-varying bandpass via blockwise filtering
rs_out = np.zeros(len(t)); blk = 512
for i in range(0, len(t), blk):
    fc = float(f_sweep[min(i, len(t) - 1)])
    s = signal.butter(2, [fc * 0.8, min(fc * 1.25, 20000)], 'band', fs=SR, output='sos')
    rs_out[i:i + blk] = signal.sosfilt(s, nz[i:i + blk])
rs_out *= (t / riser_d) ** 2 * 0.9
# tonal rise
tone = np.sin(2 * np.pi * np.cumsum(200 * (8) ** (t / riser_d)) / SR) * (t / riser_d) ** 2 * 0.12
rc = reverse_cymbal(riser_d) * 0.35
rise = rs_out + tone + rc
rl, rr = pan(rise, 0.0)
add(fx_l, rise, drop_t - riser_d); add(fx_r, rise[::-1][::-1], drop_t - riser_d)
# crash-ish impact at the drop
imp = signal.sosfilt(sos('high', 4000), rng.standard_normal(int(1.0 * SR))) * np.exp(-tt(1.0) / 0.25) * 0.25
add(fx_l, imp, drop_t); add(fx_r, imp, drop_t)

# ---------------- processing ----------------
def reverb_ir(d, seed, decay=0.35):
    g = np.random.default_rng(seed)
    t = tt(d)
    ir = g.standard_normal(len(t)) * np.exp(-t / decay)
    return signal.sosfilt(sos('low', 6000, 2), ir) * 0.04
irL, irR = reverb_ir(1.6, 11, 0.4), reverb_ir(1.6, 12, 0.4)
sirL, sirR = reverb_ir(0.7, 21, 0.14), reverb_ir(0.7, 22, 0.14)

# sidechain duck from kicks
duck = np.ones(N)
tk = tt(0.28)
shape = 1 - 0.68 * np.exp(-tk / 0.09) * np.minimum(tk / 0.004, 1)
for kt in kick_times:
    i = int(kt * SR); j = min(N, i + len(tk))
    duck[i:j] = np.minimum(duck[i:j], shape[:j - i])

# melody: low-passed intro, opens at the drop
mL, mR = mel_l, mel_r
lp = sos('low', 700, 2)
mLf, mRf = signal.sosfilt(lp, mL), signal.sosfilt(lp, mR)
tax = np.arange(N) / SR
open_ = np.clip((tax - (drop_t - 0.25)) / 0.25, 0, 1)
# intro filter gradually opens a bit before the drop (filter sweep feel)
mLm = mLf * (1 - open_) + mL * open_
mRm = mRf * (1 - open_) + mR * open_
mLm = mLm * duck; mRm = mRm * duck
# in end card the melody sits un-ducked under the big 808 but gently ducked
melwet_L = signal.fftconvolve(mLm, irL)[:N]
melwet_R = signal.fftconvolve(mRm, irR)[:N]
snrev_L = signal.fftconvolve(rev_snd, sirL)[:N]
snrev_R = signal.fftconvolve(rev_snd, sirR)[:N]

# stereo Haas width on melody
def delay(x, ms): 
    n = int(ms * SR / 1000); return np.concatenate([np.zeros(n), x[:-n]])
mLm2 = mLm; mRm2 = delay(mRm, 9)

mel_gain = 0.55
bass_m = signal.sosfilt(sos('high', 28, 2), bass)   # mono centre
# keep >150Hz stuff of bass bus (kick click) mono as well
busL = L + R * 0.0
sumL = (L + 0.9 * mLm2 * mel_gain + 0.5 * melwet_L * mel_gain + 0.55 * snrev_L * 0.7
        + bass_m * 0.95 + fx_l)
sumR = (R + 0.9 * mRm2 * mel_gain + 0.5 * melwet_R * mel_gain + 0.55 * snrev_R * 0.7
        + bass_m * 0.95 + fx_r)

# master: highpass, drive into soft clip, fade out, peak ceiling
mh = sos('high', 25, 2)
sumL, sumR = signal.sosfilt(mh, sumL), signal.sosfilt(mh, sumR)
# end fade-out (ends exactly at video end)
fade_start = END_BAR * BAR + 0.7
fade = np.clip((DUR - tax) / (DUR - fade_start), 0, 1)
fade = np.where(tax < fade_start, 1.0, np.sin(fade * np.pi / 2) ** 1.5)
# fade-in of a few ms to avoid click at t=0
fin = np.clip(tax / 0.01, 0, 1)
g = 10 ** (MASTER_DRIVE_DB / 20) * 0.5
def softclip(x): return np.tanh(x * g) / np.tanh(g * 0.35)
oL, oR = softclip(sumL) * fade * fin, softclip(sumR) * fade * fin
peak = max(np.abs(oL).max(), np.abs(oR).max())
ceiling = 10 ** (-1.2 / 20)
oL, oR = oL / peak * ceiling, oR / peak * ceiling
# final trim + hard guarantee
trim = 10 ** (TRIM_DB / 20)
out = np.clip(np.stack([oL, oR], 1) * trim, -ceiling, ceiling)

path = sys.argv[1] if len(sys.argv) > 1 else '/home/user/Sheduler/demo/dprofile-demo-beat.wav'
wavfile.write(path, SR, (out * 32767).astype(np.int16))
rms = np.sqrt(np.mean(out ** 2))
print(f'wrote {path}: {len(out)/SR:.3f}s peak {20*np.log10(np.abs(out).max()):.2f} dBFS '
      f'rms {20*np.log10(rms):.2f} dBFS')
