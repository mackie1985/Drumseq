"""サイトの先頭で試聴できるパターン集のデータ (docs/grooves/) を、アプリのパターン集そのものから作る。

    python tools/build_grooves.py        (そのあと python tools/build_site.py)

- index.json … 拍子・ジャンル・形の一覧、全部の個数、音の割り当て
- 0.json … … 拍子ごとのパターン (アプリの試聴と同じ、フィル入りの2小節)
- kit/*.mp3 … 内蔵ドラムキットのうち、パターン集で使う音だけ (ffmpeg が要る)
アプリのパターン集を変えたら、作り直すとサイトの個数も中身もそろう。
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "docs", "grooves")
sys.path.insert(0, ROOT)
try:
    import tkinter  # noqa: F401
except ImportError:                                  # 画面は使わないので、テスト用の代わりで足りる
    sys.path.insert(0, os.path.join(ROOT, "tests", "faketk"))
import DrumSeq as D  # noqa: E402

UNIT = 20           # 1目盛り = 20 tick (4分音符 = 24)
BARS = 2


def both(fn):
    """日本語と英語の両方で名前を取る"""
    old, out = D.LANG, {}
    for lg in ("ja", "en"):
        D.LANG = lg
        out[lg] = fn()
    D.LANG = old
    return out


def main():
    os.makedirs(os.path.join(OUT, "kit"), exist_ok=True)
    catalog = D.pattern_catalog()
    order = sorted(range(len(D.PATTERN_METERS)), key=D.meter_sort_key)
    nv = len(D.PATTERN_VARIANTS) + len(D.PART_FORMS)
    meters, used, pos = [], set(), 0
    for fi, mi in enumerate(order):
        label, num, den, groups = D.PATTERN_METERS[mi]
        L = D.PPQ * 4 * num // den
        styles = [s for s in D.PATTERN_STYLES if (mi, s, 0) in catalog]
        data = {}
        for st in styles:
            data[st] = []
            for vi in range(nv):
                rows = {}
                for i in range(BARS):
                    for t, n, v in D.pattern_bar(num, den, groups, st, vi, i, BARS, 0, True):
                        assert t % UNIT == 0, (label, st, vi, t)
                        rows.setdefault(n, {})[(t + i * L) // UNIT] = v
                used |= set(rows)
                data[st].append({n: [x for t in sorted(r) for x in (t, r[t])] for n, r in rows.items()})
        with open(os.path.join(OUT, "%d.json" % fi), "w") as f:
            json.dump(data, f, separators=(",", ":"))
        meters.append(dict(label=label, len=L // UNIT, heads=[h // UNIT for h in D.group_heads(L, groups)],
                           styles=styles, first=pos))
        pos += len(styles) * nv
    assert pos == len(catalog)

    with open(os.path.join(D.builtin_kit_dir(), "kit.json"), encoding="utf-8") as f:
        slots = json.load(f)["slots"]
    kit = {}
    for n in sorted(used):
        kit[n] = []
        for z in slots[str(n)]["zones"]:
            mp3 = z["file"].replace(".wav", ".mp3")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(D.builtin_kit_dir(), z["file"]),
                            "-af", "afade=t=out:st=3.2:d=0.8", "-t", "4", "-ac", "1", "-b:a", "80k",
                            "-map_metadata", "-1", os.path.join(OUT, "kit", mp3)], check=True)
            kit[n].append([mp3, z["lo"], z["hi"], z["veltrack"], z["vol"], z["pan"]])
    shutil.copy(os.path.join(D.builtin_kit_dir(), "LICENSE.txt"), os.path.join(OUT, "kit", "LICENSE.txt"))

    rows = [n for n in D.DEFAULT_ROWS if n in used] + sorted(used - set(D.DEFAULT_ROWS))
    index = dict(
        count=len(catalog), meters=meters, rows=rows, kit=kit,
        names=both(lambda: {n: D.nname(n) for n in rows}),
        styles=both(lambda: {s: D.tr(D.STYLE_LABELS[s]) for s in D.PATTERN_STYLES}),
        variants=both(lambda: [D.variant_label(v) for v in range(nv)]),
        colors={n: D.ncolor(n) for n in rows})
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote docs/grooves: %d grooves, %d meters, %d sounds" % (len(catalog), len(meters), len(kit)))


if __name__ == "__main__":
    main()
