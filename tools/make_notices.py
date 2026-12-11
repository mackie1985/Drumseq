"""THIRD_PARTY_NOTICES.txt を作る (GitHub のビルドで、PyInstaller の前に実行する)。

アプリに同梱されるライブラリのライセンス文を、実際にインストールされているものから集める。
手で書くと、ライブラリの版が上がったときに中身とずれるため。

    python tools/make_notices.py [出力ファイル]
"""
import glob
import importlib.metadata as md
import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys

# アプリに入る Python パッケージ (PyInstaller が DrumSeq.py の import からたどるもの)
PACKAGES = [
    ("numpy", "数値計算 (内蔵音源・サンプラー・WAV 書き出し) / numerical computing"),
    ("sounddevice", "オーディオ出力 / audio output"),
    ("cffi", "sounddevice が使う / used by sounddevice"),
    ("pycparser", "cffi が使う / used by cffi"),
    ("python-rtmidi", "MIDI 入出力 (Windows・Linux 版) / MIDI I/O (Windows and Linux builds)"),
    ("tkinterdnd2", "DAW へのドラッグ&ドロップ (tkdnd を同梱) / drag and drop to your DAW (bundles tkdnd)"),
]
LICENSE_NAMES = ("LICENSE", "LICENCE", "COPYING", "NOTICE", "AUTHORS")
LINE = "=" * 78


def license_texts(dist):
    """パッケージに入っているライセンスファイルの (名前, 中身)"""
    out, seen = [], set()
    for f in dist.files or []:
        base = os.path.basename(str(f)).upper()
        if not base.startswith(LICENSE_NAMES):
            continue
        p = str(f.locate())
        if p in seen or not os.path.isfile(p):
            continue
        seen.add(p)
        try:
            with open(p, encoding="utf-8", errors="replace") as fp:
                out.append((str(f), fp.read().strip()))
        except OSError:
            pass
    return out


def find_python_license():
    for d in (sys.base_prefix, os.path.join(sys.base_prefix, "lib", "python%d.%d" % sys.version_info[:2]),
              os.path.dirname(os.__file__)):
        for nm in ("LICENSE.txt", "LICENSE"):
            p = os.path.join(d, nm)
            if os.path.isfile(p):
                return p
    return None


def find_tcl_license():
    try:
        import tkinter
        lib = tkinter.Tcl().eval("info library")
    except Exception:
        return None
    for d in (lib, os.path.dirname(lib), os.path.dirname(os.path.dirname(lib))):
        for p in glob.glob(os.path.join(d, "license.terms")) + glob.glob(os.path.join(d, "*", "license.terms")):
            if os.path.isfile(p):
                return p
    return None


def find_portaudio_license():
    try:
        import sounddevice
    except Exception:
        return []
    base = os.path.dirname(sounddevice.__file__)
    hits = []
    for d in glob.glob(os.path.join(base, "_sounddevice_data*")) + glob.glob(os.path.join(os.path.dirname(base),
                                                                                         "_sounddevice_data*")):
        for p in glob.glob(os.path.join(d, "**", "*"), recursive=True):
            if os.path.isfile(p) and os.path.basename(p).upper().startswith(LICENSE_NAMES):
                hits.append(p)
    return hits


def section(title, body):
    return "%s\n%s\n%s\n\n%s\n\n" % (LINE, title, LINE, body.strip())


def read(p):
    with open(p, encoding="utf-8", errors="replace") as fp:
        return fp.read()


def main(out_path):
    parts = ["""Tsucchi — Simple Drum Seq
THIRD-PARTY NOTICES / 同梱ソフトウェアのライセンス

Tsucchi には、以下のほかの作者によるソフトウェアが含まれています。
それぞれのソフトウェアには、下に記載したライセンスが適用されます
(Tsucchi 自体の利用条件は LICENSE.txt を見てください)。

Tsucchi includes the following third-party software. Each is licensed under the terms below
(see LICENSE.txt for the terms of Tsucchi itself).

"""]
    # Python
    p = find_python_license()
    v = "%d.%d.%d" % sys.version_info[:3]
    parts.append(section("Python %s (Python Software Foundation License)" % v,
                         read(p) if p else "https://docs.python.org/3/license.html"))
    # Tcl/Tk
    p = find_tcl_license()
    try:
        import tkinter
        tv = tkinter.Tcl().eval("info patchlevel")
    except Exception:
        tv = ""
    parts.append(section("Tcl/Tk %s (Tcl/Tk License, BSD-style)" % tv,
                         read(p) if p else "https://www.tcl.tk/software/tcltk/license.html"))
    # Python パッケージ
    for name, what in PACKAGES:
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            continue
        meta = dist.metadata
        lic = meta.get("License-Expression") or meta.get("License") or ""
        if len(lic) > 80:           # 本文が入っている場合は下の本文で見せる
            lic = ""
        head = "%s %s%s\n%s" % (meta["Name"], dist.version, ("  (%s)" % lic) if lic else "", what)
        texts = license_texts(dist)
        body = "\n\n".join("--- %s ---\n%s" % (f, t) for f, t in texts) if texts else \
            (meta.get("Home-page") or "") + "\n" + (meta.get("License") or "")
        parts.append(section(head, body))
    # PortAudio (sounddevice に同梱)
    pa = find_portaudio_license()
    parts.append(section("PortAudio (MIT-style License) — sounddevice に同梱 / bundled with sounddevice",
                         "\n\n".join(read(p) for p in pa) if pa else "http://www.portaudio.com/license.html"))
    # 内蔵ドラムキット
    lic = os.path.join(ROOT, "assets", "kits", "standard", "LICENSE.txt")
    if os.path.exists(lic):
        parts.append(section("MuseScore_General SoundFont (MIT) — 内蔵ドラムキット / built-in drum kit",
                             open(lic, encoding="utf-8").read()))
    # tkdnd (tkinterdnd2 に同梱)
    parts.append(section("tkdnd (BSD-style License) — tkinterdnd2 に同梱 / bundled with tkinterdnd2",
                         "Copyright (c) Georgios Petasis and contributors.\n"
                         "https://github.com/petasis/tkdnd  (license: https://github.com/petasis/tkdnd/blob/master/license.terms)"))
    # PyInstaller
    parts.append(section("PyInstaller bootloader (GPL 2.0 with a special exception)",
                         "Tsucchi is packaged with PyInstaller (https://pyinstaller.org).\n"
                         "The PyInstaller bootloader is licensed under the GPL 2.0 with an exception that allows it\n"
                         "to be used in programs under any license; it does not affect the license of Tsucchi."))
    with open(out_path, "w", encoding="utf-8", newline="\n") as fp:
        fp.write("".join(parts))
    print("wrote", out_path, sum(len(x) for x in parts), "chars")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "THIRD_PARTY_NOTICES.txt")
