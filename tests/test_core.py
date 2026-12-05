"""画面を出さずに、データ・MIDI・シーケンサー・内蔵音源を確かめるテスト (python tests/test_core.py)"""
import os
import sys
os.environ.setdefault("TSUCCHI_LANG", "ja")

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import DrumSeq as D  # noqa: E402  (アプリ名は Tsucchi)


def make_song():
    s = D.Song()
    s.measures = 2
    for i, c in enumerate("X......x.xX....."):
        if c != ".":
            s.put(36, i * 120, 120 if c == "X" else 90)
    for i in (4, 12):
        s.put(38, i * 120, 110)
    for i in range(0, 16, 2):
        s.put(42, i * 120, 80)
    return s


def test_smf_roundtrip():
    s = make_song()
    ppq, tempo, ts, notes = D.parse_smf(D.build_smf(s))
    assert ppq == D.PPQ and round(tempo) == 120 and ts == (4, 4)
    got = sorted((t, n, v) for t, ch, n, v in notes)
    want = sorted((t, n, v) for n, d in s.notes.items() for t, v in d.items())
    assert got == want, (got, want)


def test_swing():
    s = make_song()
    s.swing, s.swing_unit = 66, 16
    assert abs(s.swung(120) - 158.4) < 1e-6
    assert s.swung(240) == 240


def test_project_json():
    s = make_song()
    s2 = D.Song.from_json(s.to_json())
    assert s2.notes == s.notes and s2.measures == s.measures


def test_sequencer_timing():
    s = make_song()
    sr = 48000
    seq = D.Sequencer(s, sr, 0, 0, s.total(), False)
    pos, kicks = 0, []
    while not seq.finished():
        for off, m in seq.advance(512):
            if m[0] == 0x99 and m[1] == 36:
                kicks.append(pos + off)
        pos += 512
    assert kicks[:4] == [0, 42000, 54000, 60000], kicks


def test_synth_render():
    if D.np is None:
        print("  (numpy なし: 内蔵音源テストを省略)")
        return
    s = make_song()
    kit = D.SynthKit(48000)
    seq = D.Sequencer(s, 48000, 0, 0, s.total(), False)
    peak = 0.0
    while not seq.finished():
        a = kit.render(seq.advance(512), 512)
        peak = max(peak, float(abs(a).max()))
    assert 0.1 < peak < 4.0, peak
    for n in range(27, 88):
        assert len(D.SynthKit.sample(n, 48000)) > 100



def test_tap_click():
    for k in ("head", "sub", "done"):
        x = D.ui_click(48000, k)
        assert x.dtype == D.np.float32 and 0.05 < abs(x).max() < 1
    assert D.ui_click(48000, "head") is D.ui_click(48000, "head")
    eng = D.AudioEngine.__new__(D.AudioEngine)
    eng.ui, eng.ui_voices, eng.sr = D.deque(), [], 48000
    eng.ui_sound("done")
    out = D.np.zeros((512, 2), D.np.float32)
    eng._mix_ui(out, 512)
    assert abs(out).max() > 0 and eng.ui_voices
    for _ in range(100):
        eng._mix_ui(D.np.zeros((512, 2), D.np.float32), 512)
    assert not eng.ui_voices


def test_choke_after_open_hat_ends():
    sk = D.SynthKit(48000)
    n = len(D.SynthKit.sample(46, 48000))
    sk.render([(0, bytes([0x99, 46, 100]))], n - 100)
    sk.render([(300, bytes([0x99, 42, 100]))], 512)   # オープンが鳴り終わる所でクローズ (1.0.0 では例外)


def test_sampler():
    """WAV を読んで部位に割り当て、音量・パン・音程・ハイハットのチョークが効くこと"""
    import tempfile
    import wave
    import numpy as np
    sr = 44100
    t = np.arange(int(sr * 0.2)) / sr
    sig = np.sin(2 * np.pi * 300 * t) * np.exp(-t * 12) * 0.7
    p = os.path.join(tempfile.mkdtemp(), "s.wav")
    with wave.open(p, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype("<i2").tobytes())
    x, r = D.read_wav(p)
    assert x.shape == (len(sig), 2) and r == sr
    kit = {"name": "t", "slots": {"38": {"file": p, "vol": 0, "pan": -100, "tune": 0},
                                  "46": {"file": p, "vol": 0, "pan": 0, "tune": 12}}, "extra": {}}
    sk = D.SampleKit(48000, kit)
    assert len(sk.smp[38]) == int(len(sig) * 48000 / sr)
    assert abs(len(sk.smp[46]) - len(sk.smp[38]) / 2) <= 2          # 1オクターブ上 = 半分の長さ
    out = sk.render([(0, bytes([0x99, 38, 127]))], 1024)
    assert out[:, 0].max() > 0.3 and abs(out[:, 1]).max() == 0     # 左いっぱい
    sk.reset()
    sk.render([(0, bytes([0x99, 46, 127]))], 256)
    sk.render([(0, bytes([0x99, 42, 100]))], 4096)
    assert all(v[4] != 46 for v in sk.voices)                        # クローズでオープンが止まる
    out = sk.render([(0, bytes([0x99, 49, 100]))], 512)              # 割り当てのない音は内蔵音源
    assert abs(out).max() > 0
    assert D.kit_hit(D.render_kit(300, "#202020")[1], 300, 292) == "kick"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all tests passed")
