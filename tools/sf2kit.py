"""SoundFont (sf2/sf3) のドラムキットを WAV と Tsucchi のキット (kit.json) に書き出す。
使い方: python tools/sf2kit.py MuseScore_General.sf3 128 0 assets/kits/standard "Standard"
"""
import os, sys, json, wave
import numpy as np
from sf_reader import SF

OUT_SR = 44100


def lowpass(x, sr, fc_abs_cents):
    if fc_abs_cents >= 13500:
        return x
    fc = 8.176 * 2 ** (fc_abs_cents / 1200.0)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    X *= 1 / (1 + (f / fc) ** 4) ** 0.5           # 12 dB/oct, zero phase
    return np.fft.irfft(X, len(x))


def tc(v, default):
    return 2 ** (v / 1200.0) if v is not None else default


def render_region(sf, gen, si, key, cache):
    if si not in cache:
        cache[si] = sf.sample(si)
    x, rate, pitch, corr, name = cache[si]
    root = gen.get(58, pitch)
    semis = (key - root) * gen.get(56, 100) / 100.0 + gen.get(51, 0) + (gen.get(52, 0) + corr) / 100.0
    ratio = 2 ** (semis / 12.0) * rate / OUT_SR
    n = int(len(x) / ratio)
    y = np.interp(np.arange(n) * ratio, np.arange(len(x)), x)
    y = lowpass(y, OUT_SR, gen.get(8, 13500))
    # volume envelope (attack, hold, decay toward sustain; one-shot, release ignored)
    t = np.arange(n) / OUT_SR
    a = tc(gen.get(34), 0.001); h = tc(gen.get(35), 0.001); d = tc(gen.get(36), 0.001)
    sus = gen.get(37, 0) / 10.0                    # dB down
    env_db = np.where(t < a + h, 0.0, -np.minimum(sus, (t - a - h) / d * 100.0))
    env = 10 ** (env_db / 20) * np.minimum(1, t / max(a, 1e-4))
    y = y * env
    # trim where inaudible
    lim = np.max(np.abs(y)) * 10 ** (-70 / 20)
    nz = np.nonzero(np.abs(y) > lim)[0]
    y = y[: (nz[-1] + 1 if len(nz) else n)]
    fade = min(len(y), int(OUT_SR * 0.005))
    if fade:
        y[-fade:] *= np.linspace(1, 0, fade)
    return y.astype(np.float32), name


def write_wav(path, y):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(OUT_SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes())


def build(sf_path, bank, prog, outdir, keys=range(27, 88)):
    sf = SF(sf_path)
    os.makedirs(outdir, exist_ok=True)
    regs = sf.regions(bank, prog)
    cache, slots, seen = {}, {}, {}
    peak = 0.0
    tmp = []
    for key in keys:
        for k0, k1, v0, v1, gen, si in regs:
            if not (k0 <= key <= k1):
                continue
            y, name = render_region(sf, gen, si, key, cache)
            tmp.append((key, v0, v1, gen, y, name))
            peak = max(peak, float(np.max(np.abs(y))))
    norm = 0.95 / peak
    for key, v0, v1, gen, y, name in tmp:
        fn = "%d_%03d-%03d.wav" % (key, max(1, v0), v1)
        write_wav(os.path.join(outdir, fn), y * norm)
        z = {"file": fn, "lo": max(1, v0), "hi": v1, "seq": 0, "veltrack": 60,
             "vol": round(-gen.get(48, 0) * 0.04, 2), "pan": round(gen.get(17, 0) / 5.0, 1)}
        if gen.get(57):
            z["group"] = z["off_by"] = gen[57]
        slots.setdefault(str(key), {"vol": 0, "pan": 0, "tune": 0, "zones": []})["zones"].append(z)
    return slots


if __name__ == "__main__":
    slots = build(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    kit = {"name": sys.argv[5] if len(sys.argv) > 5 else "GM Standard", "slots": slots, "extra": {}}
    json.dump(kit, open(os.path.join(sys.argv[4], "kit.json"), "w"), indent=1)
    print(len(slots), "notes", sum(len(s["zones"]) for s in slots.values()), "zones")
