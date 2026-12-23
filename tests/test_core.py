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


def test_audition_loop():
    import numpy as np
    eng = D.AudioEngine.__new__(D.AudioEngine)
    eng.ui, eng.ui_voices, eng.sr, eng.ui_loop, eng.ui_loop_pos = D.deque(), [], 48000, None, 0
    lp = np.zeros((1000, 2), np.float32)
    lp[0] = 0.5
    eng.play_loop(lp)
    hits = 0
    for _ in range(4):
        out = np.zeros((512, 2), np.float32)
        eng._mix_ui(out, 512)
        hits += int((out[:, 0] == 0.5).sum())
    assert hits == 3 and eng.ui_loop_pos == 2048 % 1000             # 頭に戻ってくり返す
    eng.stop_loop()
    out = np.zeros((512, 2), np.float32)
    eng._mix_ui(out, 512)
    assert not out.any()


def test_choke_after_open_hat_ends():
    sk = D.SynthKit(48000)
    n = len(D.SynthKit.sample(46, 48000))
    sk.render([(0, bytes([0x99, 46, 100]))], n - 100)
    sk.render([(300, bytes([0x99, 42, 100]))], 512)   # オープンが鳴り終わる所でクローズ (1.0.0 では例外)


def _wav(path, freq, amp, dur=0.15, sr=44100):
    import wave
    import numpy as np
    t = np.arange(int(sr * dur)) / sr
    sig = np.sin(2 * np.pi * freq * t) * np.exp(-t * 10) * amp
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((sig * 32767).astype("<i2").tobytes())
    return path


def test_zones_and_sfz():
    """強さ別・ラウンドロビン・SFZ (#define/#include/音名/group-off_by) が効くこと"""
    import tempfile
    import numpy as np
    d = tempfile.mkdtemp()
    os.makedirs(os.path.join(d, "samples"))
    soft = [_wav(os.path.join(d, "samples", "sn_soft_rr%d.wav" % i), 200 + i * 10, 0.2) for i in (1, 2)]
    hard = [_wav(os.path.join(d, "samples", "sn_hard_rr%d.wav" % i), 400 + i * 10, 0.8) for i in (1, 2)]
    zones, seq_len, nl = D.auto_zones(hard + soft)
    assert nl == 2 and seq_len == 2 and len(zones) == 4
    lo_files = {z["file"] for z in zones if z["hi"] < 100}
    assert lo_files == set(soft)                                       # 静かな方が弱い段
    kit = {"name": "t", "slots": {"38": {"vol": 0, "pan": 0, "tune": 0, "zones": zones, "seq_len": 2}},
           "extra": {}}
    sk = D.SampleKit(44100, kit)
    a1 = [id(a) for _, a in sk.pick_zones(38, 30, kit["slots"]["38"])]
    a2 = [id(a) for _, a in sk.pick_zones(38, 30, kit["slots"]["38"])]
    assert len(a1) == 1 and a1 != a2                                   # 同じ強さでも交互に変わる
    hz = sk.pick_zones(38, 120, kit["slots"]["38"])
    assert hz and hz[0][0]["file"] in hard
    out = sk.render([(0, bytes([0x99, 38, 120]))], 2048)
    assert abs(out).max() > 0.1
    # SFZ
    with open(os.path.join(d, "common.sfzh"), "w") as fp:
        fp.write("<group> group=1 off_by=2\n<region> sample=$DIR/sn_soft_rr1.wav key=42\n")
    with open(os.path.join(d, "kit.sfz"), "w") as fp:
        fp.write("""// test kit
#define $DIR samples
<control> default_path=
<global> amp_veltrack=80
<group> key=c2 seq_length=2  /* kick on 36 */
<region> sample=$DIR/sn_soft_rr1.wav seq_position=1 hivel=64
<region> sample=$DIR/sn_soft_rr2.wav seq_position=2 hivel=64
<region> sample=$DIR/sn_hard_rr1.wav lovel=65 volume=-3 pan=20
<region> sample=$DIR/missing.flac lovel=65
#include "common.sfzh"
<group> group=2
<region> sample=$DIR/sn_hard_rr2.wav key=46 tune=50
<region> sample=$DIR/sn_hard_rr2.wav key=46 trigger=release
""")
    notes, seq, skipped = D.read_sfz(os.path.join(d, "kit.sfz"))
    assert set(notes) == {36, 42, 46} and seq[36] == 2 and skipped == 1
    assert len(notes[36]) == 3 and notes[36][2]["vol"] == -3 and notes[36][2]["veltrack"] == 80
    assert notes[42][0]["off_by"] == 2 and notes[46][0]["group"] == 2 and notes[46][0]["tune"] == 0.5
    assert D.sfz_note("c4") == 60 and D.sfz_note("C#2") == 37 and D.sfz_note("eb3") == 51
    kit = {"name": "s", "extra": {}, "slots": {str(n): {"zones": z, "seq_len": seq.get(n, 0)} for n, z in notes.items()}}
    sk = D.SampleKit(44100, kit)
    assert not sk.errors
    sk.render([(0, bytes([0x99, 46, 100]))], 256)
    assert any(v[4] == 46 for v in sk.voices)
    sk.render([(0, bytes([0x99, 42, 100]))], 4096)                     # 42 (off_by=2) がグループ2 (46) を止める
    assert all(v[4] != 46 for v in sk.voices)
    for _ in range(200):                                               # 同時発音の上限
        sk.render([(0, bytes([0x99, 36, 127]))] * 2, 64)
    assert len(sk.voices) <= D.MAX_VOICES + 2


def test_builtin_kit():
    """同梱のドラムキット (MuseScore General Standard) が読めて、GM の音が強さ別に鳴ること"""
    import numpy as np
    bank = D.BuiltinBank(44100)
    assert bank.error is None and all(n in bank.notes for n in range(35, 82))
    assert len(bank.notes[38]) >= 5                                        # スネアは強さ別
    kit = {"name": "b", "slots": {"38": {"vol": 0, "pan": 0, "tune": 2}}, "extra": {}}
    sk = D.SampleKit(44100, kit, model=True)
    assert sk.model is not None and 38 in sk.mz                            # 音程を変えた版
    soft = sk.render([(0, bytes([0x99, 36, 30]))], 4096)
    sk.voices = []
    hard = sk.render([(0, bytes([0x99, 36, 127]))], 4096)
    assert abs(hard).max() > abs(soft).max() * 1.5                          # 強いほど大きい
    sk.voices = []
    sk.render([(0, bytes([0x99, 46, 100]))], 256)
    sk.render([(0, bytes([0x99, 42, 100]))], 4096)                         # クローズでオープンが止まる
    assert all(v[4] != 46 for v in sk.voices)
    sk2 = D.SampleKit(44100, kit, model=False)
    assert sk2.model is None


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


# ---------------------------------------------------------------- 曲の組み立て
def make_parts():
    """A: 1〜2小節 (7/8, 140)、B: 3小節 (4/4, 100)。キックは各小節の頭に、スネアは A の2小節目だけ"""
    s = D.Song()
    s.measures = 4
    s.set_meter_at(0, [(7, 8)], [2, 2, 3])
    s.set_tempo_at(0, 140)
    s.set_meter_at(2, [(4, 4)])
    s.set_tempo_at(2, 100)
    for b in range(3):
        s.put(36, s.bar_start(b), 100 + b)
    s.put(38, s.bar_start(1) + 240, 90)
    a = s.add_section(0, 2, "A")
    b = s.add_section(2, 3, "B")
    return s, a, b


def test_arranged_song():
    s, a, b = make_parts()
    s.order = [{"id": a["id"], "rep": 2}, {"id": b["id"], "rep": 1}, {"id": a["id"], "rep": 1}]
    s.song_mode = True
    assert s.uses_order()
    f, segs = s.arranged()
    assert f.measures == 2 * 2 + 1 + 2
    assert [f.meter_of(i)[:2] for i in range(f.measures)] == [(7, 8)] * 4 + [(4, 4)] + [(7, 8)] * 2
    assert f.meter_of(0)[2] == [2, 2, 3] and f.meter_of(5)[2] == [2, 2, 3]
    assert [f.tempo_at_bar(i) for i in range(f.measures)] == [140] * 4 + [100] + [140] * 2
    assert sorted(f.notes[36].values()) == [100, 100, 100, 101, 101, 101, 102]
    assert sorted(f.notes[38]) == [f.bar_start(1) + 240, f.bar_start(3) + 240, f.bar_start(6) + 240]
    assert [(x["name"], x["a"], x["b"]) for x in f.sections] == [("A", 0, 2), ("A", 2, 4), ("B", 4, 5), ("A", 5, 7)]
    v = D.ArrangedSong(s)
    assert v.total() == f.total()
    assert v.to_src(f.bar_start(4) + 10) == s.bar_start(2) + 10          # B の中 → 元の3小節目
    assert v.to_src(f.bar_start(3) + 5) == s.bar_start(1) + 5           # 2回目の A
    assert v.from_src(s.bar_start(2)) == f.bar_start(4)
    assert v.from_src(s.bar_start(3)) is None                            # 曲順に入っていない小節
    r0 = v.rev
    s.put(42, 0, 80)
    s.rev += 1                                                           # 元の曲を直すと並べ直す
    assert v.rev != r0 and len(v.notes[42]) == 3
    s.song_mode = False
    assert not s.uses_order()


def test_arranged_sequencer_and_smf():
    s, a, b = make_parts()
    s.order = [{"id": b["id"], "rep": 1}, {"id": a["id"], "rep": 1}]
    s.song_mode = True
    v = D.ArrangedSong(s)
    sr = 48000
    seq = D.Sequencer(v, sr, 0, 0, v.total(), False)
    pos, kicks = 0, []
    while not seq.finished():
        for off, m in seq.advance(512):
            if m[0] == 0x99 and m[1] == 36:
                kicks.append(pos + off)
        pos += 512
    b_sec = 4 * 60.0 / 100                                               # 4/4 を 100 BPM で1小節
    assert kicks[0] == 0 and abs(kicks[1] - b_sec * sr) <= 1, kicks
    f, _ = s.arranged()
    data = D.build_smf(f)
    assert b"\xff\x06\x01B" in data and b"\xff\x06\x01A" in data         # パートの名前がマーカーに
    ppq, tempo, ts, notes = D.parse_smf(data)
    assert round(tempo) == 100 and ts == (4, 4) and len(notes) == 4


def test_sections_follow_bar_edits():
    s, a, b = make_parts()
    s.order = [{"id": a["id"], "rep": 1}, {"id": b["id"], "rep": 1}]
    s.insert_bars(1, 2)                         # A の途中に入れると A が伸びる
    assert (a["a"], a["b"], b["a"], b["b"]) == (0, 4, 4, 5)
    s.insert_bars(4, 1)                         # B の前に入れると B がずれる
    assert (b["a"], b["b"]) == (5, 6)
    s.delete_bars(5, 6)                         # B を全部消すと、曲順からも消える
    assert s.section(b["id"]) is None and [o["id"] for o in s.order] == [a["id"]]
    s.delete_bars(0, 1)
    assert (a["a"], a["b"]) == (0, 3)
    c = s.add_section(2, 4, "C")                # 重なった所は前のパートを縮める
    assert (a["a"], a["b"]) == (0, 2) and (c["a"], c["b"]) == (2, 4)
    s.add_section(0, 2, "D")                    # すっぽり重なったパートは外す
    assert s.section(a["id"]) is None and s.order == []
    snap = s.snapshot()
    s.remove_section(c["id"])
    s.restore(snap)
    assert s.section(c["id"]) is not None


def test_sections_json():
    s, a, b = make_parts()
    s.order = [{"id": b["id"], "rep": 3}]
    s.song_mode = True
    s2 = D.Song.from_json(s.to_json())
    assert s2.sections == s.sections and s2.order == s.order and s2.song_mode
    j = make_song().to_json()                   # パートのない曲 (前の版のファイル) はそのまま
    assert "sections" not in j
    s3 = D.Song.from_json(j)
    assert s3.sections == [] and s3.order == [] and not s3.song_mode and not s3.uses_order()
    assert D.build_smf(s3) == D.build_smf(make_song())


def test_part_patterns():
    cat = D.pattern_catalog()
    assert len(cat) == 291 * 27 and {vi for _, _, vi in cat} == set(range(27))
    assert D.variant_label(3) == "イントロ (ハイハット)" and D.variant_label(26) == "サビ (ハーフタイム)"
    assert [D.variant_part(v) for v in (2, 3, 9, 15, 26)] == [None, "intro", "verse", "pre", "chorus"]
    for mi, (_, num, den, g) in enumerate(D.PATTERN_METERS):
        L = D.PPQ * 4 * num // den
        for style in D.PATTERN_STYLES:
            for vi in range(27):
                for n in (1, 2, 4):
                    bars = [D.pattern_bar(num, den, g, style, vi, i, n, 3) for i in range(n)]
                    assert all(ev and all(0 <= t < L and 1 <= v <= 127 for t, nn, v in ev) for ev in bars), (mi, style, vi)
    _, num, den, g = D.PATTERN_METERS[8]                       # 7/8 (2+2+3)
    bar = lambda part, i, n=4, fill=True: D.part_bar(part, num, den, g, "rock", i, n, 1, fill)
    has = lambda ev, ns: [e for e in ev if e[1] in ns]
    toms = (41, 43, 45, 47, 48, 50)
    assert all(has(bar(p, 0), (49, 57)) for p in D.PATTERN_PARTS)      # どのパートも頭にクラッシュ
    assert not has(bar("intro", 0), (38,)) and has(bar("intro", 3), (38,))   # イントロの前半はスネアなし
    assert has(bar("verse", 1), (42,)) and not has(bar("verse", 1), (49, 57, 51))
    assert has(bar("chorus", 1), (51,)) and not has(bar("chorus", 1), (42,))
    assert len({e[1] for e in has(bar("chorus", 3), toms)}) >= 2          # サビの終わりは太鼓を変えるタム回し
    assert not has(bar("chorus", 3, fill=False), toms)
    avg = lambda part: sum(v for i in range(4) for _, _, v in bar(part, i)) / sum(len(bar(part, i)) for i in range(4))
    assert avg("verse") < avg("chorus")
    pre = [sum(v for t, nn, v in bar("pre", i) if nn == 36) for i in range(3)]
    assert pre[0] < pre[2]                                           # Bメロはだんだん強く
    form = lambda part, f, i, n=4: D.part_bar(part, num, den, g, "rock", i, n, 1, True, f)
    assert has(form("intro", "tom", 0), (43,)) and not has(form("intro", "tom", 0), (42,))
    assert len(has(form("intro", "hits", 1), (49, 57))) == len(D.group_heads(D.PPQ * 7 // 2, g))
    assert has(form("verse", "xstick", 1), (37,)) and not has(form("verse", "xstick", 1), (38,))
    assert len([e for e in has(form("pre", "half", 1), (38,)) if e[2] > 60]) == 1    # スネアは真ん中だけ
    assert has(form("chorus", "open", 1), (46,)) and has(form("chorus", "open", 1), (49, 57))
    assert len(has(form("chorus", "crash", 1), (49, 57))) == 3
    assert has(form("chorus", "china", 1), (52,)) and has(form("verse", "pedal", 1), (44,))
    assert not has(form("verse", "pedal", 1), (42,)) and has(form("verse", "ride", 1), (51,))
    roll = [v for t, nn, v in form("intro", "roll", 0) + form("intro", "roll", 2) if nn == 38]
    assert roll[0] < roll[-1]                                        # スネアロールはだんだん強く
    tb = form("chorus", "twobeat", 1)
    assert len(has(tb, (36,))) >= 3 and not set(t for t, nn, v in has(tb, (36,))) & set(t for t, nn, v in has(tb, (38,)))
    assert len({str([form(p_, f, i) for i in range(4)]) for p_, f in D.PART_FORMS}) == 24   # 24個とも違う
    f = D.tom_fill(D.PPQ * 4, [0, 480, 960, 1440], 960, 2)
    drums = [nn for t, nn, v in f if nn != 36]
    assert drums[0] in (38, 50) and drums[-1] == 43 and f == D.tom_fill(D.PPQ * 4, [0, 480, 960, 1440], 960, 2)


def test_volume():
    import numpy as np
    eng = D.AudioEngine.__new__(D.AudioEngine)
    eng.ui, eng.ui_voices, eng.sr, eng.ui_loop_pos = D.deque(), [], 48000, 0
    eng.ui_loop = np.full((512, 2), 0.4, np.float32)
    peaks = []
    for vol in (1.0, 0.25, 0.0):
        D.AudioEngine.volume = vol
        out = np.zeros((512, 2), np.float32)
        eng._mix_ui(out, 512)
        peaks.append(float(abs(out).max()))
    D.AudioEngine.volume = 1.0
    assert abs(peaks[0] - 0.4) < 1e-6 and abs(peaks[1] - 0.1) < 1e-6 and peaks[2] == 0


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
    print("all tests passed")
