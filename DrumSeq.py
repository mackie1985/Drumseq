#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tsucchi — Simple Drum Seq
ドラムトラック専用 MIDI シーケンサー (Windows / macOS / Linux)

  起動:  python3 DrumSeq.py   (Python 3.8 以降)

  音の出し方 (メニュー「再生 → 音源」またはツールバーの「音源」)
    * 内蔵ドラム音源 …… pip install numpy sounddevice
    * VST3 / AU プラグイン …… pip install numpy sounddevice pedalboard
    * MIDI出力
        - Windows: 追加インストール不要 (Microsoft GS Wavetable Synth / loopMIDI など)
        - macOS: 追加インストール不要 (仮想ポート「Tsucchi」を GarageBand / Logic / DAW で受け取れます)
        - Linux: pip install python-rtmidi (仮想ポートを FluidSynth / DAW で受け取れます)
  どれも入っていなくても、打ち込み・保存・MIDI書き出しはできます。
  Linux で tkinter が無い場合は  sudo apt install python3-tk  などで入れてください。
"""
import sys, os, json, time, threading, heapq, random, copy, struct, base64, bisect, wave, math
from collections import deque

IS_WIN, IS_MAC = sys.platform == "win32", sys.platform == "darwin"

if IS_WIN:
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

try:
    import numpy as np
except Exception:
    np = None
try:
    import sounddevice as sd
except Exception:          # 未インストール / PortAudio が無い
    sd = None
rtmidi = None
if sys.platform.startswith("linux"):      # macOS は CoreMIDI を直接使う
    try:
        import rtmidi
    except Exception:
        rtmidi = None
_pedalboard = None


def pedalboard():
    """pedalboard は読み込みが重いので必要になってから import する"""
    global _pedalboard
    if _pedalboard is None:
        try:
            import pedalboard as pb
            _pedalboard = pb
        except Exception:
            _pedalboard = False
    return _pedalboard or None


import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

APP = "Tsucchi"
APP_SUB = "Simple Drum Seq"
PPQ = 480
CH = 9
GATE = PPQ // 8
CONFIG = os.path.join(os.path.expanduser("~"), ".tsucchi.json")
OLD_CONFIG = os.path.join(os.path.expanduser("~"), ".drumseq.json")   # 旧名 DrumSeq の設定


def load_config():
    for path in (CONFIG, OLD_CONFIG):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            continue
    return {}


def _lang_default():
    """OS の表示言語が日本語なら日本語、それ以外は英語"""
    if os.environ.get("TSUCCHI_LANG") in ("ja", "en"):
        return os.environ["TSUCCHI_LANG"]
    loc = ""
    try:
        if IS_WIN:
            import ctypes
            return "ja" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x11 else "en"
        if IS_MAC:
            import subprocess
            loc = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                                 text=True, timeout=2).stdout.replace("(", "").replace('"', "").strip()
        if not loc:
            import locale
            loc = locale.getlocale()[0] or ""
        loc = loc or os.environ.get("LC_ALL") or os.environ.get("LANG", "")
    except Exception:
        pass
    return "ja" if loc.lower().lstrip().startswith(("ja", "japanese")) else "en"


LANG = load_config().get("lang") or _lang_default()
if LANG not in ("ja", "en"):
    LANG = "ja"


EN = {
    '1/8 3連': '1/8 triplet',
    '1/16 3連': '1/16 triplet',
    'GM (標準)': 'GM (standard)',
    '音色 %d': 'Sound %d',
    'マップ': 'Map',
    'MIDIファイルではありません': 'Not a MIDI file',
    'SMPTE形式のタイムベースには対応していません': 'SMPTE time division is not supported',
    '壊れたMIDIデータです': 'Corrupted MIDI data',
    'MIDIClientCreate に失敗しました': 'MIDIClientCreate failed',
    'MIDIOutputPortCreate に失敗しました': 'MIDIOutputPortCreate failed',
    'MIDI入力 %d': 'MIDI input %d',
    'MIDI入力ポートを作れませんでした': 'Could not create a MIDI input port',
    '仮想ポートを作れませんでした': 'Could not create the virtual port',
    'Microsoft MIDI マッパー': 'Microsoft MIDI Mapper',
    '仮想ポート「Tsucchi」を作成': 'Create virtual port "Tsucchi"',
    '仮想ポート Tsucchi': 'Virtual port Tsucchi',
    'すべての MIDI 入力': 'All MIDI inputs',
    'MIDI入力': 'MIDI input',
    '4分': '1/4',
    '8分': '1/8',
    '16分': '1/16',
    'pedalboard が見つかりません': 'pedalboard not found',
    '読み込みに時間がかかりすぎたため中止しました': 'Loading took too long and was cancelled',
    'プラグインが読み込み中に異常終了しました (終了コード %s)。\nこのプラグインは Tsucchi では使えないようです。': 'The plugin crashed while loading (exit code %s).\nThis plugin does not seem to work with Tsucchi.',
    '■ 打ち込み (グリッド)\n  クリック / ドラッグ … ノートを置く (置いてある所から始めると消すモード)\n  Shift + クリック … アクセント (ツールバーの「Shift」の値)\n  {g} + クリック … ゴースト (ツールバーの「{g}」の値)\n  右クリック / ドラッグ … 消す\n  ホイール … 上下 / Shift+ホイール … 左右 / {m}ホイール … ズーム (設定メニューで上下と左右を入れ替え可)\n\n■ 編集モード (ツールバー2段目の左のアイコン / P・S キー)\n  鉛筆 (P) … 上の通り打ち込み\n  選択 (S) … 空いた所からドラッグで四角く囲んで選ぶ / Shift+クリックで追加・解除\n             選んだノートをドラッグで移動 (グリッド単位、上下で別の音色へ) / ←→ で1マス移動 / ↑↓ で強弱\n             {m}C コピー → 空いた所をクリック (オレンジの点線が貼り付け位置) → {m}V 貼り付け\n             {m}D で直後に複製 / Delete で削除 / 右クリックでメニュー / {m}A で全ノート\n  消すとき … どちらのモードでも右クリック (ドラッグでまとめて消す)。選択モードでは Delete でも消せます\n\n■ 曲の途中で拍子・テンポを変える (ルーラーを右クリック)\n  「N小節目から拍子を変える…」: 7/8、4/4 (3+3+2)、3/16 3/16 2/16 (並びを小節ごとにくり返す) など\n  「N小節目からテンポを変える…」/「変更を消す」。ルーラーにオレンジで表示されます。\n  ツールバーのテンポ・拍子・まとまり・タップは、黄色いカーソル (再生開始位置) のある区間を変更します。\n\n■ 拍のまとまり (ツールバーの「まとまり」)\n  3+3+2 のように入れると、グリッドとルーラーの拍の線がその区切りになります (空欄で普通の拍)。\n  単位は1小節の長さから自動で決まります: 2/4 に 3+3+2 → 16分音符、4/4 に 3+3+2 → 8分音符、7/8 に 2+2+3 → 8分音符。\n  タップで「まとまり」を判定したときは自動で設定されます。\n\n■ ベロシティ (下のレーン)\n  左の音色名をクリックした行のベロシティを表示。なぞった線の高さに揃う。\n\n■ 小節範囲 (上のルーラー)\n  クリック … 再生開始位置   ドラッグ / Shift+クリック … 範囲選択 (ループ範囲)\n  {m}C / {m}X / {m}V … コピー / 切り取り / 貼り付け(上書き)\n  {m}D … 直後に複製   Delete … 消去\n\n■ 音色の行 (左)\n  クリック … 試聴して選択   「M」… ミュート (再生のみ)   右クリック … 移動・非表示・クリア\n  音色名を上下にドラッグで並べ替え。  キット → 表示する音色… で行の追加/削除\n\n■ 音源 (ツールバー右の「音源」)\n  内蔵ドラム音源 / VST3・AUプラグイン / MIDI出力 を切り替え。\n  VST を読み込むと「エディタ」で音色を設定できます (エディタを閉じると操作に戻ります)。\n  macOS/Linux の MIDI出力は「仮想ポート Tsucchi」を選ぶと GarageBand や DAW から受け取れます。\n  (GarageBand は特別な設定なしで、選んでいるソフトウェア音源トラックが鳴ります)\n\n■ タップテンポ\n  「タップテンポ」ボタン (T キー) を4分音符で叩くとテンポが決まります。\n  MIDI パッドは、タップテンポを1回押して「タップ中」になってから叩いたときだけテンポに使います\n  (2秒あくとタップ終了。ふだんパッドを叩いてもテンポは変わりません)。\n  間隔が急に変わると数え直すので、途中でずれてもすぐ戻ります。2秒あくとやり直し。\n\n■ MIDI パッドで打ち込む (再生 → MIDI入力 でパッドを選ぶ)\n  叩くとその音が鳴ります (「叩いたパッドの音を鳴らす」でオフにできます)。\n  ● 録音 (R キー): 再生しながら叩いた音を記録します。グリッドに合わせて置きます (メニューでオフにもできます)。\n    ループ再生中は重ねて録音できます。もう一度押すか Space で止めます。\n  ステップ録音: 叩くたびにカーソル位置に置いて、グリッド1つ分進みます。同時に叩くと同じ位置 (和音)。\n    → で休符 (1つ進む)、← で戻る、Esc で終了。グリッドの細かさで音符の長さが変わります。\n  ドラムマップで送り先を変えている行は、その番号で入ってきたパッドの行に入ります。\n\n■ 拍子とまとまりの入力\n  「タップ拍子」を押して (または J / F キーをいきなり押しても) 入力を始め、1小節分を\n  J (まとまりの頭) と F (それ以外) で入れます。リズムは関係ありません。\n  手を止めると決定します (タップ拍子 か Enter ですぐ決定、BackSpace で1つ戻す、Esc でやめる)。\n  例: ●・・●・・●・ → 4/4 (3+3+2)、●・・●・・●・・●・ → 3+3+3+2/8、●・●・●・・ → 2+2+3/8\n  1打 = 8分音符 (入力中に Tab で 16分に切替)。2小節以上続けて叩いても、くり返しの1回分になります。\n  MIDI パッドは、タップ拍子を押して入力を始めてから叩いたときだけ使います。\n  登録しなければ、入力中に最初に叩いたパッドが「頭」、ほかのパッドが「・」です。\n  決まったパッドにしたいときは「再生 → MIDI入力」で「頭 ●」「刻み ・」のパッドを登録します。\n\n■ その他\n  Space … 再生 / 停止   Home / Enter … 先頭へ   {m}Z / {m}Y … 元に戻す / やり直し\n  {m}S … 保存   {m}E … MIDI書き出し (ch10 / SMF1)\n  スウィング 50% = ストレート、66% ≒ 3連のハネ\n': '■ Entering notes (grid)\n  Click / drag … place notes (starting on an existing note erases instead)\n  Shift + click … accent (the "Shift" value in the toolbar)\n  {g} + click … ghost note (the "{g}" value in the toolbar)\n  Right-click / drag … erase\n  Wheel … scroll up/down / Shift+wheel … left/right / {m}wheel … zoom (swap directions in Settings)\n\n■ Edit modes (icons at the left of the 2nd toolbar row / P・S keys)\n  Pencil (P) … enter notes as above\n  Select (S) … drag a box from an empty spot to select / Shift+click to add or remove\n             Drag selected notes to move them (by grid, up/down to another sound) / ←→ move 1 step / ↑↓ velocity\n             {m}C copy → click an empty spot (orange dotted line = paste position) → {m}V paste\n             {m}D duplicate right after / Delete to delete / right-click for menu / {m}A all notes\n  Erasing … right-click in either mode (drag to erase many). In Select mode, Delete also works\n\n■ Changing meter / tempo mid-song (right-click the ruler)\n  "Change meter from bar N…": 7/8, 4/4 (3+3+2), 3/16 3/16 2/16 (sequence repeated per bar), etc.\n  "Change tempo from bar N…" / "Remove change". Shown in orange on the ruler.\n  The toolbar tempo, meter, grouping and tap change the section where the yellow cursor (play start) is.\n\n■ Beat grouping (the "Grouping" field)\n  Enter something like 3+3+2 and the beat lines in the grid and ruler follow it (empty = normal beats).\n  The unit follows from the bar length: 3+3+2 in 2/4 → 16ths, 3+3+2 in 4/4 → 8ths, 2+2+3 in 7/8 → 8ths.\n  It is set automatically when you use Tap Meter.\n\n■ Velocity (bottom lane)\n  Shows the velocity of the row whose name you clicked on the left. Draw a line to set them.\n\n■ Bar range (ruler at the top)\n  Click … play start position   Drag / Shift+click … select a range (loop range)\n  {m}C / {m}X / {m}V … copy / cut / paste (overwrite)\n  {m}D … duplicate right after   Delete … clear\n\n■ Sound rows (left)\n  Click … audition and select   "M" … mute (playback only)   Right-click … move / hide / clear\n  Drag a row name up or down to reorder.  Kit → Shown sounds… to add/remove rows\n\n■ Sound source (the "Source" box in the toolbar)\n  Switch between the built-in drum synth / VST3・AU plugins / MIDI output.\n  After loading a VST, use "Editor" to set up its sounds (close the editor to go back).\n  On macOS/Linux, choose MIDI output "Virtual port Tsucchi" to receive it in GarageBand or a DAW.\n  (GarageBand plays the selected software instrument track without any setup)\n\n■ Tap Tempo\n  Tap the "Tap Tempo" button (T key) in quarter notes to set the tempo.\n  MIDI pads only count after you press Tap Tempo once and it shows as active\n  (it ends after 2 seconds without taps; normally hitting pads never changes the tempo).\n  If the interval suddenly changes it starts counting again, so it recovers quickly.\n\n■ Playing with MIDI pads (choose the pad device in Play → MIDI input)\n  Hitting a pad plays its sound (turn off with "Play the pads I hit").\n  ● Rec (R key): records what you play while the song plays, snapped to the grid (can be turned off in the menu).\n    While looping you can keep layering. Press again or Space to stop.\n  Step rec: each hit is placed at the cursor and the cursor moves one grid step. Hits together = same position.\n    → rest (move 1 step), ← back, Esc to finish. The grid size sets the step length.\n  Rows whose output note was changed in the drum map receive pads that send that note number.\n\n■ Entering meter and grouping\n  Press "Tap Meter" (or just press J / F) and enter one bar with\n  J (start of a group) and F (other steps). The rhythm does not matter.\n  Stop to confirm (Tap Meter or Enter confirms at once, BackSpace undoes one, Esc cancels).\n  e.g. ●・・●・・●・ → 4/4 (3+3+2), ●・・●・・●・・●・ → 3+3+3+2/8, ●・●・●・・ → 2+2+3/8\n  1 hit = an 8th note (Tab switches to 16ths). Entering two or more bars counts as one repetition.\n  MIDI pads are only used after you press Tap Meter.\n  Without registered pads, the first pad you hit is the group start "●" and other pads are "・".\n  To fix the pads, register "Group start ●" and "Step ・" pads in Play → MIDI input.\n\n■ Other\n  Space … play / stop   Home / Enter … to start   {m}Z / {m}Y … undo / redo\n  {m}S … save   {m}E … export MIDI (ch10 / SMF1)\n  Swing 50% = straight, 66% ≈ triplet shuffle\n',
    '先頭へ (Home / Enter)': 'To start (Home / Enter)',
    '再生 / 停止 (Space)': 'Play / stop (Space)',
    '全体': 'All',
    'ループ再生 (範囲はルーラーをドラッグで選択)': 'Loop playback (drag on the ruler to choose the range)',
    '● 録音': '● Rec',
    'MIDI パッドでリアルタイム録音 (R キー)。再生しながら叩いた音をグリッドに合わせて記録': 'Record from MIDI pads in real time (R key). Notes you play are snapped to the grid',
    'ステップ録音': 'Step rec',
    'MIDI パッドでステップ録音。叩くたびにカーソル位置に置いてグリッド1つ分進む (→ で休符、← で戻る、同時に叩くと和音)': 'Step recording from MIDI pads. Each hit is placed at the cursor, which moves one grid step (→ rest, ← back, hit together for a chord)',
    'テンポ': 'Tempo',
    'タップテンポ': 'Tap Tempo',
    'タップテンポ (T キー)。4分音符で叩きます。押している間は MIDI パッドでも叩けます': 'Tap tempo (T key). Tap in quarter notes. While active, MIDI pads can tap too',
    '拍子': 'Meter',
    'まとまり': 'Grouping',
    'タップ拍子': 'Tap Meter',
    '拍子とまとまりの入力を始める。J (またはパッド) = まとまりの頭、F = それ以外。手を止めるか、もう一度押すと決定': 'Start entering meter and grouping. J (or pad) = group start, F = others. Stop, or press again, to confirm',
    '小節数': 'Bars',
    'グリッド': 'Grid',
    'スウィング': 'Swing',
    '鉛筆': 'Pencil',
    '鉛筆: 打ち込み (P)': 'Pencil: enter notes (P)',
    '選択': 'Select',
    '選択: 囲んで選ぶ・移動・コピー (S)': 'Select: box select, move, copy (S)',
    'ベロシティ  通常': 'Velocity  Normal',
    '音源': 'Source',
    'エディタ': 'Editor',
    'GMキット': 'GM kit',
    'ズーム': 'Zoom',
    '音色 ／ ノート番号': 'Sound / note',
    '新規': 'New',
    '開く…': 'Open…',
    '上書き保存': 'Save',
    '名前を付けて保存…': 'Save as…',
    'MIDIファイルを読み込み…': 'Import MIDI file…',
    'MIDIファイルに書き出し…': 'Export MIDI file…',
    'オーディオ(WAV)に書き出し…': 'Export audio (WAV)…',
    '終了': 'Quit',
    'ファイル': 'File',
    '元に戻す': 'Undo',
    'やり直し': 'Redo',
    'コピー': 'Copy',
    '切り取り': 'Cut',
    '貼り付け (上書き)': 'Paste (overwrite)',
    '直後に複製': 'Duplicate after',
    '選択範囲を消去': 'Clear selection range',
    '全部選択 (選択モード: 全ノート / それ以外: 全小節)': 'Select all (Select mode: all notes / otherwise: all bars)',
    '選択を解除': 'Deselect',
    '小節を挿入…': 'Insert bars…',
    '選択した小節を削除 (詰める)': 'Delete selected bars (close gap)',
    'ヒューマナイズ (ベロシティを人間らしく)…': 'Humanize (natural velocities)…',
    'ベロシティを一括で増減…': 'Change velocity by amount…',
    '編集': 'Edit',
    '表示する音色…': 'Shown sounds…',
    '音色の並びを初期状態に戻す': 'Reset sound order',
    'ドラムマップを読み込む…': 'Load drum map…',
    'ドラムマップを保存…': 'Save drum map…',
    'ドラムマップを GM に戻す': 'Reset drum map to GM',
    'MIDI書き出しにドラムマップを反映': 'Apply drum map to MIDI export',
    '(行を右クリック →「送るノート番号を変更」で1行ずつ設定)': '(Right-click a row → "Change output note" to set one row at a time)',
    'キット': 'Kit',
    '再生 / 停止': 'Play / stop',
    '先頭へ': 'To start',
    'ループ再生': 'Loop playback',
    '再生位置に自動スクロール': 'Auto-scroll to playhead',
    'スウィングを書き出しに反映': 'Apply swing to exports',
    'オーディオ出力デバイス': 'Audio output device',
    'VST / AU プラグインを読み込む…': 'Load VST / AU plugin…',
    'プラグインのエディタを開く': 'Open plugin editor',
    '再生': 'Play',
    'マウスホイールで上下にスクロール': 'Mouse wheel scrolls up/down',
    'マウスホイールで左右にスクロール': 'Mouse wheel scrolls left/right',
    '(Shift を押しながらだと逆の向き / %sホイールでズーム)': '(Hold Shift for the other direction / %swheel to zoom)',
    'ダークテーマ': 'Dark theme',
    'ライトテーマ': 'Light theme',
    '日本語': '日本語',
    'ボタンの角を丸くする': 'Rounded buttons',
    '設定': 'Settings',
    '操作方法': 'How to use',
    '音源の準備 (インストール状況)': 'Sound setup (installed components)',
    '%s について': 'About %s',
    '%s — %s\n\nドラムトラック専用の MIDI シーケンサー\nhttps://github.com/mackie1985/Drumseq': '%s — %s\n\nA MIDI sequencer just for drum tracks\nhttps://github.com/mackie1985/Drumseq',
    'ヘルプ': 'Help',
    'マウスホイール: %s にスクロール (Shift で逆)': 'Mouse wheel: scroll %s (Shift for the other way)',
    '左右': 'left/right',
    '上下': 'up/down',
    '%d小節目〜%s': 'from bar %d%s',
    ' (拍子の並び)': ' (meter sequence)',
    'オーディオ出力を開けませんでした: %s': 'Could not open audio output: %s',
    '音が出せる環境がありません。「ヘルプ → 音源の準備」を見てください (打ち込みと書き出しはできます)': 'No sound output available. See "Help → Sound setup" (you can still enter notes and export)',
    '内蔵音源/VSTには numpy と sounddevice が必要です。\n\npip install numpy sounddevice': 'The built-in synth and VST need numpy and sounddevice.\n\npip install numpy sounddevice',
    'MIDI出力を開けませんでした (他のソフトが使用中かもしれません)': 'Could not open MIDI output (another app may be using it)',
    '内蔵ドラム音源': 'Built-in drum synth',
    '(音源なし)': '(no sound)',
    'GMキット: ': 'GM kit: ',
    '音源: %s   %s   ドラムマップ: %s': 'Source: %s   %s   Drum map: %s',
    'VST / AU を読み込む…': 'Load VST / AU…',
    '(Linux の MIDI出力には python-rtmidi が必要)': '(MIDI output on Linux needs python-rtmidi)',
    '(numpy と sounddevice が必要)': '(needs numpy and sounddevice)',
    '既定のデバイス': 'Default device',
    'そのデバイスを開けませんでした:\n%s': 'Could not open that device:\n%s',
    'VST3 / AU を使うには次のインストールが必要です:\n\npip install numpy sounddevice pedalboard\n\nインストール後に Tsucchi を起動し直してください。': 'VST3 / AU needs these packages:\n\npip install numpy sounddevice pedalboard\n\nRestart Tsucchi after installing.',
    'VST / AU プラグインを読み込む': 'Load VST / AU plugin',
    '見つかったプラグイン (インストゥルメントを選んでください)': 'Plugins found (choose an instrument)',
    '(標準の場所にプラグインが見つかりませんでした)': '(No plugins found in the standard locations)',
    '読み込む': 'Load',
    'キャンセル': 'Cancel',
    'ファイルから…': 'From file…',
    'プラグインを選択': 'Choose a plugin',
    'プラグイン': 'Plugins',
    'すべて': 'All',
    'フォルダから…': 'From folder…',
    '.vst3 / .component フォルダを選択': 'Choose a .vst3 / .component folder',
    'プラグインを読み込み中… %s  (大きな音源は時間がかかります)': 'Loading plugin… %s  (large instruments take a while)',
    'このプラグインはエフェクトです。インストゥルメント(音源)を選んでください。': 'This plugin is an effect. Please choose an instrument.',
    'プラグインを読み込めませんでした: %s': 'Could not load the plugin: %s',
    'プラグインを読み込めませんでした:\n%s': 'Could not load the plugin:\n%s',
    'VST を読み込みました: %s  (「エディタ」で音色を設定できます)': 'VST loaded: %s  (set up sounds with "Editor")',
    '先に VST / AU プラグインを読み込んでください': 'Load a VST / AU plugin first',
    'エディタはすでに開いています': 'The editor is already open',
    'プラグインのエディタを開きました (開いたまま Tsucchi を操作できます)': 'Plugin editor opened (you can keep using Tsucchi while it is open)',
    'この環境ではエディタを表示できませんでした:\n%s': 'The editor cannot be shown in this environment:\n%s',
    'エディタを閉じました': 'Editor closed',
    'プラグイン「%s」が停止しました (終了コード %s)。\n内蔵ドラム音源に切り替えました。': 'The plugin "%s" stopped (exit code %s).\nSwitched to the built-in drum synth.',
    'タップ: あと%d回 … (4分音符で叩いてください)': 'Tap: %d more … (tap in quarter notes)',
    'タップ: %g BPM (%d回)%s': 'Tap: %g BPM (%d taps)%s',
    '  (間隔が変わったので数え直しました)': '  (interval changed, counting again)',
    '拍子の入力をやめました': 'Meter entry cancelled',
    '・': '・',
    '拍子の入力 [%d分単位・Tabで切替]: %s': 'Meter entry [unit 1/%d, Tab to switch]: %s',
    '(まだ空)': '(empty)',
    '    手を止めると決定 (タップ拍子 / Enter ですぐ決定、BackSpace 1つ戻す、Esc やめる)': '    Stop to confirm (Tap Meter / Enter confirms now, BackSpace undoes one, Esc cancels)',
    '    J (またはパッド) = まとまりの頭   F = それ以外': '    J (or pad) = group start   F = other steps',
    '拍子の入力: 長すぎます (1小節 32 まで)': 'Meter entry: too long (max 32 per bar)',
    '拍子を %s にしました': 'Meter set to %s',
    'ノート %d のパッドを「%s」にしました': 'Pad note %d is now "%s"',
    '頭 ●': 'Group start ●',
    '刻み ・': 'Step ・',
    'パッド: ノート %d (%s) … この音色の行は表示されていません': 'Pad: note %d (%s) … this sound has no visible row',
    'パッド: ノート %d → %s  (強さ %d)': 'Pad: note %d → %s  (velocity %d)',
    '録音中 … %d 音  (%s)': 'Recording … %d notes  (%s)',
    '先に「再生 → MIDI入力」で MIDI 入力 (パッド) を選んでください': 'First choose a MIDI input (pads) in "Play → MIDI input"',
    '● 録音中': '● Recording',
    '録音中: パッドを叩くと記録します。止めるには もう一度「録音」か Space': 'Recording: hit pads to record. Press "Rec" again or Space to stop',
    '録音: %d 音を記録しました (元に戻すは %sZ)': 'Rec: recorded %d notes (undo with %sZ)',
    '録音を止めました': 'Recording stopped',
    'ステップ録音: パッドを叩くとカーソル位置に置いてグリッド1つ分進みます (→ 休符 / ← 戻る / Esc 終了)': 'Step rec: each pad hit is placed at the cursor, which moves one grid step (→ rest / ← back / Esc finish)',
    'ステップ録音を終了しました': 'Step recording finished',
    'ステップ録音: %d小節 %d/%d   (→ 休符 / ← 戻る / Esc 終了)': 'Step rec: bar %d  %d/%d   (→ rest / ← back / Esc finish)',
    'ステップ録音: 最後の小節まで来ました。小節数を増やしてください': 'Step rec: reached the last bar. Add more bars',
    '(Linux では python-rtmidi が必要)': '(On Linux python-rtmidi is required)',
    '使わない': 'None',
    '(MIDI入力が見つかりません)': '(No MIDI inputs found)',
    '叩いたパッドの音を鳴らす': 'Play the pads I hit',
    'リアルタイム録音をグリッドに合わせる': 'Snap real-time recording to the grid',
    ' (今: ノート %d)': ' (now: note %d)',
    '拍子の入力:「頭 ●」にするパッドを登録…': 'Meter entry: register the "Group start ●" pad…',
    '拍子の入力:「刻み ・」にするパッドを登録…': 'Meter entry: register the "Step ・" pad…',
    'パッドの登録を解除': 'Clear pad registration',
    '先に「再生 → MIDI入力」で MIDI 入力を選んでください': 'First choose a MIDI input in "Play → MIDI input"',
    '「%s」にしたいパッドを叩いてください…': 'Hit the pad you want for "%s"…',
    'パッドの登録を解除しました。拍子の入力中は、最初に叩いたパッドが「頭」になります': 'Pad registration cleared. During meter entry, the first pad you hit is the group start',
    'MIDI入力を使わない設定にしました': 'MIDI input turned off',
    'MIDI入力を開けませんでした': 'Could not open the MIDI input',
    'MIDI入力: %s  (パッドで音が鳴ります。録音・ステップ録音で記録、タップテンポ/タップ拍子でタップ)': 'MIDI input: %s  (pads play sounds; use Rec / Step rec to record, Tap Tempo / Tap Meter to tap)',
    '未インストール': 'not installed',
    '内蔵ドラム音源 (numpy, sounddevice): %s\nVST3 / AU (pedalboard): %s\nMIDI出力: %s\n\n入れ方:  pip install numpy sounddevice pedalboard python-rtmidi\n(Linux で sounddevice が動かないときは  sudo apt install libportaudio2)': 'Built-in drum synth (numpy, sounddevice): %s\nVST3 / AU (pedalboard): %s\nMIDI output: %s\n\nInstall:  pip install numpy sounddevice pedalboard python-rtmidi\n(If sounddevice fails on Linux:  sudo apt install libportaudio2)',
    'OK (Windows標準)': 'OK (Windows built-in)',
    '無題': 'Untitled',
    'ベロシティ': 'Velocity',
    'なぞって一括変更': 'Draw to change',
    '鉛筆: クリック/ドラッグで置く (置いてある所から始めると消す)。右クリックで消す': 'Pencil: click/drag to place (starting on a note erases). Right-click to erase',
    '選択: ドラッグで囲んで選ぶ / Shift+クリックで追加 / 選んだノートをドラッグで移動。空いた所をクリックした位置に貼り付け': 'Select: drag a box / Shift+click to add / drag selected notes to move. Paste goes where you clicked an empty spot',
    '%d音を選択中  (%sC コピー / %sV 貼り付け / %sD 複製 / Delete 削除 / ←→ 移動 / ↑↓ 強弱)': '%d notes selected  (%sC copy / %sV paste / %sD duplicate / Delete / ←→ move / ↑↓ velocity)',
    '移動: %+d マス / %+d 行': 'Move: %+d steps / %+d rows',
    '貼り付け位置を決めました。%sV で貼り付け': 'Paste position set. Paste with %sV',
    'ここに貼り付け': 'Paste here',
    '削除': 'Delete',
    'ベロシティをばらつかせる…': 'Randomize velocity…',
    '%d音をコピーしました (貼り付けは空いた所をクリックしてから %sV)': 'Copied %d notes (click an empty spot, then %sV to paste)',
    'ノートがコピーされていません': 'No notes copied',
    'ベロシティ %d〜%d': 'Velocity %d–%d',
    '選択を解除しました': 'Selection cleared',
    '  ｜  ベロシティ %d': '  |  velocity %d',
    '%d小節 %d拍 %03d  ｜  %d/%d  ♩%g  ｜  %s (%d)%s': 'Bar %d beat %d %03d  |  %d/%d  ♩%g  |  %s (%d)%s',
    '%s を移動: 離したところに入ります': 'Moving %s: release to drop it there',
    '%s を %d 行目に移動しました': 'Moved %s to row %d',
    '上へ移動': 'Move up',
    '下へ移動': 'Move down',
    '送るノート番号を変更… (ドラムマップ)': 'Change output note… (drum map)',
    '名前を変更…': 'Rename…',
    'この下に行を追加…': 'Add a row below…',
    'この行をヒューマナイズ…': 'Humanize this row…',
    'この行のノートをクリア (選択範囲 / 全体)': 'Clear notes in this row (selection / all)',
    'この行を非表示': 'Hide this row',
    '送るノート番号': 'Output note',
    '名前': 'Name',
    'GM では「%s」': 'GM: "%s"',
    '割り当てなし': 'Unassigned',
    '0〜127 で入力': 'Enter 0–127',
    '試聴': 'Listen',
    '▲▼で番号を変えると、その番号の音が鳴ります。\n音源 (BFD など) 側で鳴った楽器を確かめながら合わせてください。': 'Changing the number with ▲▼ plays that note.\nMatch it while checking which instrument your sound source (BFD etc.) plays.',
    '音色': 'Sound',
    'カスタム': 'Custom',
    '行の名前': 'Row name',
    'ドラムマップを標準の GM に戻しますか?\n(自分で追加した行の名前と送り先も消えます。ノートは残ります)': 'Reset the drum map to standard GM?\n(Names and outputs of rows you added are removed. Notes are kept)',
    'ドラムマップを GM に戻しました': 'Drum map reset to GM',
    'ドラムマップ': 'Drum map',
    'ドラムマップを保存しました: ': 'Drum map saved: ',
    '保存できませんでした:\n%s': 'Could not save:\n%s',
    '読み込めませんでした:\n%s': 'Could not load:\n%s',
    'ドラムマップ「%s」を読み込みました': 'Drum map "%s" loaded',
    '%s にはノートがあります。行を隠しますか?\n(ノートは残り、書き出しにも含まれます)': '%s has notes. Hide the row anyway?\n(The notes are kept and still exported)',
    '表示する音色': 'Shown sounds',
    '表示する音色を選んでください (複数選択可 / ● はノートあり)': 'Choose the sounds to show (multiple allowed / ● has notes)',
    '少なくとも1つ選んでください': 'Choose at least one',
    '%d小節目から拍子を変える…': 'Change meter from bar %d…',
    '%d小節目からテンポを変える…': 'Change tempo from bar %d…',
    '%d小節目の拍子・テンポの変更を消す': 'Remove meter/tempo change at bar %d',
    'ここから再生': 'Play from here',
    '%d小節目からの拍子\n\n例:  7/8\n      3+3+2+2/8   … まとまり付き (10/8 を 3+3+2+2 で数える)\n      4/4 (3+3+2)   … 4/4 の中のまとまり\n      3/16 3/16 2/16  … この並びを小節ごとにくり返す\n\n次に拍子を変える小節まで続きます。': 'Meter from bar %d\n\nExamples:  7/8\n      3+3+2+2/8   … with grouping (count 10/8 as 3+3+2+2)\n      4/4 (3+3+2)   … grouping inside 4/4\n      3/16 3/16 2/16  … repeat this sequence bar by bar\n\nLasts until the next bar where the meter changes.',
    '拍子は 7/8 や 3/16 3/16 2/16 のように入力してください': 'Enter a meter like 7/8 or 3/16 3/16 2/16',
    '%d/%d は %s では割り切れません': '%d/%d cannot be divided into %s',
    '%d小節目から %s': 'From bar %d: %s',
    '%d小節目からのテンポ (BPM)': 'Tempo from bar %d (BPM)',
    '%d小節目からテンポ %g': 'From bar %d: tempo %g',
    '%d小節目の変更を消しました': 'Removed the change at bar %d',
    '%d〜%d小節を選択中 (ループ範囲)': 'Bars %d–%d selected (loop range)',
    'ベロシティ %d': 'Velocity %d',
    '先に上のルーラー(小節番号)をドラッグして小節範囲を選んでください': 'First drag on the ruler (bar numbers) to select a range of bars',
    '%d小節分をコピーしました (%d音)': 'Copied %d bars (%d notes)',
    'クリップボードが空です': 'The clipboard is empty',
    '%d小節目に貼り付けました': 'Pasted at bar %d',
    '%d小節目の前に挿入する小節数': 'Number of bars to insert before bar %d',
    '全小節は削除できません': 'You cannot delete all bars',
    '選んだ %d 音': '%d selected notes',
    '選択範囲 (%d〜%d小節)': 'Selected range (bars %d–%d)',
    '曲全体': 'Whole song',
    'ヒューマナイズ: 対象のノートがありません': 'Humanize: no notes to change',
    'ヒューマナイズ (ベロシティ)': 'Humanize (velocity)',
    '対象: %s': 'Target: %s',
    'ばらつき = 強さを ± どのくらい揺らすか / 拍の頭の強調 = まとまりの頭を強く、それ以外を弱く': 'Variation = how much to vary the velocity ± / Beat accent = louder group starts, softer others',
    'ばらつき ±': 'Variation ±',
    '拍の頭の強調': 'Beat accent',
    '%s (%d音)': '%s (%d notes)',
    'ヒューマナイズしました (%s)。元に戻すは %sZ': 'Humanized (%s). Undo with %sZ',
    '振り直す': 'Reroll',
    '▶ 再生 / 停止': '▶ Play / stop',
    'この行にはノートがありません': 'This row has no notes',
    '選んだ %d音のベロシティに足す値 (マイナス可)': 'Amount to add to the velocity of the %d selected notes (negative allowed)',
    '表示中の行「%s」のベロシティに足す値 (マイナス可)\n(選択範囲、なければ全体)': 'Amount to add to the velocity of row "%s" (negative allowed)\n(selection range, or the whole song)',
    '拍子の並びを %d/%d だけにしました': 'Meter sequence reduced to %d/%d',
    'まとまりは 3+3+2 のように数字を + でつないで入力してください': 'Enter the grouping as numbers joined with +, like 3+3+2',
    'まとまりが大きすぎます (合計32まで)': 'Grouping too large (32 total at most)',
    '拍子を %s/%d にしました (%d分音符のまとまり)。16分のまとまりにしたいときは分母を16に': 'Meter set to %s/%d (groups of 1/%d notes). For 16th-note groups, set the denominator to 16',
    '拍子の並び (3/16 3/16 2/16 など) の区間には、まとまりは設定できません': 'Grouping cannot be set in a section with a meter sequence (3/16 3/16 2/16 etc.)',
    '2分': '1/2',
    '32分': '1/32',
    '拍のまとまり: %s (%s音符単位)。グリッドの拍の線がこの区切りになります': 'Beat grouping: %s (%s-note units). The grid beat lines follow these groups',
    '音源がありません。「ヘルプ → 音源の準備」を見てください': 'No sound source. See "Help → Sound setup"',
    'オーディオエラー: %s': 'Audio error: %s',
    '変更を保存しますか?': 'Save changes?',
    'プロジェクトの VST を読み込みました: %s': 'Loaded the project VST: %s',
    'プロジェクトの VST を読み込めませんでした: %s': 'Could not load the project VST: %s',
    'Tsucchi プロジェクト': 'Tsucchi project',
    'MIDIファイル': 'MIDI file',
    '開きました: ': 'Opened: ',
    '開けませんでした:\n%s': 'Could not open:\n%s',
    'エディタを開いている間は音色の設定を保存できません (閉じてから保存してください)': 'Sound settings cannot be saved while the editor is open (close it, then save)',
    '保存しました: ': 'Saved: ',
    'MIDIファイルを書き出しました: ': 'MIDI file exported: ',
    '書き出せませんでした:\n%s': 'Could not export:\n%s',
    'WAV書き出しには numpy が必要です。\n\npip install numpy': 'WAV export needs numpy.\n\npip install numpy',
    'WAVファイル': 'WAV file',
    'MIDI出力中のため、内蔵ドラム音源で書き出します': 'Exporting with the built-in drum synth because MIDI output is selected',
    'WAV書き出し中… %d%%': 'Exporting WAV… %d%%',
    'WAVを書き出しました: ': 'WAV exported: ',
    'チャンネル10にノートがありません。\n全チャンネルのノートをドラムとして読み込みますか?': 'There are no notes on channel 10.\nImport notes from all channels as drums?',
    '読み込みました: %s (%d音)': 'Imported: %s (%d notes)',
    '切り替えるには Tsucchi を再起動します。今すぐ再起動しますか?\n(あとで起動し直しても切り替わります)\n\nRestart Tsucchi now to apply?': 'Tsucchi needs to restart to apply this. Restart now?\n(It will also apply the next time you start it)\n\n今すぐ再起動しますか?',
}


def tr(s):
    """画面の文字。英語版では EN の表で置き換える"""
    return EN.get(s, s) if LANG == "en" else s



GM = {27: "High Q", 28: "Slap", 29: "Scratch Push", 30: "Scratch Pull", 31: "Sticks",
      32: "Square Click", 33: "Metronome Click", 34: "Metronome Bell",
      35: "Acoustic Bass Drum", 36: "Bass Drum 1", 37: "Side Stick", 38: "Acoustic Snare",
      39: "Hand Clap", 40: "Electric Snare", 41: "Low Floor Tom", 42: "Closed Hi-Hat",
      43: "High Floor Tom", 44: "Pedal Hi-Hat", 45: "Low Tom", 46: "Open Hi-Hat",
      47: "Low-Mid Tom", 48: "Hi-Mid Tom", 49: "Crash Cymbal 1", 50: "High Tom",
      51: "Ride Cymbal 1", 52: "Chinese Cymbal", 53: "Ride Bell", 54: "Tambourine",
      55: "Splash Cymbal", 56: "Cowbell", 57: "Crash Cymbal 2", 58: "Vibraslap",
      59: "Ride Cymbal 2", 60: "Hi Bongo", 61: "Low Bongo", 62: "Mute Hi Conga",
      63: "Open Hi Conga", 64: "Low Conga", 65: "High Timbale", 66: "Low Timbale",
      67: "High Agogo", 68: "Low Agogo", 69: "Cabasa", 70: "Maracas", 71: "Short Whistle",
      72: "Long Whistle", 73: "Short Guiro", 74: "Long Guiro", 75: "Claves",
      76: "Hi Wood Block", 77: "Low Wood Block", 78: "Mute Cuica", 79: "Open Cuica",
      80: "Mute Triangle", 81: "Open Triangle", 82: "Shaker", 83: "Jingle Bell",
      84: "Bell Tree", 85: "Castanets", 86: "Mute Surdo", 87: "Open Surdo"}
JP = {35: "バスドラム2", 36: "バスドラム", 37: "サイドスティック", 38: "スネア", 39: "クラップ",
      40: "スネア2", 41: "フロアタム低", 42: "クローズHH", 43: "フロアタム高", 44: "ペダルHH",
      45: "ロータム", 46: "オープンHH", 47: "ミッドタム低", 48: "ミッドタム高", 49: "クラッシュ1",
      50: "ハイタム", 51: "ライド", 52: "チャイナ", 53: "ライドベル", 54: "タンバリン",
      55: "スプラッシュ", 56: "カウベル", 57: "クラッシュ2", 59: "ライド2", 70: "マラカス",
      75: "クラベス", 82: "シェイカー"}
DEFAULT_ROWS = [49, 57, 55, 51, 53, 46, 44, 42, 50, 48, 47, 45, 43, 41, 39, 37, 38, 36]
KITS = [("Standard", 0), ("Room", 8), ("Power", 16), ("Electronic", 24), ("TR-808", 25),
        ("Jazz", 32), ("Brush", 40), ("Orchestra", 48)]
GRIDS = [("1/4", 4), ("1/8", 8), (tr("1/8 3連"), 12), ("1/16", 16), (tr("1/16 3連"), 24), ("1/32", 32)]
DENS = [2, 4, 8, 16]

# ツールバーのアイコン (36px の PNG。通常の画面では半分の大きさにして使う)
ICONS = {
    "pencil": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAACwklEQVR42u2Xz2vTYBzGv++bTLo5tnYrruphHbvpSd0QPQtD8Dr/BvH/EEGP4kWPu0jvCiLa69yGKEyE4tgy2iTN72RtE5P2fTysBRnrNnFpPfQ55dAknzzf7/PylGikkUZKV2wQLwHAiIgTERhjYmhfC4ADkIZuOwDWdYWIiEqlkuQ4/gNVtx91IXm/e+UURkOMMRARWVZwjTitCiFWJ6emrke29ZgxJgDIRCRSH0/vulqt37Xc4KtuOL8arRgHzRiqbqu7u7uZP8GPEz8vGMaY2NnR5wzLey5J4lscx99nZnMXPM9vMMaEEOLtwsJCBEDqOZiqM4qi5Ew7WAcA3XBfEBHVTedVFAOmHQjTNJe7v5cGAmPY/kYjTFDTzCjuAFrdeU1EVDfcNVUz94GtsZNGdc4wwUYzTFBVjUTVLdQ0M447gKbbL0ulklQ13Bun7U5P0r/sjKIoufHJ3PuLE+PLruu2OedyN2VSs9mKLhdm78zkC8nVudkSAPkshyI/bxgiIiFEO5vNZgzL+0yCr5UPY945y/PlNGByuZzcbIWbUSu4Pz8/7wJgZ00WTwsmbLgrXRj+NzHnA4D5qxOZ/08wpwINGubEpe6eM0zTtCKXM28GAdPXIQCMcy4YYx0i+eGlfPa253lR2jDHAvUiuvlzc9oLDt7FcfJRqztPC4V8BkCSJkzfYqVpbtG0/K04EXC9Zr1SURZ1w3nWAVDTrLARJjBsf0NRlNzR6pFG5WSqai7Z7kGrbnpt0/bh+E2nUlEWtbr9BAAMO1jf3t6eSQOG9U+WemtyeupDO0mynHPGGbeiMFzJTGTuHfjOWrFY1FIZUx+nJCKi/X112fYajmY4nbYAVN36dLSuDrKoy4f1Ql1y3EZLN50vQRDkAYyltjOnqVwuy0REe3u1mz8U5cpQnDmpvA8d5mj6Rn/0RzpGvwFmRqjJXF3nlwAAAABJRU5ErkJggg==",
    "select": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAADu0lEQVR42u2Yv28jRRTH33dm1rG9a8frOLlLgi4pUEQBxRUpEAVCFGmQkJCgoUGI6GhOoqCko+GoKE+RQEJCCP6ECAUJXXmpUqVB1gY7TvzbXnvXP3bmUdxaSgEkF23iFIw0xe7Orj77ne+bN2+I/m+JNAYzi7uHdQtQ6hIAAGDP81ylsvcAHDOzBKBvCuhKf5xKFS1I+u3k5PRtAJqZ1VyBLGs8YkahUCweVKv1zwBEh4eH1jw8AyIiz/Pc07Nms9Hqcc8fcbVa342fy7koNBurteYwDCJnMb931ug+iqdPzsBvG4iEENBai2A41DnHeVqrt5/GBhdJReB1PgJjjOx2O7rouo9q5+09ABqASQLqWtECgIhINpvNqFhc2m21fVk/r3wBwGdmAcDcpkIXwVS73Ypsx/l0aWXtwPM8N1ZKzgVoBtVqNaZ2Nrudcdz9o6Mjd2b2uQC9gBJWp9OJMun09isbrx6Uy5WH111AE8tNQgjV63W1kuJh3i0cnJycbgOImNmaC1AMJfv9viZm187n92Oo6csolXj2FkLIMAwMMbtZJ79fqdU/ipVScwF6ASVFGIZGm8gtLLq//lWt7151+tQN5D8mIiOEoGg6nQ4GPjs5Z69Wa2oAP9wqEDOTUgrZbFYyEwEkjTEEIWjl/tL3p+ettzgqPl5boxERMQC+MSBmZqUUomja8/v95wxIEDETgYzhQR/Gdpw3hn7zA2D5pzjNJAcUTw0hziOzewvpDJEef1IqlaqXLKgmMVMzs1FKIZVKIQZjAIiiyNi2vTgam2/icRYzi4s98ShjZmNZllhIp/VkOvlYEPZc14UxRgshZLfbNelM+sNqtfEaEUUzNWY9USCttUmnM1II2Rn2/XfW7y//bAx/NxwGY6UUiIiM1iZr2wsM82VsWtzISs1EUT6fFwDawcDfWV9feVYul9Pr68vH4Tj8JZfLC2OMJiI58H1Wynq/1+stEZF5mR3llYBs29bE7EbR9M9Bv7/z4MHac2ZWm5ubE2aG5OhJEASREEIAwGQyMYuLhVJ/MHocqyQSBRoO2YHAH+e1ypsbG2uHcW0WxZ7A6urq8WQ8eubkcmBmDUD4A9+kUqnP4z2SvqpK4pLQjEM77IyDpfe2trYa/1AoAgAb6K+NNrN39GQ8ppVS4Z5KZb+Kx8kbK4v+rcSunNZ/DyeGB8GU683uqNMd/litnu8wM5KsTP4T5mJ9dnbWeNcPJpV6s/ttrdZ6/S4cRkjP89yL13fi1ISZ1Z05vkncK/NufwNXpDT+/lLh9wAAAABJRU5ErkJggg==",
    "to_start": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAADZUlEQVR42u2Xv2scRxTH33szu3t7q1ut7k5yzglyoWBiUOHCsZuoVmJInaRMGqXyX+CgIirSBOKkUmVSBMKR2sa9CTiuBcFE2BKxjE63e7q9n9qdmZciJxDmctKeLhdD9GAYWHa/fN533tuZAbiIi/g/BTPL1wZOQBOr1ap4UxKk097BYRkgIu/u7rqW490hIldrbVzXo3738MdKpfKcmQkRTVa3EVEBAO7VopXK/NzjYRpyhIYLgN+USgH0+wo8V8Je2/oVAJ4PS2SUK4hoEFHt7x++azt4v9NLXES8MSwxGiHEhs1BGB6qOG72D+OeIuIkS60ws0BEs7m5adXq8V0U8DSY9T8gguifvpOnrKdERAkAMJjxjDACETUA6Fev6rfsnHMv73m3ojDkuHOkmVGOBTROBwEAIaLe3t6e9YvzXxPgl0JIKwrrCgCPE4N/HehE0epa2PwIAb+byXtXG40GGNMzRCSZWZ+mIyfVyoiodnZ2Lue94FvHcT5N0xTCMNREJIiIzqonJ+QK7NebnwuEDdfzLjeiyCAiEFHmH+BYQFtbWwIANCKqP2u1q47MfT/jeautVgsaUaTHATm17UfF8vJysr6+LutRfNex3N9yudxqFEUqTVM+D8wYDkkEAHj5cn/VzXsbtuPcaLdbEPd6Gokm0iCZHNKoEJgRhHgPEK+nKgWllAZEmlS3ZhISDAYQ+e23yvfacXhNa/3Q931h2zYyGzV1oBPdZS8uLv5Rnivc7h/1PyOivWKxJJnZMLOZOhAAaGYmZqaFUvBzLY7eb7c793O5HLmuS8aM79bYaz/YwQ0zi2tXruzNl/wvVJJ8aIx5Vi7PSwAAY4yZGtAJMD3Y2eWlS6VHzcbBzU6nvWFZdlooFMgYo5mZpwY0gGJEVMwslpaWmqW5wlcqSVaU0k+KxZIQQqAxRk8NaJhblUr5yS/Vn1a63dYd27abQRAIANDGjHaLzlC8+sTMGdyitbW1tFwMfugm3Zv9/tHDfD5vO7aFzKwyAyEiAkDg+75w3bzj+64wRltZiv74sPbOwsKzcrFwO1XpJyrpR4RYyrx1dDqddNbKP4hbzYJOtWYAIaVzcPwryriMx0eU6u8vXjwtODMfD54xwH97DRLnPny9Ns59UVz/W+fNuChexEVMI/4CQ5nSBnt4lXEAAAAASUVORK5CYII=",
    "play": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAABr0lEQVR42u2XsYoUQRRFz61q7ZFNnBlYmRZjP0EEM7/EDxDEwMTARBBEDPwAU/0BMdBMcxMxEEOdRNnFzBm66xrYq8PuION2dTvB3LC7oU+9U+8VBbvs0i2x5+97jbYFLAJU49HtajK6C4T2eXEMMkvCppURHhdR9y9OyrfVtLwO1IBbYA0JBIClOiUapKuyXs/Go6eXpucqoFkBGxDIFhBtFgbHwI1kv5tNypvAmRass8Zwyj2lZGpgPyo8qcblm1waQ4fFFAYnu1HQlVwaQ4ZREG1SLo0hY3Nk0Rgyj5HOGgP9TPRTa+wD6F80Dgq0ViPWq9mkfFZNz15uq6ShgX4fPzYESRLXhGZrDm2KAWASQJBisr8n+9H8YPGg3Us6ej8EkIEk/eoqOz0n+N782/Ljip10wm9PMA0Q26q8l9OdL4fLlyv/bNbB9AF0Qs/5gx8PP8ByZb/Wf+2AvvXM/xzIzUYtOZCeZuMZ8T/15AIy0OTQkwOoAYogKYeeTkCSUhAxmcNkP86hpxNQsss68SJE3/r8dfEph55OubC3t39sIYLtuL0G2L6r9C67HOUnolL55DjcOgEAAAAASUVORK5CYII=",
    "stop": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAABNElEQVR42u2WPU7DQBSEZ96af+FEcoe4BE2OQMMpEOeg4gx0XIBcgGPQc4DQgFIgIRLsNxQ4KAXE9jr8CO1I263mfd43631AUlLS94od9oWetbxePwbdRta3GAGoKLC/rZ0zQQMAkNQKkqQACIDj1ceTp/ndwjMGiAB4mOdDD7MbCzb62qb5s+R6dLPj+4fn29r70/ZlK2wCgNLD/DQEG5WuGSNzJKEMRAH3CwAnq1qXNZpBQ4lew2SRB0QBgrT3YRsdMrJss68lV9U79W0DvK4ba3/tx5iAElACSkAJKBJIa6rX6JN1eIOqHtNjBcAEbfQ5IQdAUdcunxq5RSLELCM2CdDAy6ZHli2A/WCwe4TMzynkrvdJskOLZAaX42oyfRkvPP/NkL9sxB7h5lKWkpKSflVv58RfP2fnGPMAAAAASUVORK5CYII=",
    "loop": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAAFoklEQVR42u1XTYgcxxX+XlV3T0/P7OxOtGijlXbli+M/bCJZ8ilggsGK8kPIweCDfTIEnwRKfLAxQYeccoqvOQQSCCRe8M3IWJiMIASLRIRE3iSODF5rvNM9mp6en57+m+6ufj7sjLxej3ZX0cqEoAfFdNNTr7736r3vqwLu233baUzMLP73YO0TlHavgbiuO+d5wVEi+pCZJRGpe7LQBWbBzJKZtR1D8uQbALTbvcdHUbzZbNqnJ5nSDjLtNFmU9rNFDWbNtm9+Z5wV7Hq+tx9Q2n6BXL58WRJRDiAHAC+KVjhVD6fJ+Cki0pVSbBgGdEO/JiE/BPDxt4nGm7b7WJYpLgpVr9Rq7zab9hki+iszaxN/X7B9RUpExVb620t6qfqiUvmPmPmbplm2dF0DiADe+r9SOcIwVJqUH43T9C0ieqJarf7A9/2sXC7rIOqHvn9mdXV5JijaA4wkInXlypXagw89/hNm9XKlUl2K4whxHBcAFBFJAGLbnAyAMAxDWlYFSRIjSRIIIaBUXpTLlgBRPxj6zx4/vnx1e8C7ApqC2djYPFGr1389N2ed8Lo9KKUy0zR1y7KQ5zmC0ShmYExEDLAol615o1RClqYIgqAgIhDRLcBFURTlclkAGEVB8MOVlSON7aBot226ccM+VZ2vXdI1ve77g6RctkwhJeI4+gCMtwzTfD9R43+rQAbAEJpWl6TnjwkUJwTJ70KIb6ks04otf3LiG8wMy7KCPMv+nKXRC8vLyx4AbAU1u5NoY6O/0Hb71wd+xJv2zSSIMnY9/z8db3h22tJ7c9Dgx8zM/WHILcct7HY37w2CuOV0zzWbg69N1voCYc5iT0lErJeyc0uLCw+GYZjX64dKSRz/ru+1Tx8+NP8OEakp51y4cEFMg5gMycwGM1OSpC1vEJyP4vh8dW6OAMj6fMUE87Orqwu9raR8Xj+7cQ3Zdu94t+f/bOCHvZvu4IOrV69ad0Nsrbb7m6Efep3e8Bc3bPfUfvnsS/Zpt3vso83NlTvRox3B6cws/u44lU6nc+SuWLnRaGjb3w+I7bXdAtuTh7BFeTyzA+4wwMl6BKC4K39ra2ty65fl9PleHD323Pu26z4zGIV/stvdP/y3ftbX1w0AaNrtnw5H4WWn0/u+4ziVfZfApGVly3FfzRSz1x9xkjK3nO65btd/xLY7ZyeFKmc5nXJLo/F5Nzab9tPdnp8NRzGnOXOr3b14u1r6UgsTUQoAjtP9o+9HvSzP5nq9ngT4l6ZVxjgf/5aI3plRG9P5xaTuCmY2XG/4mhDi9TzPRZqmsabpZSr490SUzyJY2nnEeOiRJ86VzNL3xklyjIhWAZhFUQAAa7pOgqiV5+qiYvVmzSpdq9Vq7naHG/3+gpmob0hdOyuEfN40zYeHw0EBoFhaWtTajvurY0cPv7xTVGcBEgDYcTpnDNN62zRNORj0WQhB24SRNU2jarWKLMswTsZDxcV1AMEtlgce1XR9sWJZiKII43GSWlbF0DQdQRi8sbx06PzaGsvnnpvdaTRLVD/5pHVybn7hElAcSpJECSFkURTQdR2mWcZo5ANABkA3zTKkFNP5SJIERVHkAMiyLKkbBtLx+J9RHP382JHDb94uMzO1jIgKZtYeeODo38LR8CyI+qZpSqVUbhgG8jx3RoH/tpAyqM3P6/V6HVLK7Q5Qq9WwsLCgSalxrtT7URi99N6liycnYORe2nW744dGRHmzaZ+u1GrvqjyvG0aJwyhsHP364jOe560I3TyVZ/nJLE2fgiCdGawJAU3Trgkp/qGy4i+Li7V/7Txf3RXFT1r2tOv53Sxnth3vjTshxm3qfyCycwvU5mbnRBDGoX3TewUA1tfXjekVaG1tbXrtmQ6t0dhdrw4E1PWP7adt233yQKTgq7oGf+WgDqwW7tv/k30GB7/ZutTqsukAAAAASUVORK5CYII=",
}
# ライトテーマ用 (暗い色の記号)
ICONS_LIGHT = {
    "pencil": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAAB4UlEQVR42u3YvWsUQRjH8c/enXpWiWK0NGAVCxs5xKAIKRTF2sbGwoCFrY2NpYW9hY2FndiIqIgEW8XgS+HfoIUogkI02TubZ2GRO2+P7Kwn3MDA7syyz3d+M8/Lbnbw0JJpai1T1mZAM6D/BShDu4q9TgMLzpBH/2cKZdH7AdLGeVwJm62mgAqQQfTDuIH3eFSCbDWxZa0wBsu4jSXsjLGPuBvXeWqFCpgDuBWKfAiY7zH3GBuxfYOUChUwe/AQx9DFRfzAagDcqfKyTo0wz9DDT1wNqFXsxim8K3lcEqBhMFvYhU1cxi9cwpEYy8a9tD2/d6FOmGKB7TgvxwPkfsz1U8ShcTDivotXuBdzeYozVBWmg9c4i6+l2FRrpJ4U5kzAtKrCTAK0HZh+3dm+MZgqQI3CjAMqSodFPG0C5m9A5dLhQqSDjdQwo4AKF53DE6zhZsSVzZQww+JQEdoX8QBHoy/Hs9dCqW4KmFFAA+yL4irH/jDeC4WuRwQ+VzfMMKCimlvHSTzHfHjZy1DkW6SDL3XDQDbi274d6vTC3efC+Aus/KFmI59BeenQno4a52143I5J08F2tswQt17HCXzC51TKVM32W6HGm5TbNGku65eidlKYSeqhPrOfDdPRfgPBhZjTZGW6MAAAAABJRU5ErkJggg==",
    "select": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAACRUlEQVR42s2YPWsVQRSGn5nZqIjBXD9qC0G0sEhxCyuxshQEbSwUMcbGzr8gaGcpkVgECfoTVETFMpYWaWwEW4M2ftzdWZt34LAEstk7e/cuDHfvMMM8854z55xZd+r0Oebp8czZ0xbIzQq+7SI1EGcB5VsoAzACzgoqzINCC8Bb4CJQAcXQQH+AJeAdcAcoBTkYUAD+6vcZsAJM+jCf3+fYWuqsAasyXzC+NvM4lI5/BTxVq9SX5QR2cU4Ltar3u2aDcahIHWS+FWAdWMwRq3wGhUvgtk7gaNpY5TOZfQKMgdeCqrpC5UoFC1JqLKWWuwbQnLmpEMSyoMZdAmjuZBkENZL5xjJnMWQ9FOTYCeq6lCqGLNC8gXql0NDKfH1k7doEx4n+r8mUz4dQyMlsQYocUP+62mGt6/pWqNYiP4EtAaW+pNp54CrwwiTrbEB1o6q0fbeA73vMjzlNFgWSdp+UiMBR4JEJmL7RsvtQNNn+hhzWmXQRgWuqwUszJ7apBHwHmADsAJeATeCJqklnxhwEHhjleonUpcb/AC4Dn4BDwDbw0qiWnPkKcNyYNytQSgdfBbOlA/FPiz02wMmXTgD3BedzAx0BPgIXgM+mOEu735ZizpS0EbhnypFWKoWlYyfbmmsT+GUSaDNNfANu6j35zqJO2hspms2pf+tu5howGEXeqxWmaNsQzG7zps5lbrfI2giOD4EzUnMD+NLnraPew+kBPig97JhSpN7PTSR3tq8Ek/ylmsW9rI1py3n6glZPM/k/4ZCSXXUnasoAAAAASUVORK5CYII=",
    "to_start": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAAB+klEQVR42u2YvS4FQRiGn9lZRCEkOo2CCJ3CT0PtJ1Gj5AJcAZ1C6ecCREVcAFETCe5AJLrTSCQ6YWdX80omHOec2XN2kZxJJrOZTb555/3e72fXDA6N8ZdGxB8bbUD/DlAc+N4BWZNnGhHh8gBKCvBI+hOYnwAZsdANbGhNZewIePQMh3ojkf1Z4KqajVoMdQM7X/auBcjkYCUBhoFD2Z6odrFaos6AJxl61foWqBWrAzuATeAOmAGemxF17D03yoyVThwwDexpzbQXlxX2xgPTC+wDlwKTaN82E/Z5ROuABWAXGNG7VO9dGYkx0kyAAeAYOBMYF3pO1AJWUs01iXbF27OtztT1RJuIiX1gzsvmtuxa9qbLbAK3ApMoimyRtaxaFCEA20pu1AvlIhkymqPAuAemZekj1FAqt+wBY8C5XGRaVYjz3qwTeAAWgVWg8iXiSgfkvPxzAkyqaPo5qfSO0c81FWAdmAfuPYGnv9HCOmkoBi6AKUXgu9cZZmX31JncZIEXYEtN2I0nevcbTb7P1o1AbQikbYStqIED/JkFsBXJbQdy47mis2aKiOokwT7drEtrR6DoP+vevVLEsrrF/jyl411tRI9XMJ88FkJTBMCpOoIl7X2zY0r+2WDriTsOFH3W5IfiJ1sm74diWgBLaftnQxtQkeMDhDWBvYcuYf4AAAAASUVORK5CYII=",
    "loop": "iVBORw0KGgoAAAANSUhEUgAAACQAAAAkCAYAAADhAJiYAAADYUlEQVR42u2Y26sNURzHPzOz93YQ5xyXPLgT4UgIT8qDHLklD0rKk5InuZVHD/4ASinKi0vyIC/KtYM8ECJ3OREdUoTouO49M16+U79Ws2fPnI7jFKtWs2fWzG99f7fv77e2N37ydPrT8Oln458E5BXZpy8AxUCUd6++ADQEmCZQwZ8E5GuDkjMDswYwAbgEzAdCvdNrgDwJ9KRxCNScGWot1rujNc8JVC0LVKkAkMBsCjBWrlgAlAUA4D7wFHgB/ATatNYKnAeWAre0d60ngHxpXANGARuANcBsYFCdb0KgEzgFzJJC1TygvAZMHUj4UGA7sFmgMC4LHNdXnRiyI8m2T0A7cNso3NBCCZg5wGFdkw3LEuQD3+WaWPfNDgAbq8nmrUAHsBq4bEGVMtwUAvOACxLwA2gSmAdyx3XgCdBtlGgT+OXAQu0RG4v5Ji53SdYH3cdpLvN0bQZuAlNkgQHAM2CrQIY54m8TcNAhyKqAHJPrPOsyv46rYmCLwNQE5pjS9qzhkyR+PDMDoKLfb4Btmslak+LnowsGIGgZNjKN6j3gpT6aCzyXv7sFJDJcE6d8n1ivE7ihOREYB+wHDgDvXDB5sgxgjAB2uRlRgEhDYKCy9W3WB6UcZPja3EcUL6xV/f6qaS1cCFBsUjnNNT1pQ7xGshoxdehwUuA8L1KIozxK+RnalIHFwDXguAESFrRKRWB2AFeAlcBgQy80yrKKrjuBI8qMmeKML0r9V/UEmg4xMOVlkWRNAtaLOE+a0Mi00C8J6VDaVyV4L/AQWKtnoaEI38zYFOMKsBu4aMoMwAmte1kxlGTVFmCF0n2QXGf5qR04JA3vA+8dLVuAqcAyYJ3pFiOl/kHgqClPdXko0W4pcMYwtpdCmsn4rHJia9kMYIRj8SQM9om1g3pB7hJjkg1zVa+GO9mF02aU68RRzVgc4BGwR1bNJFc/pV8pAXdk8k+mU0Qse0YWKTcg3FjdwEYpeNJYphBTJz3vLbnvvNqPWK3GKrWv87RRWgt7T53C45T+ip6UDhfUWbnvgQR3aZ7OeUiM8vJX1qnDgloCfFNdCxWkgdOCJDM5Dvmm8ucuO41KRwLqrjrAbvO8XiwULcCFTx01aXu1tzbtjYNiZDrDPzpKBd6N4P//Q39//AblnPU0/E649QAAAABJRU5ErkJggg==",
}



def nname(n):
    if LANG == "en":
        return GM.get(n, "Note %d" % n)
    return JP.get(n, GM.get(n, "Note %d" % n))


def ncolor(n):
    c = _ncolor(n)
    return blend(c, "#000000", 0.22) if THEME == "light" else c


def _ncolor(n):
    if n >= 128:
        return "#c38fff"
    if n in (35, 36):
        return "#ff5c5c"
    if n in (37, 38, 39, 40):
        return "#ffa53d"
    if n in (42, 44, 46):
        return "#f2d648"
    if n in (41, 43, 45, 47, 48, 50):
        return "#5cd68f"
    if n in (49, 51, 52, 53, 55, 57, 59):
        return "#55c4f5"
    return "#c38fff"


def blend(c1, c2, a):
    p = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    x, y = p(c1), p(c2)
    return "#%02x%02x%02x" % tuple(int(x[i] + (y[i] - x[i]) * a) for i in range(3))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def save_config(c):
    try:
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# ================================================================ データ
class Song:
    """曲のデータ。拍子とテンポは小節ごとに変えられる。
    meters = {小節: {"seq": [(分子, 分母), ...], "grouping": [...]}}  seq は次の変更までくり返す並び
    tempos = {小節: BPM}   (どちらも 0 小節目は必ずある)
    num / den / tempo / grouping は focus_bar (カーソルのある小節) を含む区間の値として読み書きできる"""

    def __init__(self):
        self.meters = {0: {"seq": [(4, 4)], "grouping": []}}
        self.tempos = {0: 120.0}
        self._measures = 16
        self._bars = None
        self.focus_bar = 0
        self.rows = list(DEFAULT_ROWS)
        self.kit = 0
        self.swing = 50
        self.swing_unit = 16
        self.notes = {}          # note -> {tick: velocity}
        self.mute = set()
        self.rev = 0             # 変更のたびに増える (再生側のキャッシュ更新用)
        self.vst = None          # {"path":..., "state": base64}
        self.outmap = {}         # 行 -> 実際に送るノート番号 (ドラムマップ)。無ければ行の番号そのまま
        self.names = {}          # 行 -> 表示名 (自分で付けた名前)
        self.map_name = tr("GM (標準)")

    # ---- 小節・拍子・テンポ
    @property
    def measures(self):
        return self._measures

    @measures.setter
    def measures(self, v):
        self._measures = max(1, int(v))
        self._bars = None

    def touch_meter(self):
        self._bars = None
        self.rev += 1

    def meter_key(self, bar):
        return max(k for k in self.meters if k <= max(0, bar))

    def meter_of(self, bar):
        """(分子, 分母, まとまり) 。まとまりは拍子が1種類の区間だけ"""
        k = self.meter_key(bar)
        e = self.meters[k]
        seq = e["seq"]
        num, den = seq[(bar - k) % len(seq)]
        return num, den, (list(e.get("grouping") or []) if len(seq) == 1 else [])

    def bar_len(self, bar):
        num, den, _ = self.meter_of(bar)
        return PPQ * 4 * num // den

    def bars(self):
        """各小節の頭の tick (小節数+1 個。最後は曲の終わり)"""
        if self._bars is None or len(self._bars) != self._measures + 1:
            out = [0]
            for b in range(self._measures):
                out.append(out[-1] + self.bar_len(b))
            self._bars = out
        return self._bars

    def bar_at(self, t):
        i = bisect.bisect_right(self.bars(), t) - 1
        return int(clamp(i, 0, self._measures - 1))

    def bar_start(self, b):
        return self.bars()[int(clamp(b, 0, self._measures))]

    def total(self):
        return self.bars()[-1]

    def tempo_key(self, bar):
        return max(k for k in self.tempos if k <= max(0, bar))

    def tempo_at_bar(self, bar):
        return self.tempos[self.tempo_key(bar)]

    def tempo_at(self, t):
        return self.tempo_at_bar(self.bar_at(t))

    def tpm(self):
        """カーソルのある小節の長さ (tick)"""
        return self.bar_len(self.focus_bar)

    # カーソルのある区間の値として読み書き (ツールバー用)
    @property
    def tempo(self):
        return self.tempo_at_bar(self.focus_bar)

    @tempo.setter
    def tempo(self, v):
        self.tempos[self.tempo_key(self.focus_bar)] = float(v)
        self.rev += 1

    @property
    def num(self):
        return self.meter_of(self.focus_bar)[0]

    @property
    def den(self):
        return self.meter_of(self.focus_bar)[1]

    def set_meter(self, num, den):
        """カーソルのある区間の拍子を1種類に変える"""
        self.meters[self.meter_key(self.focus_bar)] = {"seq": [(int(num), int(den))], "grouping": []}
        self.touch_meter()

    @property
    def grouping(self):
        return self.meter_of(self.focus_bar)[2]

    @grouping.setter
    def grouping(self, g):
        e = self.meters[self.meter_key(self.focus_bar)]
        if len(e["seq"]) == 1:
            e["grouping"] = list(g)
            self.rev += 1

    def is_cycle(self, bar=None):
        return len(self.meters[self.meter_key(self.focus_bar if bar is None else bar)]["seq"]) > 1

    def set_meter_at(self, bar, seq, grouping=None):
        self.meters[int(bar)] = {"seq": [(int(n), int(d)) for n, d in seq], "grouping": list(grouping or [])}
        self.touch_meter()

    def set_tempo_at(self, bar, bpm):
        self.tempos[int(bar)] = float(bpm)
        self.rev += 1

    def remove_changes_at(self, bar):
        if bar > 0:
            self.meters.pop(bar, None)
            self.tempos.pop(bar, None)
            self.touch_meter()

    def meter_label(self, bar):
        """拍子の表記。まとまりが分母の音符単位なら「3+3+2+2/8」のように足し算で書く"""
        e = self.meters[bar]
        g = e.get("grouping") or []
        if g and len(e["seq"]) == 1:
            num, den = e["seq"][0]
            if sum(g) == num:
                return "%s/%d" % ("+".join(map(str, g)), den)
            return "%d/%d (%s)" % (num, den, "+".join(map(str, g)))
        return " ".join("%d/%d" % nd for nd in e["seq"])

    def insert_bars(self, at, n):
        """at 小節目の前に n 小節入れる (入れた小節は前の区間の拍子・テンポ)"""
        t0 = self.bar_start(at)
        for name in ("meters", "tempos"):
            d = getattr(self, name)
            setattr(self, name, {(k + n if (k >= at and k > 0) else k): v for k, v in d.items()})
        self.measures = self._measures + n
        self.touch_meter()
        self.shift(t0, self.bar_start(at + n) - t0)

    def delete_bars(self, a, b):
        """a〜b-1 小節を消して詰める。b 小節目の拍子・テンポは a 小節目に引き継ぐ"""
        ta, tb = self.bar_start(a), self.bar_start(b)
        kb = self.meter_key(b)
        keep_m = copy.deepcopy(self.meters[kb])
        phase = (b - kb) % len(keep_m["seq"])
        keep_m["seq"] = keep_m["seq"][phase:] + keep_m["seq"][:phase]      # 並びの続きから
        keep_t = self.tempo_at_bar(b)
        self.clear_range(ta, tb)
        self.shift(tb, -(tb - ta))
        k = b - a
        self.meters = {(x - k if x > b else x): v for x, v in self.meters.items() if not (a <= x <= b and x > 0)}
        self.tempos = {(x - k if x > b else x): v for x, v in self.tempos.items() if not (a <= x <= b and x > 0)}
        self.meters.setdefault(0, keep_m)
        self.tempos.setdefault(0, keep_t)
        self.measures = self._measures - k
        self._bars = None
        ka = self.meter_key(a)
        cur = self.meters[ka]
        ph = (a - ka) % len(cur["seq"])
        if cur["seq"][ph:] + cur["seq"][:ph] != keep_m["seq"] or cur.get("grouping") != keep_m.get("grouping"):
            self.meters[a] = keep_m                  # 消した後ろの拍子をそのまま続ける
        if self.tempo_at_bar(a) != keep_t:
            self.tempos[a] = keep_t
        self.touch_meter()

    UNITS = (PPQ * 2, PPQ, PPQ // 2, PPQ // 4, PPQ // 8)    # 2分 4分 8分 16分 32分

    def group_unit(self, g=None, bar=None):
        """まとまり g の1単位の tick。1小節にきっちり収まらなければ None"""
        bar = self.focus_bar if bar is None else bar
        g = self.meter_of(bar)[2] if g is None else g
        L = self.bar_len(bar)
        if not g or L % sum(g):
            return None
        u = L // sum(g)
        return u if u in self.UNITS else None

    def beat_ticks(self, bar=None):
        """小節の中の拍の頭 (tick)。まとまりが設定されていればその区切り"""
        bar = self.focus_bar if bar is None else bar
        num, den, g = self.meter_of(bar)
        L = PPQ * 4 * num // den
        u = self.group_unit(g, bar)
        if u:
            acc, out = 0, []
            for x in g:
                out.append(acc * u)
                acc += x
            return out
        beat = PPQ * 4 // den
        return list(range(0, L, beat))

    def snapshot(self):
        return (copy.deepcopy(self.notes), self._measures, list(self.rows), dict(self.outmap), dict(self.names),
                self.map_name, copy.deepcopy(self.meters), dict(self.tempos))

    def restore(self, s):
        self.notes = copy.deepcopy(s[0])
        self.measures = s[1]
        self.rows = list(s[2])
        self.outmap, self.names, self.map_name = dict(s[3]), dict(s[4]), s[5]
        self.meters, self.tempos = copy.deepcopy(s[6]), dict(s[7])
        self.touch_meter()

    # ---- ドラムマップ
    def out_note(self, n):
        """MIDI出力 / VST に送るノート番号"""
        return int(clamp(self.outmap.get(n, n if n < 128 else 0), 0, 127))

    def synth_note(self, n):
        """内蔵音源で鳴らす音色 (行がGMの音色ならその音、自作の行なら送り先の番号の音)"""
        return n if n < 128 else self.out_note(n)

    def row_name(self, n):
        return self.names.get(n) or (nname(n) if n < 128 else tr("音色 %d") % (n - 127))

    def new_row_id(self):
        used = set(self.rows) | set(self.notes)
        i = 128
        while i in used:
            i += 1
        return i

    def map_json(self):
        return {"name": self.map_name, "rows": self.rows,
                "outmap": {str(k): v for k, v in self.outmap.items()},
                "names": {str(k): v for k, v in self.names.items()}}

    def apply_map_json(self, j):
        self.map_name = j.get("name", tr("マップ"))
        self.outmap = {int(k): int(v) for k, v in j.get("outmap", {}).items()}
        self.names = {int(k): str(v) for k, v in j.get("names", {}).items()}
        rows = [int(x) for x in j.get("rows", [])]
        if rows:
            extra = [n for n in self.rows if n not in rows and self.notes.get(n)]
            self.rows = rows + extra
        self.rev += 1

    def put(self, n, t, v):
        self.notes.setdefault(n, {})[int(t)] = int(clamp(v, 1, 127))

    def in_range(self, n, a, b):
        return [t for t in self.notes.get(n, {}) if a <= t < b]

    def clear_range(self, a, b, only=None):
        for n, d in self.notes.items():
            if only is not None and n != only:
                continue
            for t in [t for t in d if a <= t < b]:
                del d[t]

    def shift(self, at, delta):
        for n, d in self.notes.items():
            self.notes[n] = {(t + delta if t >= at else t): v for t, v in d.items()}

    def swung(self, t):
        if self.swing <= 50:
            return t
        u = PPQ * 4 // self.swing_unit
        p, k = 2 * u, self.swing / 100.0
        bs = self.bars()
        i = int(clamp(bisect.bisect_right(bs, t) - 1, 0, len(bs) - 1))
        base = bs[i]
        r = t - base
        pb = (r // p) * p
        ph = r - pb
        nph = ph * 2 * k if ph < u else 2 * u * k + (ph - u) * 2 * (1 - k)
        return base + pb + nph

    def event_list(self, mapped=True):
        """[(スウィング後のtick, 鳴らすノート番号, vel)] ソート済み。ミュート行は除く。
        mapped=True … ドラムマップを通した番号 (MIDI/VST用) / False … 内蔵音源用"""
        for _ in range(5):
            try:
                tot, ev = self.total(), []
                for n, d in list(self.notes.items()):
                    if n in self.mute:
                        continue
                    nn = self.out_note(n) if mapped else self.synth_note(n)
                    for t, v in list(d.items()):
                        if t < tot:
                            ev.append((self.swung(t), nn, v))
                ev.sort()
                return ev
            except RuntimeError:      # 編集中に辞書が変わった
                continue
        return []

    def to_json(self):
        m0 = self.meters[0]["seq"][0]
        j = {"app": APP, "version": 3,
             "tempo": self.tempos[0], "num": m0[0], "den": m0[1],          # 古い版でも読めるように
             "meters": [[k, [list(x) for x in e["seq"]], list(e.get("grouping") or [])]
                        for k, e in sorted(self.meters.items())],
             "tempos": [[k, v] for k, v in sorted(self.tempos.items())],
             "measures": self.measures, "rows": self.rows, "kit": self.kit,
             "swing": self.swing, "swing_unit": self.swing_unit, "mute": sorted(self.mute),
             "notes": {str(n): sorted([t, v] for t, v in d.items()) for n, d in self.notes.items() if d}}
        if self.vst:
            j["vst"] = self.vst
        j["drummap"] = self.map_json()
        return j

    @classmethod
    def from_json(cls, j):
        s = cls()
        if j.get("meters"):
            s.meters = {int(k): {"seq": [(int(a), int(b)) for a, b in seq], "grouping": [int(x) for x in g]}
                        for k, seq, g in j["meters"]}
            s.tempos = {int(k): float(v) for k, v in j.get("tempos", [[0, 120]])}
        else:
            s.meters = {0: {"seq": [(int(j.get("num", 4)), int(j.get("den", 4)))],
                            "grouping": [int(x) for x in j.get("grouping", [])]}}
            s.tempos = {0: float(j.get("tempo", 120))}
        s.meters.setdefault(0, {"seq": [(4, 4)], "grouping": []})
        s.tempos.setdefault(0, 120.0)
        s.measures = int(j.get("measures", 16))
        s.rows = [int(x) for x in j.get("rows", DEFAULT_ROWS)]
        s.kit = int(j.get("kit", 0))
        s.swing = int(j.get("swing", 50))
        s.swing_unit = int(j.get("swing_unit", 16))
        s.mute = set(int(x) for x in j.get("mute", []))
        s.vst = j.get("vst")
        dm = j.get("drummap")
        if dm:
            s.map_name = dm.get("name", s.map_name)
            s.outmap = {int(k): int(v) for k, v in dm.get("outmap", {}).items()}
            s.names = {int(k): str(v) for k, v in dm.get("names", {}).items()}
        for n, lst in j.get("notes", {}).items():
            for t, v in lst:
                s.put(int(n), int(t), int(v))
        return s


# ================================================================ SMF
def vlq(n):
    b = [n & 0x7F]
    n >>= 7
    while n:
        b.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(b))


def _track(events):
    out, last = bytearray(), 0
    for t, data in events:
        out += vlq(t - last) + data
        last = t
    return b"MTrk" + struct.pack(">I", len(out)) + bytes(out)


def _meta(typ, body):
    return bytes([0xFF, typ]) + vlq(len(body)) + body


def build_smf(song, apply_swing=True, title="Tsucchi", mapped=True):
    tot = song.total()
    bars = song.bars()
    t0 = [(0, _meta(0x03, title.encode("utf-8")))]
    for b, bpm in sorted(song.tempos.items()):                  # テンポの変化
        if b < song.measures:
            us = int(round(60_000_000 / bpm))
            t0.append((bars[b], _meta(0x51, us.to_bytes(3, "big"))))
    prev = None
    for b in range(song.measures):                             # 拍子の変化
        num, den, _ = song.meter_of(b)
        if (num, den) != prev:
            dd = {1: 0, 2: 1, 4: 2, 8: 3, 16: 4, 32: 5}.get(den, 2)
            t0.append((bars[b], _meta(0x58, bytes([num, dd, 24, 8]))))
            prev = (num, den)
    t0.sort(key=lambda e: e[0])
    t0.append((tot, _meta(0x2F, b"")))
    ev = [(0, 0, _meta(0x03, b"Drums")), (0, 1, bytes([0xC0 | CH, song.kit & 0x7F]))]
    for n, d in song.notes.items():
        nn = song.out_note(n) if mapped else song.synth_note(n)
        for t, v in d.items():
            if t >= tot:
                continue
            ts = int(round(song.swung(t))) if apply_swing else t
            ev.append((ts, 3, bytes([0x90 | CH, nn & 0x7F, v & 0x7F])))
            ev.append((ts + GATE, 2, bytes([0x80 | CH, nn & 0x7F, 0])))
    ev.sort(key=lambda e: (e[0], e[1], e[2]))
    end = max([tot] + [e[0] for e in ev])
    t1 = [(e[0], e[2]) for e in ev] + [(end, _meta(0x2F, b""))]
    return b"MThd" + struct.pack(">IHHH", 6, 1, 2, PPQ) + _track(t0) + _track(t1)


def _rd(data, q):
    v = 0
    while True:
        c = data[q]
        q += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, q


def parse_smf(data):
    if data[:4] != b"MThd":
        raise ValueError(tr("MIDIファイルではありません"))
    hl = struct.unpack(">I", data[4:8])[0]
    fmt, ntr, div = struct.unpack(">HHH", data[8:14])
    if div & 0x8000:
        raise ValueError(tr("SMPTE形式のタイムベースには対応していません"))
    p, notes, tempo, ts = 8 + hl, [], None, None
    tempos, sigs = [], []
    for _ in range(ntr):
        while p + 8 <= len(data) and data[p:p + 4] != b"MTrk":
            p += 8 + struct.unpack(">I", data[p + 4:p + 8])[0]
        if p + 8 > len(data):
            break
        ln = struct.unpack(">I", data[p + 4:p + 8])[0]
        q, end = p + 8, min(len(data), p + 8 + ln)
        p = p + 8 + ln
        t, rs = 0, None
        while q < end:
            d, q = _rd(data, q)
            t += d
            st = data[q]
            if st == 0xFF:
                typ = data[q + 1]
                l2, q = _rd(data, q + 2)
                body = data[q:q + l2]
                q += l2
                if typ == 0x51 and len(body) == 3:
                    tempos.append((t, 60_000_000 / int.from_bytes(body, "big")))
                    if tempo is None:
                        tempo = tempos[-1][1]
                elif typ == 0x58 and len(body) >= 2:
                    sigs.append((t, body[0], 2 ** body[1]))
                    if ts is None:
                        ts = (body[0], 2 ** body[1])
                elif typ == 0x2F:
                    break
                continue
            if st in (0xF0, 0xF7):
                l2, q = _rd(data, q + 1)
                q += l2
                continue
            if st & 0x80:
                rs = st
                q += 1
            elif rs is None:
                raise ValueError(tr("壊れたMIDIデータです"))
            hi, ch = rs & 0xF0, rs & 0x0F
            if hi in (0xC0, 0xD0):
                q += 1
                continue
            a, b = data[q], data[q + 1]
            q += 2
            if hi == 0x90 and b > 0:
                notes.append((t, ch, a, b))
    parse_smf.last_maps = (sorted(tempos), sorted(sigs))
    return div, tempo, ts, notes


# ================================================================ MIDI出力
class CoreMIDI:
    """macOS 標準の CoreMIDI を ctypes で直接使う (追加インストール不要)"""
    UTF8 = 0x08000100

    def __init__(self):
        import ctypes as c
        self.c = c
        cm = c.cdll.LoadLibrary("/System/Library/Frameworks/CoreMIDI.framework/CoreMIDI")
        cf = c.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.cm, self.cf = cm, cf
        u32, vp = c.c_uint32, c.c_void_p
        cf.CFStringCreateWithCString.argtypes = [vp, c.c_char_p, u32]
        cf.CFStringCreateWithCString.restype = vp
        cf.CFStringGetCString.argtypes = [vp, c.c_char_p, c.c_long, u32]
        cf.CFStringGetCString.restype = c.c_bool
        cf.CFRelease.argtypes = [vp]
        cm.MIDIClientCreate.argtypes = [vp, vp, vp, c.POINTER(u32)]
        cm.MIDIClientCreate.restype = c.c_int32
        cm.MIDISourceCreate.argtypes = [u32, vp, c.POINTER(u32)]
        cm.MIDISourceCreate.restype = c.c_int32
        cm.MIDIOutputPortCreate.argtypes = [u32, vp, c.POINTER(u32)]
        cm.MIDIOutputPortCreate.restype = c.c_int32
        cm.MIDIGetNumberOfDestinations.argtypes = []
        cm.MIDIGetNumberOfDestinations.restype = c.c_ulong
        cm.MIDIGetDestination.argtypes = [c.c_ulong]
        cm.MIDIGetDestination.restype = u32
        cm.MIDIObjectGetStringProperty.argtypes = [u32, vp, c.POINTER(vp)]
        cm.MIDIObjectGetStringProperty.restype = c.c_int32
        cm.MIDIPacketListInit.argtypes = [vp]
        cm.MIDIPacketListInit.restype = vp
        cm.MIDIPacketListAdd.argtypes = [vp, c.c_ulong, vp, c.c_uint64, c.c_ulong, c.c_char_p]
        cm.MIDIPacketListAdd.restype = vp
        cm.MIDIReceived.argtypes = [u32, vp]
        cm.MIDIReceived.restype = c.c_int32
        cm.MIDISend.argtypes = [u32, u32, vp]
        cm.MIDISend.restype = c.c_int32
        self.k_name = vp.in_dll(cm, "kMIDIPropertyDisplayName").value
        cm.MIDIGetNumberOfSources.argtypes = []
        cm.MIDIGetNumberOfSources.restype = c.c_ulong
        cm.MIDIGetSource.argtypes = [c.c_ulong]
        cm.MIDIGetSource.restype = u32
        self.READPROC = c.CFUNCTYPE(None, vp, vp, vp)
        cm.MIDIInputPortCreate.argtypes = [u32, vp, self.READPROC, vp, c.POINTER(u32)]
        cm.MIDIInputPortCreate.restype = c.c_int32
        cm.MIDIPortConnectSource.argtypes = [u32, u32, vp]
        cm.MIDIPortConnectSource.restype = c.c_int32
        cm.MIDIPortDisconnectSource.argtypes = [u32, u32]
        cm.MIDIPortDisconnectSource.restype = c.c_int32
        self.in_port = None
        self.in_cb = None
        self.connected = []
        self.client = u32()
        if cm.MIDIClientCreate(self.cfstr("Tsucchi"), None, None, c.byref(self.client)) != 0:
            raise OSError(tr("MIDIClientCreate に失敗しました"))
        self.port = u32()
        if cm.MIDIOutputPortCreate(self.client, self.cfstr("Tsucchi Out"), c.byref(self.port)) != 0:
            raise OSError(tr("MIDIOutputPortCreate に失敗しました"))
        self.source = None
        self.buf = c.create_string_buffer(1024)

    def cfstr(self, text):
        return self.cf.CFStringCreateWithCString(None, text.encode("utf-8"), self.UTF8)

    def destinations(self):
        out = []
        for i in range(self.cm.MIDIGetNumberOfDestinations()):
            ep = self.cm.MIDIGetDestination(i)
            ref = self.c.c_void_p()
            name = "MIDI %d" % (i + 1)
            if self.cm.MIDIObjectGetStringProperty(ep, self.k_name, self.c.byref(ref)) == 0 and ref.value:
                b = self.c.create_string_buffer(512)
                if self.cf.CFStringGetCString(ref, b, 512, self.UTF8):
                    name = b.value.decode("utf-8", "replace")
                self.cf.CFRelease(ref)
            out.append((ep, name))
        return out

    def _name_of(self, ep, fallback):
        ref = self.c.c_void_p()
        name = fallback
        if self.cm.MIDIObjectGetStringProperty(ep, self.k_name, self.c.byref(ref)) == 0 and ref.value:
            b = self.c.create_string_buffer(512)
            if self.cf.CFStringGetCString(ref, b, 512, self.UTF8):
                name = b.value.decode("utf-8", "replace")
            self.cf.CFRelease(ref)
        return name

    def sources(self):
        out = []
        for i in range(self.cm.MIDIGetNumberOfSources()):
            ep = self.cm.MIDIGetSource(i)
            if ep == self.source:          # 自分の仮想ポートは除く
                continue
            out.append((ep, self._name_of(ep, tr("MIDI入力 %d") % (i + 1))))
        return out

    def listen(self, eps, on_bytes):
        """入力ポートを作り、eps (送り元) をつなぐ。届いた MIDI バイト列で on_bytes(bytes) を呼ぶ"""
        c = self.c
        arm = os.uname().machine == "arm64"
        if self.in_port is None:
            def readproc(pktlist, refcon, srcref):
                try:
                    n = int.from_bytes(c.string_at(pktlist, 4), "little")
                    off = 4
                    for _ in range(n):
                        hdr = c.string_at(pktlist + off, 10)
                        ln = int.from_bytes(hdr[8:10], "little")
                        on_bytes(c.string_at(pktlist + off + 10, ln))
                        off = off + 10 + ln
                        if arm:
                            off = (off + 3) & ~3
                except Exception:
                    pass
            self.in_cb = self.READPROC(readproc)
            port = c.c_uint32()
            if self.cm.MIDIInputPortCreate(self.client, self.cfstr("Tsucchi In"), self.in_cb, None, c.byref(port)) != 0:
                raise OSError(tr("MIDI入力ポートを作れませんでした"))
            self.in_port = port.value
        self.unlisten()
        for ep in eps:
            if self.cm.MIDIPortConnectSource(self.in_port, ep, None) == 0:
                self.connected.append(ep)

    def unlisten(self):
        for ep in self.connected:
            self.cm.MIDIPortDisconnectSource(self.in_port, ep)
        self.connected = []

    def virtual_source(self):
        if self.source is None:
            src = self.c.c_uint32()
            if self.cm.MIDISourceCreate(self.client, self.cfstr("Tsucchi"), self.c.byref(src)) != 0:
                raise OSError(tr("仮想ポートを作れませんでした"))
            self.source = src.value
        return self.source

    def send(self, data, dest=None):
        pl = self.buf
        pkt = self.cm.MIDIPacketListInit(pl)
        self.cm.MIDIPacketListAdd(pl, len(pl), pkt, 0, len(data), bytes(data))
        if dest is None:
            self.cm.MIDIReceived(self.source, pl)
        else:
            self.cm.MIDISend(self.port.value, dest, pl)


class MidiOut:
    """Windows: winmm / macOS: CoreMIDI (どちらも追加インストール不要) / Linux: python-rtmidi"""

    def __init__(self):
        self.h = None
        self.rt = None
        self.cm = None
        self.cm_dest = None          # None = 仮想ポート, int = 送り先
        self.key = None
        self.name = ""
        self.lock = threading.Lock()
        if IS_MAC:
            try:
                self.cm = CoreMIDI()
            except Exception:
                self.cm = None
        self.available = IS_WIN or self.cm is not None or (rtmidi is not None and not IS_MAC)
        if IS_WIN:
            c = ctypes
            w = c.windll.winmm
            self.w = w

            class CAPS(c.Structure):
                _fields_ = [("wMid", c.c_ushort), ("wPid", c.c_ushort), ("vDriverVersion", c.c_uint),
                            ("szPname", c.c_wchar * 32), ("wTechnology", c.c_ushort),
                            ("wVoices", c.c_ushort), ("wNotes", c.c_ushort),
                            ("wChannelMask", c.c_ushort), ("dwSupport", c.c_uint32)]
            self.CAPS = CAPS
            w.midiOutOpen.argtypes = [c.POINTER(c.c_void_p), c.c_uint, c.c_void_p, c.c_void_p, c.c_uint32]
            w.midiOutOpen.restype = c.c_uint
            w.midiOutShortMsg.argtypes = [c.c_void_p, c.c_uint32]
            w.midiOutClose.argtypes = [c.c_void_p]
            w.midiOutReset.argtypes = [c.c_void_p]
            w.midiOutGetNumDevs.restype = c.c_uint
            w.midiOutGetDevCapsW.argtypes = [c.c_size_t, c.POINTER(CAPS), c.c_uint]
            try:
                w.timeBeginPeriod(1)
            except Exception:
                pass

    def devices(self):
        """[(key, 表示名)]"""
        out = []
        if IS_WIN:
            out.append((("win", -1), tr("Microsoft MIDI マッパー")))
            for i in range(self.w.midiOutGetNumDevs()):
                caps = self.CAPS()
                if self.w.midiOutGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                    out.append((("win", i), caps.szPname))
        elif self.cm is not None:
            try:
                for i, (ep, nm) in enumerate(self.cm.destinations()):
                    out.append((("cm", i, nm), nm))
            except Exception:
                pass
            out.append((("virtual",), tr("仮想ポート「Tsucchi」を作成")))
        elif rtmidi is not None and not IS_MAC:
            try:
                m = rtmidi.MidiOut()
                for i, nm in enumerate(m.get_ports()):
                    out.append((("rt", i, nm), nm))
                del m
            except Exception:
                pass
            out.append((("virtual",), tr("仮想ポート「Tsucchi」を作成")))
        return out

    def open(self, key):
        self.close()
        try:
            if key[0] == "win":
                h = ctypes.c_void_p()
                if self.w.midiOutOpen(ctypes.byref(h), key[1] & 0xFFFFFFFF, None, None, 0) != 0:
                    return False
                self.h = h
            elif key[0] == "rt":
                m = rtmidi.MidiOut()
                ports = m.get_ports()
                idx = ports.index(key[2]) if key[2] in ports else key[1]
                m.open_port(idx)
                self.rt = m
            elif key[0] == "cm" and self.cm is not None:
                dests = self.cm.destinations()
                names = [d[1] for d in dests]
                i = names.index(key[2]) if key[2] in names else key[1]
                if not 0 <= i < len(dests):
                    return False
                self.cm_dest = dests[i][0]
            elif key[0] == "virtual" and self.cm is not None:
                self.cm.virtual_source()
                self.cm_dest = None
            elif key[0] == "virtual" and rtmidi is not None:
                m = rtmidi.MidiOut()
                m.open_virtual_port("Tsucchi")
                self.rt = m
            else:
                return False
        except Exception:
            self.close()
            return False
        self.key = key
        self.name = tr("仮想ポート Tsucchi") if key[0] == "virtual" else dict(self.devices()).get(key, "MIDI")
        return True

    def is_open(self):
        return bool(self.h or self.rt) or (self.cm is not None and self.key is not None)

    def send(self, st, d1, d2=None):
        msg = [st & 0xFF, d1 & 0x7F] + ([] if d2 is None else [d2 & 0x7F])
        with self.lock:
            if self.h:
                self.w.midiOutShortMsg(self.h, msg[0] | (msg[1] << 8) | ((msg[2] if len(msg) > 2 else 0) << 16))
            elif self.rt:
                self.rt.send_message(msg)
            elif self.cm is not None and self.key is not None:
                try:
                    self.cm.send(msg, self.cm_dest)
                except Exception:
                    pass

    def close(self):
        with self.lock:
            if self.h:
                self.w.midiOutReset(self.h)
                self.w.midiOutClose(self.h)
                self.h = None
            if self.rt:
                try:
                    self.rt.close_port()
                except Exception:
                    pass
                self.rt = None
        self.key = None
        self.cm_dest = None


class MidiIn:
    """MIDI入力 (タップテンポ用)。Windows: winmm / macOS: CoreMIDI / Linux: python-rtmidi"""

    def __init__(self, coremidi=None):
        self.q = deque()               # (時刻, ノート番号, ベロシティ)
        self.cm = coremidi
        self.h = None
        self.rt = None
        self.key = None
        self.name = ""
        self.available = IS_WIN or coremidi is not None or (rtmidi is not None and not IS_MAC)
        if IS_WIN:
            c = ctypes
            w = c.windll.winmm
            self.w = w

            class CAPS(c.Structure):
                _fields_ = [("wMid", c.c_ushort), ("wPid", c.c_ushort), ("vDriverVersion", c.c_uint),
                            ("szPname", c.c_wchar * 32), ("dwSupport", c.c_uint32)]
            self.CAPS = CAPS
            self.PROC = c.WINFUNCTYPE(None, c.c_void_p, c.c_uint, c.c_size_t, c.c_size_t, c.c_size_t)
            w.midiInOpen.argtypes = [c.POINTER(c.c_void_p), c.c_uint, c.c_void_p, c.c_size_t, c.c_uint32]
            w.midiInOpen.restype = c.c_uint
            for fn in ("midiInStart", "midiInStop", "midiInReset", "midiInClose"):
                getattr(w, fn).argtypes = [c.c_void_p]
            w.midiInGetNumDevs.restype = c.c_uint
            w.midiInGetDevCapsW.argtypes = [c.c_size_t, c.POINTER(CAPS), c.c_uint]
            self._cb = self.PROC(self._win_cb)

    def _push(self, data):
        """1つのパケットに複数のメッセージが入っていても、ノートオンを全部拾う"""
        t = time.perf_counter()
        st, i, n = 0, 0, len(data)
        while i < n:
            b = data[i]
            if b & 0x80:
                if b >= 0xF8:                 # リアルタイムメッセージは飛ばす
                    i += 1
                    continue
                st = b
                i += 1
                if b >= 0xF0:                 # システムメッセージ以降は見ない
                    break
            if not st:
                break
            ln = 1 if st & 0xF0 in (0xC0, 0xD0) else 2
            if i + ln > n:
                break
            if st & 0xF0 == 0x90 and data[i + 1] > 0:
                self.q.append((t, data[i], data[i + 1]))
            i += ln

    def _win_cb(self, h, msg, inst, p1, p2):
        if msg == 0x3C3:                          # MIM_DATA
            self._push(bytes([p1 & 0xFF, (p1 >> 8) & 0x7F, (p1 >> 16) & 0x7F]))

    def devices(self):
        out = []
        if IS_WIN:
            for i in range(self.w.midiInGetNumDevs()):
                caps = self.CAPS()
                if self.w.midiInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
                    out.append((("win", i, caps.szPname), caps.szPname))
        elif self.cm is not None:
            srcs = self.cm.sources()
            if srcs:
                out.append((("cmall",), tr("すべての MIDI 入力")))
            for i, (ep, nm) in enumerate(srcs):
                out.append((("cm", i, nm), nm))
        elif rtmidi is not None:
            try:
                m = rtmidi.MidiIn()
                for i, nm in enumerate(m.get_ports()):
                    out.append((("rt", i, nm), nm))
                del m
            except Exception:
                pass
        return out

    def open(self, key):
        self.close()
        try:
            if key[0] == "win":
                h = ctypes.c_void_p()
                if self.w.midiInOpen(ctypes.byref(h), key[1], ctypes.cast(self._cb, ctypes.c_void_p), 0,
                                     0x30000) != 0:
                    return False
                self.h = h
                self.w.midiInStart(h)
            elif key[0] in ("cm", "cmall") and self.cm is not None:
                srcs = self.cm.sources()
                if key[0] == "cmall":
                    eps = [ep for ep, _ in srcs]
                else:
                    names = [nm for _, nm in srcs]
                    i = names.index(key[2]) if key[2] in names else key[1]
                    if not 0 <= i < len(srcs):
                        return False
                    eps = [srcs[i][0]]
                self.cm.listen(eps, self._push)
            elif key[0] == "rt" and rtmidi is not None:
                m = rtmidi.MidiIn()
                ports = m.get_ports()
                m.open_port(ports.index(key[2]) if key[2] in ports else key[1])
                m.set_callback(lambda ev, data=None: self._push(bytes(ev[0])))
                self.rt = m
            else:
                return False
        except Exception:
            self.close()
            return False
        self.key = key
        self.name = dict(self.devices()).get(key, tr("MIDI入力"))
        return True

    def close(self):
        if self.h:
            try:
                self.w.midiInStop(self.h)
                self.w.midiInReset(self.h)
                self.w.midiInClose(self.h)
            except Exception:
                pass
            self.h = None
        if self.rt:
            try:
                self.rt.close_port()
            except Exception:
                pass
            self.rt = None
        if self.cm is not None:
            try:
                self.cm.unlisten()
            except Exception:
                pass
        self.key = None


class TempoTap:
    """テンポだけのタップ。間隔が急に変わったら (±30%) そこから数え直すので、ずれてもすぐ戻る"""
    RESET = 2.0

    def __init__(self):
        self.times = []

    def tap(self, t):
        """(BPM か None, 数えているタップ数, 数え直したか)"""
        reset = False
        if self.times and t - self.times[-1] > self.RESET:
            self.times = []
        self.times.append(t)
        iv = [b - a for a, b in zip(self.times, self.times[1:])]
        if len(iv) >= 4:
            ref = sorted(iv[:-2])[(len(iv) - 2) // 2]
            d1, d2 = iv[-1] / ref - 1, iv[-2] / ref - 1
            if abs(d1) > 0.45:                          # 叩き損ね・二度打ち: そこから数え直す
                self.times = self.times[-1:]
                reset = True
            elif abs(d1) > 0.08 and abs(d2) > 0.08 and d1 * d2 > 0:
                self.times = self.times[-3:]            # 2回続けて同じ向きにずれた: テンポが変わった
                reset = True
        self.times = self.times[-7:]
        n = len(self.times)
        if n < 3:
            return None, n, reset
        return 60.0 * (n - 1) / (self.times[-1] - self.times[0]), n, reset


class TapTempo:
    """タップからテンポと拍子を求める。
    ・全部同じ間隔で叩いた場合 … 1タップ = 4分音符。1拍目 (Shift / 強く / 別のパッド) の周期が分子、分母は4
    ・2+2+3 のように間隔が混ざる場合 … 一番細かい単位を8分音符とみなし、分母は8。
      間隔の並びがくり返す長さ (または1拍目の周期) が分子
    """
    RESET = 2.5          # これ以上あいたら最初から
    TOL = 0.2            # 間隔のずれの許容 (単位の何割まで)

    def __init__(self):
        self.taps = []   # (時刻, 1拍目フラグ or None, ノート番号 or None, ベロシティ or None)
        self.groups = None
        self.unit_name = ""
        self.pending = False

    def tap(self, t, strong=None, note=None, vel=None):
        if self.taps and (t - self.taps[-1][0] > self.RESET or t < self.taps[-1][0]):
            self.taps = []
        self.taps.append((t, strong, note, vel))
        del self.taps[:-49]
        return self.result()

    def _quantize(self, iv, force=False):
        """間隔を「何単位か」に分ける。戻り値 (単位の秒数, 各間隔の単位数のリスト)
        まず長い/短いの2グループに分け、その比で 2:3 / 1:2 / 1:3 を判断する
        (人が叩くと 3:2 の差は縮みがちなので、比率は広めにとる)"""
        med = sorted(iv)[len(iv) // 2]
        ok = [0.3 * med <= x <= 3.5 * med for x in iv]          # 押し損ねなどの外れ値
        good = [x for x, o in zip(iv, ok) if o] or iv
        lo, hi = min(good), max(good)
        srt = sorted(good)                                      # いちばん大きく空いた所で2つに分ける
        cut = max(range(1, len(srt)), key=lambda i: srt[i] / srt[i - 1])
        ratios = sorted(srt[i] / srt[i - 1] for i in range(1, len(srt)))
        gap = ratios[-1]
        second = ratios[-2] if len(ratios) > 1 else 1.0
        spread = max(srt[cut - 1] / srt[0], srt[-1] / srt[cut])  # 各グループの中のばらつき
        # 「長い」「短い」がはっきり2つに分かれていなければ均等とみなす
        # (3:2 の差がかなり縮んでいても、すき間が1か所だけ目立っていれば拾う)
        if not force and (hi / lo < 1.1 or gap < 1.07 or gap < spread or (gap - 1) < 3 * (second - 1)):
            u = sum(good) / len(good)
            return u, [max(1, int(round(x / u))) for x in iv]
        short = sum(srt[:cut]) / cut
        long_ = sum(srt[cut:]) / (len(srt) - cut)
        r = long_ / short
        a, b = (2, 3) if r < 1.8 else (1, 2) if r < 2.5 else (1, 3) if r < 3.5 else (1, 4)
        th = (short * long_) ** 0.5
        k = [b if x >= th else a for x in iv]
        k = [max(1, int(round(x / (short / a)))) if not o else kk for x, o, kk in zip(iv, ok, k)]
        u = sum(x for x, o in zip(iv, ok) if o) / float(sum(kk for kk, o in zip(k, ok) if o))
        return u, k

    @staticmethod
    def _strong_list(flags, notes, vels):
        """各タップが「頭」かどうか (TAP 1 / Shift、2つのパッドの低い方、強く叩いたもの)。分からなければ None"""
        if any(f is not None for f in flags):
            out = [bool(f) for f in flags]
            # キーボード (TAP 1/TAP) と、登録していないパッドを混ぜた場合: パッドは強弱で判定
            mv = [v for f, v in zip(flags, vels) if f is None and v is not None]
            if mv and max(mv) - min(mv) >= 15:
                th = (max(mv) + min(mv)) / 2.0
                out = [bool(f) if f is not None else (v is not None and v >= th) for f, v in zip(flags, vels)]
            elif mv:
                # パッドの強さがそろっている: キーボードを TAP (F) だけで使っていればパッドが頭、
                # TAP 1 (J) だけで使っていればパッドは頭以外
                kb = [f for f in flags if f is not None]
                pad_head = not any(kb)
                out = [bool(f) if f is not None else (pad_head if v is not None else False)
                       for f, v in zip(flags, vels)]
            return out
        if all(v is not None for v in notes) and len(set(notes)) == 2:
            low = min(notes)
            return [x == low for x in notes]
        if all(v is not None for v in vels) and vels and max(vels) - min(vels) >= 15:
            th = (max(vels) + min(vels)) / 2.0
            return [v >= th for v in vels]
        return None

    def _period_from_flags(self, pos, flags):
        idx = [p for p, f in zip(pos, flags) if f]
        if len(idx) < 2:
            return None
        gaps = [b - a for a, b in zip(idx, idx[1:])]
        cand = max(set(gaps), key=gaps.count)
        return cand if gaps.count(cand) >= max(1, len(gaps) // 2) else None

    def _period_from_vel(self, pos, vels):
        """強弱のくり返しの長さ。いちばん強い位置が2回以上現れる最小の周期"""
        if max(vels) - min(vels) < 15:
            return None
        avg = sum(vels) / float(len(vels))
        span = pos[-1] - pos[0]
        scores = {}
        for L in range(2, 33):
            if span < L:
                break
            best = None
            for ph in range(L):
                vs = [v for p, v in zip(pos, vels) if (p - pos[0]) % L == ph]
                if len(vs) >= 2 and (pos[0] + ph) <= pos[-1] - L + 1 + L:
                    sc = sum(vs) / len(vs) - avg
                    best = sc if best is None else max(best, sc)
            if best is not None:
                scores[L] = best
        if not scores:
            return None
        top = max(scores.values())
        if top < 8:
            return None
        for L in sorted(scores):
            if scores[L] >= 0.85 * top:
                # 小節の先頭 = 一番強い位置。2回以上叩いていないと決めない
                return L
        return None

    def _period_from_pattern(self, k, quick=False):
        """間隔の並び (例: 2,2,3,2,2,3) がくり返す最小の長さ。
        quick=True なら 1.5 回分くらい見えた時点で決める (TAP 1 で頭を示しているとき用)"""
        n = len(k)
        for p in range(1, 9):
            need = p + max(2, -(-p // 2)) if quick else 2 * p
            if n >= need and all(k[i] == k[i + p] for i in range(n - p)):
                return p
        return None

    def result(self):
        """(4分音符のBPM または None, 分子 または None, 分母 または None, タップ数)"""
        self.groups = None
        self.unit_name = ""
        self.pending = False
        n = len(self.taps)
        if n < 3:
            return None, None, None, n
        times = [x[0] for x in self.taps]
        iv = [b - a for a, b in zip(times, times[1:])]
        u, k = self._quantize(iv)
        if len(set(k)) > 1 and len(k) >= 4 and self._period_from_pattern(k) is None:
            common = max(set(k), key=k.count)
            if k.count(common) >= len(k) - 1:     # 1回だけもたついた: 均等に叩いたとみなす
                good = [x for x, kk in zip(iv, k) if kk == common]
                u = sum(good) / len(good)
                k = [max(1, int(round(x / u))) for x in iv]
        pos = [0]
        for x in k:
            pos.append(pos[-1] + x)
        uniform = all(x == 1 for x in k)

        # 1拍目の手がかり
        flags = [x[1] for x in self.taps]
        notes = [x[2] for x in self.taps]
        vels = [x[3] for x in self.taps]
        L = None
        if any(f is not None for f in flags):
            L = self._period_from_flags(pos, self._strong_list(flags, notes, vels))
        elif all(v is not None for v in notes) and len(set(notes)) == 2:
            low = min(notes)
            L = self._period_from_flags(pos, [x == low for x in notes])
        elif all(v is not None for v in vels):
            L = self._period_from_vel(pos, vels)
        # 全部の刻みを均等に叩き、まとまりの頭だけ TAP 1 (強く / 別パッド) にした場合:
        # 頭どうしの間隔が 3,3,2,3,3,2 … のようにくり返し変われば、それがまとまり (3+3+2)
        heads = self._strong_list(flags, notes, vels)
        if uniform and heads:
            idx = [i for i, f in enumerate(heads) if f]
            gaps = [b - a for a, b in zip(idx, idx[1:])]
            if len(gaps) < 3 and len(set(gaps)) <= 1:
                # 頭が2〜3回だけだと、小節の頭なのか (3/4 など) まとまりの頭なのか (3+3+2 など) まだ分からない
                self.pending = True
                return 60.0 / u, None, None, n
            if len(gaps) >= 2 and len(set(gaps)) > 1:
                p = self._period_from_pattern(gaps, quick=True)
                if not p:                     # 頭の間隔がまだくり返していない: 拍子は決めずに待つ
                    self.pending = True
                    cands = [(60.0 / u, tr("4分")), (30.0 / u, tr("8分")), (15.0 / u, tr("16分"))]
                    ok = [c for c in cands if 40 <= c[0] <= 300] or cands
                    return min(ok, key=lambda c: abs(math.log(c[0] / 140.0)))[0], None, None, n
                if p:
                    g = gaps[:p]
                    Lg = sum(g)
                    cands = [(60.0 / u, tr("4分")), (30.0 / u, tr("8分")), (15.0 / u, tr("16分"))]
                    ok = [c for c in cands if 40 <= c[0] <= 300] or cands
                    bpm, name = min(ok, key=lambda c: abs(math.log(c[0] / 140.0)))
                    self.groups, self.unit_name = g, name
                    if name == tr("4分"):
                        return bpm, (Lg if Lg <= 32 else None), 4, n
                    if name == tr("8分"):
                        if Lg == 8 and sorted(g) == [2, 3, 3]:
                            return bpm, 4, 4, n
                        return bpm, (Lg if Lg <= 32 else None), 8, n
                    num, den = (Lg // 4, 4) if Lg % 4 == 0 else (Lg // 2, 8) if Lg % 2 == 0 else (Lg, 16)
                    return bpm, (num if num <= 32 else None), den, n
        if uniform and L and any(f is not None for f in flags):
            # 2ボタンで叩いた: 小節ごとの「何番目の間隔が長いか」がそろっていれば、まとまり (例 3+3+2+2) とみなす
            fl = self._strong_list(flags, notes, vels)
            idx = [i for i, f in enumerate(fl) if f]
            bars = [iv[a:b] for a, b in zip(idx, idx[1:])]
            if len(bars) >= 2 and len(bars[0]) >= 2 and all(len(b) == len(bars[0]) for b in bars):
                m = len(bars[0])
                means = [sum(b[j] for b in bars) / len(bars) for j in range(m)]
                need = 1.15
                avg = sum(means) / m
                same = all(all((b[j] > avg) == (means[j] > avg) for j in range(m)) for b in bars)
                if max(means) / min(means) >= need and same:
                    u2, kb = self._quantize(means, force=True)
                    k = [kb[(i - idx[0]) % m] if i >= idx[0] else kb[i % m] for i in range(len(iv))]
                    u = sum(iv) / float(sum(k))
                    pos = [0]
                    for x in k:
                        pos.append(pos[-1] + x)
                    uniform = False
                    L = sum(kb)
                    self.groups = kb
        if not uniform and self.groups is None:
            # 間隔の並びのくり返し (例 3,3,2,2,3,3,2,2 → 長さ10) と食い違う小節の長さは採らない
            # (強弱だけで判定すると 10 を 5 と短く数えてしまうことがあるため)
            p = self._period_from_pattern(k)
            if p:
                Lp = sum(k[:p])
                if not L or L % Lp:
                    L = Lp
        if L and not uniform and self.groups is None:
            # 1小節ぶんのまとまり方 (例 2+2+3) を、1拍目のタップから数える
            s0 = 0
            if any(f is not None for f in flags):
                s0 = next((i for i, f in enumerate(self._strong_list(flags, notes, vels)) if f), 0)
            elif all(v is not None for v in notes) and len(set(notes)) == 2:
                low = min(notes)
                s0 = next((i for i, x in enumerate(notes) if x == low), 0)
            elif all(v is not None for v in vels) and max(vels) - min(vels) >= 15:
                head = vels[:max(2, len(k))]
                s0 = head.index(max(head))
            g, acc = [], 0
            for x in k[s0:]:
                g.append(x)
                acc += x
                if acc >= L:
                    break
            if acc == L:
                self.groups = g

        # 1拍目 (TAP 1 / Shift / 別パッド) が2回以上あれば、テンポは「1小節の長さ」から出す
        # (小節の中のもたつきに左右されない)
        if L and any(f is not None for f in flags) or (L and len(set(n_ for n_ in notes if n_ is not None)) == 2):
            if any(f is not None for f in flags):
                fl = self._strong_list(flags, notes, vels)
            else:
                low = min(n_ for n_ in notes if n_ is not None)
                fl = [x == low for x in notes]
            dts = [(pos[i], times[i]) for i, f in enumerate(fl) if f]
            spans = [(t2 - t1) / (p2 - p1) for (p1, t1), (p2, t2) in zip(dts, dts[1:])
                     if p2 > p1 and (p2 - p1) % L == 0]
            if spans:
                u = sum(spans) / len(spans)
        if uniform:                     # 均等なタップ = 4分音符の拍
            num = L if L and L <= 32 else None
            return 60.0 / u, num, (4 if num else None), n
        # まとまりで叩いた: 一番細かい単位が8分音符か16分音符かは、テンポが自然になる方
        # (BPM 140 前後に近い方) で決める。例: 単位0.15秒 → 8分ならBPM200 / 16分ならBPM100 → 16分
        bpm8, bpm16 = 30.0 / u, 15.0 / u
        if bpm8 <= 300 and (bpm16 < 40 or abs(math.log(bpm8 / 140.0)) <= abs(math.log(bpm16 / 140.0))):
            self.unit_name = tr("8分")
            num = L if L and L <= 32 else None
            if num == 8 and self.groups and sorted(self.groups) == [2, 3, 3]:
                return 30.0 / u, 4, 4, n      # 8分の 3+3+2 は 4/4 のノリとして扱う
            return 30.0 / u, num, 8, n
        self.unit_name = tr("16分")
        num, den = None, 16
        if L:
            if L % 4 == 0:
                num, den = L // 4, 4          # 16分8つ (3+3+2) = 2/4
            elif L % 2 == 0:
                num, den = L // 2, 8
            else:
                num, den = L, 16
            if num > 32:
                num = None
        return 15.0 / u, num, (den if num else None), n


class MidiPlayer(threading.Thread):
    """MIDI出力用。小節ごとに最新データから予定を組むので再生中の編集も反映される。"""

    def __init__(self, song, midi, start, a, b, loop):
        super().__init__(daemon=True)
        self.song, self.midi = song, midi
        self.start_t, self.a, self.b, self.loop = start, a, b, loop
        self.halt = threading.Event()
        self.seg = (time.perf_counter() + 0.05, start, 60.0 / (song.tempo_at(start) * PPQ))

    def current_tick(self):
        w, t, spt = self.seg
        return max(0.0, t + (time.perf_counter() - w) / spt)

    def stop(self):
        self.halt.set()

    def _wait(self, target, offs):
        while not self.halt.is_set():
            now = time.perf_counter()
            while offs and offs[0][0] <= now:
                _, n = heapq.heappop(offs)
                self.midi.send(0x80 | CH, n, 0)
            if now >= target:
                return
            nxt = min(target, offs[0][0]) if offs else target
            time.sleep(max(0.0, min(0.004, nxt - now)))

    def run(self):
        s, m, offs = self.song, self.midi, []
        m.send(0xC0 | CH, s.kit)
        tick, wall = self.start_t, self.seg[0]
        while not self.halt.is_set():
            b = min(self.b, s.total())
            if tick >= b:
                if self.loop and self.a < b:
                    tick = self.a
                    continue
                break
            bar = s.bar_at(tick)
            spt = 60.0 / (s.tempo_at_bar(bar) * PPQ)
            mend = min(s.bar_start(bar + 1), b)
            self.seg = (wall, tick, spt)
            ev = [(wall + (st - tick) * spt, n, v) for st, n, v in s.event_list() if tick <= st < mend]
            for when, n, v in ev:
                self._wait(when, offs)
                if self.halt.is_set():
                    break
                m.send(0x90 | CH, n, v)
                heapq.heappush(offs, (when + GATE * spt, n))
            end = wall + (mend - tick) * spt
            self._wait(end, offs)
            wall, tick = end, mend
        for _, n in offs:
            m.send(0x80 | CH, n, 0)
        m.send(0xB0 | CH, 123, 0)


# ================================================================ オーディオ (内蔵音源 / VST)
class Sequencer:
    """サンプル単位で正確にイベントを出す。リアルタイム再生とWAV書き出しで共用。"""

    def __init__(self, song, sr, start, a, b, loop, mapped=False):
        self.song, self.sr, self.mapped = song, sr, mapped
        self.cur, self.a, self.b, self.loop = float(start), a, b, loop
        self.offs = []
        self.abs = 0
        self.rev = None
        self.done = False

    def advance(self, frames):
        s = self.song
        if s.rev != self.rev:
            self.rev = s.rev
            self.ev = s.event_list(self.mapped)
            self.keys = [e[0] for e in self.ev]
        out = []
        pos, guard = 0.0, 0
        spt = self.sr * 60.0 / (s.tempo_at(int(self.cur)) * PPQ)
        while pos < frames - 1e-6 and not self.done and guard < 64:
            guard += 1
            b = min(self.b, s.total())
            if self.cur >= b - 1e-9:
                if self.loop and self.a < b:
                    self.cur = float(self.a)
                    continue
                self.done = True
                break
            bar = s.bar_at(int(self.cur))
            spt = self.sr * 60.0 / (s.tempo_at_bar(bar) * PPQ)     # 1tickあたりのサンプル数 (小節ごとのテンポ)
            seg = min((frames - pos) / spt, b - self.cur, max(1e-6, s.bar_start(bar + 1) - self.cur))
            lo = bisect.bisect_left(self.keys, self.cur)
            hi = bisect.bisect_left(self.keys, self.cur + seg)
            for st, n, v in self.ev[lo:hi]:
                off = min(frames - 1, int(pos + (st - self.cur) * spt + 0.5))
                out.append((off, bytes([0x90 | CH, n, v])))
                heapq.heappush(self.offs, (self.abs + off + GATE * spt, n))
            pos += seg * spt
            self.cur += seg
        end = self.abs + frames
        while self.offs and self.offs[0][0] < end:
            t, n = heapq.heappop(self.offs)
            out.append((max(0, min(frames - 1, int(t - self.abs + 0.5))), bytes([0x80 | CH, n, 0])))
        self.abs = end
        out.sort(key=lambda e: e[0])
        return out

    def finished(self):
        return self.done and not self.offs


class SynthKit:
    """numpy で合成するシンプルな GM ドラムキット"""
    _cache = {}
    PAN = {42: .3, 44: .3, 46: .3, 51: .35, 53: .35, 59: .35, 49: -.3, 57: .3, 55: -.15, 52: .4,
           50: -.25, 48: -.1, 47: .05, 45: .15, 43: .3, 41: .35, 54: .2, 56: -.2}
    LEVEL = {36: 1.0, 35: 1.0, 38: .85, 40: .8, 37: .55, 39: .7, 42: .45, 44: .4, 46: .45,
             49: .5, 57: .5, 55: .45, 52: .45, 51: .4, 59: .4, 53: .45}

    def __init__(self, sr):
        self.sr = sr
        self.voices = []

    @classmethod
    def sample(cls, n, sr):
        key = (n, sr)
        if key not in cls._cache:
            x = cls._gen(n, sr)
            x = x / (np.max(np.abs(x)) + 1e-9) * 0.9 * cls.LEVEL.get(n, .6)
            fade = min(len(x), int(sr * 0.004))
            x[-fade:] *= np.linspace(1, 0, fade)
            cls._cache[key] = x.astype(np.float32)
        return cls._cache[key]

    @staticmethod
    def _gen(n, sr):
        rng = np.random.default_rng(1000 + n)

        def T(d):
            return np.arange(int(d * sr)) / sr

        def noise(t):
            return rng.uniform(-1, 1, len(t))

        def hp(x, k=1):
            for _ in range(k):
                x = np.diff(x, prepend=0.0)
            return x

        def sine(t, f):
            f = np.broadcast_to(f, t.shape)
            return np.sin(2 * np.pi * np.cumsum(f) / sr)

        def metal(t, base):
            return sum(np.sign(np.sin(2 * np.pi * base * r * t + r)) for r in (1, 1.342, 1.2312, 1.6532, 1.9523, 2.1523)) / 6

        if n in (35, 36):
            t = T(.55)
            lo = 42 if n == 35 else 48
            body = sine(t, lo + 120 * np.exp(-t / .035)) * np.exp(-t / (.32 if n == 35 else .26))
            click = hp(noise(t)) * np.exp(-t / .003) * .5
            return body + click
        if n in (38, 40):
            t = T(.4)
            tone = sine(t, 185 + 40 * np.exp(-t / .01)) * np.exp(-t / .055) * .7 + sine(t, 330) * np.exp(-t / .03) * .3
            nz = hp(noise(t)) * np.exp(-t / (.13 if n == 38 else .08))
            return tone + nz * (.9 if n == 38 else 1.2)
        if n == 37:
            t = T(.12)
            return sine(t, 1700) * np.exp(-t / .01) + sine(t, 480) * np.exp(-t / .03) * .5 + hp(noise(t)) * np.exp(-t / .008) * .5
        if n == 39:
            t = T(.4)
            env = np.zeros_like(t)
            for i, s0 in enumerate((0, .011, .022, .031)):
                m = t >= s0
                env[m] += np.exp(-(t[m] - s0) / (.006 if i < 3 else .11))
            x = hp(noise(t))
            x = np.convolve(x, np.ones(3) / 3, "same")
            return x * env
        if n in (42, 44, 46):
            d = {42: (.15, .03), 44: (.12, .02), 46: (1.0, .28)}[n]
            t = T(d[0])
            x = hp(metal(t, 410) * .6 + noise(t) * .5, 2)
            return x * np.exp(-t / d[1])
        if n in (49, 57, 52, 55):
            dur, dec = (2.4, .8) if n != 55 else (1.0, .28)
            t = T(dur)
            x = hp(metal(t, 330 if n != 52 else 290) * .5 + noise(t) * .8, 2)
            att = np.minimum(1, t / .002)
            return x * np.exp(-t / dec) * att
        if n in (51, 59):
            t = T(1.8)
            x = hp(metal(t, 520) * .5 + noise(t) * .3, 2) * np.exp(-t / .55)
            return x + sine(t, 2650) * np.exp(-t / .5) * .08
        if n == 53:
            t = T(1.4)
            return sum(sine(t, f) * a for f, a in ((760, 1), (1140, .6), (1610, .45), (2390, .3))) * np.exp(-t / .55) \
                + hp(noise(t)) * np.exp(-t / .01) * .3
        toms = {41: 78, 43: 92, 45: 108, 47: 126, 48: 146, 50: 172}
        if n in toms:
            t = T(.7)
            f0 = toms[n]
            return sine(t, f0 * (1 + .45 * np.exp(-t / .035))) * np.exp(-t / .3) + hp(noise(t)) * np.exp(-t / .004) * .3
        if n == 56:
            t = T(.45)
            x = np.sign(np.sin(2 * np.pi * 545 * t)) + np.sign(np.sin(2 * np.pi * 815 * t))
            return hp(x) * np.exp(-t / .1)
        if n in (54, 69, 70, 82, 83):
            t = T(.25)
            x = hp(noise(t), 2)
            if n in (54, 83):
                x = x + metal(t, 2400) * .2
            return x * np.exp(-t / (.07 if n != 70 else .035))
        if n == 75:
            t = T(.15)
            return sine(t, 2500) * np.exp(-t / .02)
        if n in (76, 77):
            t = T(.2)
            return sine(t, 1180 if n == 76 else 860) * np.exp(-t / .03)
        if n in (80, 81):
            t = T(1.2 if n == 81 else .2)
            return (sine(t, 4200) + sine(t, 6300) * .5) * np.exp(-t / (.4 if n == 81 else .05))
        if n in (60, 61, 62, 63, 64, 65, 66):
            t = T(.4)
            f = {60: 400, 61: 300, 62: 330, 63: 290, 64: 210, 65: 450, 66: 330}[n]
            return sine(t, f * (1 + .2 * np.exp(-t / .02))) * np.exp(-t / (.04 if n == 62 else .14))
        t = T(.3)
        f = 220 * 2 ** ((n - 60) / 12)
        return sine(t, f) * np.exp(-t / .1) + hp(noise(t)) * np.exp(-t / .01) * .3

    def render(self, events, frames):
        out = np.zeros((frames, 2), np.float32)
        for off, msg in events:
            if msg[0] & 0xF0 != 0x90 or msg[2] == 0:
                continue
            n, v = msg[1], msg[2]
            if n in (42, 44):           # クローズでオープンHHを止める (チョーク)
                for vc in self.voices:
                    if vc[4] == 46:
                        cut = max(0, vc[1] + off)
                        a = vc[0][:cut + 64].copy()
                        a[cut:] *= np.linspace(1, 0, len(a) - cut)
                        vc[0] = a
            g = (v / 127.0) ** 1.6
            p = self.PAN.get(n, 0.0)
            self.voices.append([self.sample(n, self.sr), -off, g * (1 - p) ** .5 * .9, g * (1 + p) ** .5 * .9, n])
        keep = []
        for vc in self.voices:
            arr, pos = vc[0], vc[1]
            s0 = max(0, -pos)
            seg = arr[max(0, pos): max(0, pos + frames)]
            if len(seg):
                out[s0:s0 + len(seg), 0] += seg * vc[2]
                out[s0:s0 + len(seg), 1] += seg * vc[3]
            vc[1] = pos + frames
            if vc[1] < len(arr):
                keep.append(vc)
        self.voices = keep
        return out

    def reset(self):
        self.voices = []


class VSTInstrument:
    def __init__(self, plugin, sr):
        self.p, self.sr = plugin, sr

    def render(self, events, frames):
        msgs = [(msg, off / self.sr) for off, msg in events]
        a = self.p(msgs, duration=frames / self.sr, sample_rate=self.sr, num_channels=2,
                   buffer_size=frames, reset=False)
        a = np.asarray(a, dtype=np.float32)
        if a.ndim == 1:
            a = np.stack([a, a])
        if a.shape[0] == 1:
            a = np.vstack([a, a])
        a = a[:2].T
        if len(a) < frames:
            a = np.vstack([a, np.zeros((frames - len(a), 2), np.float32)])
        return a[:frames]

    def reset(self):
        try:
            self.p.reset()
        except Exception:
            pass


def _run_loop_pumper():
    """macOS: メインスレッドの処理ループ (CFRunLoop) を少しずつ回す関数を返す。
    BFD など、準備の続きを処理ループに任せるプラグインはこれが回っていないと動かない。"""
    if not IS_MAC:
        return lambda sec: time.sleep(sec)
    try:
        import ctypes as c
        cf = c.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        cf.CFRunLoopRunInMode.argtypes = [c.c_void_p, c.c_double, c.c_bool]
        cf.CFRunLoopRunInMode.restype = c.c_int32
        mode = c.c_void_p.in_dll(cf, "kCFRunLoopDefaultMode").value

        def pump(sec):
            cf.CFRunLoopRunInMode(mode, sec, False)
        return pump
    except Exception:
        return lambda sec: time.sleep(sec)


def _vst_child(aconn, cconn, path, state, sr):
    """別プロセス側: プラグインを読み込んで音を作る。ここで落ちても本体は落ちない。"""
    pump = _run_loop_pumper()
    try:
        pb = pedalboard()
        if not pb:
            raise RuntimeError(tr("pedalboard が見つかりません"))
        try:     # 裏で準備を続けるプラグインのために長めに待つ
            plug = pb.load_plugin(path, initialization_timeout=60)
        except TypeError:
            plug = pb.load_plugin(path)
        if state:
            try:
                plug.raw_state = base64.b64decode(state)
            except Exception:
                pass
        t0 = time.time()
        while time.time() - t0 < 1.5:         # 準備の続きを処理させる
            pump(0.05)
        inst = bool(getattr(plug, "is_instrument", True))
        cconn.send(("ready", getattr(plug, "name", "") or "", inst))
        if not inst:
            return
    except Exception as ex:
        try:
            cconn.send(("err", str(ex)))
        except Exception:
            pass
        return
    instr = VSTInstrument(plug, sr)

    def audio_loop():
        while True:
            try:
                msg = aconn.recv()
            except (EOFError, OSError):
                os._exit(0)
            if msg[0] == "render":
                try:
                    a = instr.render(msg[2], msg[3])
                except Exception:
                    a = np.zeros((msg[3], 2), np.float32)
                try:
                    aconn.send(("audio", msg[1], np.ascontiguousarray(a, np.float32).tobytes()))
                except (EOFError, OSError):
                    os._exit(0)
            elif msg[0] == "reset":
                instr.reset()
            elif msg[0] == "quit":
                os._exit(0)

    threading.Thread(target=audio_loop, daemon=True).start()
    while True:                      # メインスレッド: 処理ループを回しつつ、エディタなどの指示を待つ
        try:
            if not cconn.poll(0):
                pump(0.02)
                continue
            msg = cconn.recv()
        except (EOFError, OSError):
            os._exit(0)
        if msg[0] == "editor":
            err = None
            try:
                plug.show_editor()
            except Exception as ex:
                err = str(ex)
            cconn.send(("editor_closed", err))
        elif msg[0] == "state":
            try:
                st = base64.b64encode(bytes(plug.raw_state)).decode("ascii")
            except Exception:
                st = None
            cconn.send(("state", st))
        elif msg[0] == "quit":
            os._exit(0)


class VSTProcess:
    """本体側: 別プロセスのプラグインに音を作らせる (VSTInstrument と同じ使い方)"""

    def __init__(self, path, state, sr):
        import multiprocessing as mp
        ctx = mp.get_context("spawn")
        self.a, ca = ctx.Pipe()
        self.c, cc = ctx.Pipe()
        self.proc = ctx.Process(target=_vst_child, args=(ca, cc, path, state, sr), daemon=True)
        self.proc.start()
        ca.close()
        cc.close()
        self.path, self.sr = path, sr
        self.name = ""
        self.seq = 0
        self.pending = None
        self.backlog = []
        self.dead = False
        self.editor_open = False
        self.editor_err = None
        self.lock = threading.Lock()

    def wait_ready(self, timeout, pump):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                if self.c.poll(0.05):
                    m = self.c.recv()
                    if m[0] == "ready":
                        self.name = m[1]
                        return True, m[2]
                    if m[0] == "err":
                        self.close()
                        return False, m[1]
            except (EOFError, OSError):
                break
            if not self.proc.is_alive():
                break
            pump()
        alive = self.proc.is_alive()
        code = self.proc.exitcode
        self.close()
        if alive:
            return False, tr("読み込みに時間がかかりすぎたため中止しました")
        return False, tr("プラグインが読み込み中に異常終了しました (終了コード %s)。\nこのプラグインは Tsucchi では使えないようです。") % code

    def _send_audio(self, msg):
        with self.lock:
            self.a.send(msg)

    def render(self, events, frames, wait=None):
        z = np.zeros((frames, 2), np.float32)
        if self.dead:
            return z
        try:
            if self.pending is None:
                ev = self.backlog + list(events)
                self.backlog = []
                self.seq += 1
                self.pending = self.seq
                self._send_audio(("render", self.seq, ev, frames))
            else:                                   # 前の分がまだ返ってこない
                self.backlog += [(0, m) for _, m in events]
                del self.backlog[:-256]
            t = (frames / float(self.sr)) * 0.9 if wait is None else wait
            if self.a.poll(t):
                m = self.a.recv()
                if m[0] == "audio" and m[1] == self.pending:
                    self.pending = None
                    arr = np.frombuffer(m[2], np.float32).reshape(-1, 2)
                    if len(arr) >= frames:
                        return arr[:frames]
                    z[:len(arr)] = arr
            return z
        except (EOFError, OSError, ValueError):
            self.dead = True
            return z

    def sync(self, timeout=5.0):
        """返ってきていない分を待って捨てる (WAV書き出しの前など)"""
        if self.pending is not None and not self.dead:
            try:
                if self.a.poll(timeout):
                    self.a.recv()
            except (EOFError, OSError):
                self.dead = True
            self.pending = None
        self.backlog = []

    def reset(self):
        try:
            self._send_audio(("reset",))
        except Exception:
            self.dead = True

    def alive(self):
        return not self.dead and self.proc.is_alive()

    def open_editor(self):
        if self.editor_open:
            return
        try:
            self.c.send(("editor",))
            self.editor_open = True
        except Exception:
            self.dead = True

    def poll_ctrl(self):
        """エディタが閉じられたかなどを確認。閉じられたら True"""
        closed = False
        try:
            while self.c.poll(0):
                m = self.c.recv()
                if m[0] == "editor_closed":
                    self.editor_open = False
                    self.editor_err = m[1]
                    closed = True
        except (EOFError, OSError):
            self.dead = True
        return closed

    def get_state(self, timeout=3.0):
        if self.editor_open or not self.alive():
            return None
        try:
            self.c.send(("state",))
            t0 = time.time()
            while time.time() - t0 < timeout:
                if self.c.poll(0.05):
                    m = self.c.recv()
                    if m[0] == "state":
                        return m[1]
                    if m[0] == "editor_closed":
                        self.editor_open = False
        except (EOFError, OSError):
            self.dead = True
        return None

    def close(self):
        for conn in (self.a, self.c):
            try:
                conn.send(("quit",))
            except Exception:
                pass
        try:
            self.proc.join(1.0)
            if self.proc.is_alive():
                self.proc.terminate()
                self.proc.join(1.0)
        except Exception:
            pass
        self.dead = True


class AudioEngine:
    """sounddevice の出力ストリームを常時開き、試聴と再生を合成する"""

    def __init__(self, device=None):
        self.device = device
        dev = sd.query_devices(device, "output")
        self.sr = int(dev["default_samplerate"]) or 48000
        self.instr = SynthKit(self.sr)
        self.paused = False
        self.seq = None
        self.q = deque()
        self.offs = []
        self.abs = 0
        self.gain = 0.8
        self.error = None
        self.stream = sd.OutputStream(samplerate=self.sr, channels=2, dtype="float32", blocksize=512,
                                      latency="low", callback=self._cb, device=device)
        self.stream.start()

    def latency(self):
        try:
            return float(self.stream.latency)
        except Exception:
            return 0.0

    def _cb(self, outdata, frames, tinfo, status):
        try:
            if self.paused:
                outdata.fill(0)
                return
            ev = []
            while self.q:
                n, v = self.q.popleft()
                ev.append((0, bytes([0x90 | CH, n, v])))
                heapq.heappush(self.offs, (self.abs + GATE, n))
            end = self.abs + frames
            while self.offs and self.offs[0][0] < end:
                t, n = heapq.heappop(self.offs)
                ev.append((max(0, int(t - self.abs)), bytes([0x80 | CH, n, 0])))
            self.abs = end
            seq = self.seq
            if seq is not None:
                ev += seq.advance(frames)
                if seq.finished():
                    self.seq = None
            ev.sort(key=lambda e: e[0])
            a = self.instr.render(ev, frames)
            np.clip(a * self.gain, -1, 1, out=outdata)
        except Exception as ex:
            self.error = ex
            outdata.fill(0)

    def preview(self, n, v):
        self.q.append((n, v))

    def close(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


def find_plugins():
    """一般的な場所から VST3 / AU を探す"""
    home = os.path.expanduser("~")
    if IS_WIN:
        dirs = [os.path.join(os.environ.get("CommonProgramFiles", r"C:\Program Files\Common Files"), "VST3")]
    elif IS_MAC:
        dirs = ["/Library/Audio/Plug-Ins/VST3", home + "/Library/Audio/Plug-Ins/VST3",
                "/Library/Audio/Plug-Ins/Components", home + "/Library/Audio/Plug-Ins/Components"]
    else:
        dirs = [home + "/.vst3", "/usr/lib/vst3", "/usr/local/lib/vst3"]
    found = []
    for d in dirs:
        if not os.path.isdir(d):
            continue
        for root, subdirs, files in os.walk(d):
            for nm in list(subdirs) + files:
                if nm.lower().endswith((".vst3", ".component")):
                    found.append(os.path.join(root, nm))
                    if nm in subdirs:
                        subdirs.remove(nm)
            if root.count(os.sep) - d.count(os.sep) >= 2:
                subdirs[:] = []
    return sorted(set(found), key=lambda p: os.path.basename(p).lower())


# ================================================================ 画面
THEMES = {
    "dark": dict(
        C_BG="#15171c", C_PANEL="#1e2128", C_BAR="#1b1e24", C_FIELD="#242832", C_BORDER="#363b46",
        C_BEAT_A="#23262d", C_BEAT_B="#2f333d", C_SELROW="#262d39",
        C_STEP="#0f1114", C_BEAT="#6a7385", C_MEAS="#b4bccc", C_ROWLINE="#15171b",
        C_ACC="#ff8a3d", C_SELRUL="#3a2d22", C_TEXT="#e6e8ec", C_DIM="#9aa1ad", C_PLAY="#ffffff",
        C_CURSOR="#ffcf4a", C_HOVER="#2c313b", C_PRESSED="#2e3440", C_TROUGH="#2a2f39", C_SELBG="#3a4252",
        C_STATUS="#c3c8d1", C_ON_ACC="#1a1208", C_ACC_PRESS="#e8742a", C_ACC_HOVER="#ff9d5c",
        C_LOOP_BG="#2a2119", C_LOOP_FG="#ffb070", C_SEP="#2c3039", C_SEP2="#3a404c", C_LANE="#181a20",
        C_SELHDR="#2c3443", C_HDRLINE="#262a32", C_HI="#ffffff", C_RULSEL_TEXT="#ffd2ad", C_LANELINE="#24272e"),
    "light": dict(
        C_BG="#f7f8fa", C_PANEL="#eceef2", C_BAR="#e4e7ec", C_FIELD="#ffffff", C_BORDER="#bfc5cf",
        C_BEAT_A="#fbfbfc", C_BEAT_B="#e6e9ee", C_SELROW="#dfe7f5",
        C_STEP="#d2d6dd", C_BEAT="#8d95a4", C_MEAS="#3f4654", C_ROWLINE="#dde0e6",
        C_ACC="#f07a2a", C_SELRUL="#ffe0c6", C_TEXT="#1f2329", C_DIM="#626a77", C_PLAY="#1f2329",
        C_CURSOR="#d99a00", C_HOVER="#dce0e7", C_PRESSED="#cfd5de", C_TROUGH="#d3d8df", C_SELBG="#c9d6ee",
        C_STATUS="#3a404c", C_ON_ACC="#1a1208", C_ACC_PRESS="#d9661a", C_ACC_HOVER="#ff9450",
        C_LOOP_BG="#ffe6d2", C_LOOP_FG="#b8520c", C_SEP="#d0d4db", C_SEP2="#bfc5cf", C_LANE="#f2f3f6",
        C_SELHDR="#d5e1f6", C_HDRLINE="#d6dae1", C_HI="#000000", C_RULSEL_TEXT="#a3480b", C_LANELINE="#e2e5ea"),
}
_BOOT = load_config()
THEME = _BOOT.get("theme", "dark") if _BOOT.get("theme") in THEMES else "dark"
globals().update(THEMES[THEME])

MOD = "Command" if IS_MAC else "Control"
MODL = "⌘" if IS_MAC else "Ctrl+"
if IS_WIN:
    FONT = ("Yu Gothic UI", 9)
elif IS_MAC:
    FONT = ("Hiragino Sans", 12)
else:
    FONT = ("Noto Sans CJK JP", 10)
FONTB = (FONT[0], FONT[1], "bold")
FONTL = (FONT[0], FONT[1] + 2, "bold")

GHOST_KEY = "Option" if IS_MAC else "Ctrl"
HELP = tr("""■ 打ち込み (グリッド)
  クリック / ドラッグ … ノートを置く (置いてある所から始めると消すモード)
  Shift + クリック … アクセント (ツールバーの「Shift」の値)
  {g} + クリック … ゴースト (ツールバーの「{g}」の値)
  右クリック / ドラッグ … 消す
  ホイール … 上下 / Shift+ホイール … 左右 / {m}ホイール … ズーム (設定メニューで上下と左右を入れ替え可)

■ 編集モード (ツールバー2段目の左のアイコン / P・S キー)
  鉛筆 (P) … 上の通り打ち込み
  選択 (S) … 空いた所からドラッグで四角く囲んで選ぶ / Shift+クリックで追加・解除
             選んだノートをドラッグで移動 (グリッド単位、上下で別の音色へ) / ←→ で1マス移動 / ↑↓ で強弱
             {m}C コピー → 空いた所をクリック (オレンジの点線が貼り付け位置) → {m}V 貼り付け
             {m}D で直後に複製 / Delete で削除 / 右クリックでメニュー / {m}A で全ノート
  消すとき … どちらのモードでも右クリック (ドラッグでまとめて消す)。選択モードでは Delete でも消せます

■ 曲の途中で拍子・テンポを変える (ルーラーを右クリック)
  「N小節目から拍子を変える…」: 7/8、4/4 (3+3+2)、3/16 3/16 2/16 (並びを小節ごとにくり返す) など
  「N小節目からテンポを変える…」/「変更を消す」。ルーラーにオレンジで表示されます。
  ツールバーのテンポ・拍子・まとまり・タップは、黄色いカーソル (再生開始位置) のある区間を変更します。

■ 拍のまとまり (ツールバーの「まとまり」)
  3+3+2 のように入れると、グリッドとルーラーの拍の線がその区切りになります (空欄で普通の拍)。
  単位は1小節の長さから自動で決まります: 2/4 に 3+3+2 → 16分音符、4/4 に 3+3+2 → 8分音符、7/8 に 2+2+3 → 8分音符。
  タップで「まとまり」を判定したときは自動で設定されます。

■ ベロシティ (下のレーン)
  左の音色名をクリックした行のベロシティを表示。なぞった線の高さに揃う。

■ 小節範囲 (上のルーラー)
  クリック … 再生開始位置   ドラッグ / Shift+クリック … 範囲選択 (ループ範囲)
  {m}C / {m}X / {m}V … コピー / 切り取り / 貼り付け(上書き)
  {m}D … 直後に複製   Delete … 消去

■ 音色の行 (左)
  クリック … 試聴して選択   「M」… ミュート (再生のみ)   右クリック … 移動・非表示・クリア
  音色名を上下にドラッグで並べ替え。  キット → 表示する音色… で行の追加/削除

■ 音源 (ツールバー右の「音源」)
  内蔵ドラム音源 / VST3・AUプラグイン / MIDI出力 を切り替え。
  VST を読み込むと「エディタ」で音色を設定できます (エディタを閉じると操作に戻ります)。
  macOS/Linux の MIDI出力は「仮想ポート Tsucchi」を選ぶと GarageBand や DAW から受け取れます。
  (GarageBand は特別な設定なしで、選んでいるソフトウェア音源トラックが鳴ります)

■ タップテンポ
  「タップテンポ」ボタン (T キー) を4分音符で叩くとテンポが決まります。
  MIDI パッドは、タップテンポを1回押して「タップ中」になってから叩いたときだけテンポに使います
  (2秒あくとタップ終了。ふだんパッドを叩いてもテンポは変わりません)。
  間隔が急に変わると数え直すので、途中でずれてもすぐ戻ります。2秒あくとやり直し。

■ MIDI パッドで打ち込む (再生 → MIDI入力 でパッドを選ぶ)
  叩くとその音が鳴ります (「叩いたパッドの音を鳴らす」でオフにできます)。
  ● 録音 (R キー): 再生しながら叩いた音を記録します。グリッドに合わせて置きます (メニューでオフにもできます)。
    ループ再生中は重ねて録音できます。もう一度押すか Space で止めます。
  ステップ録音: 叩くたびにカーソル位置に置いて、グリッド1つ分進みます。同時に叩くと同じ位置 (和音)。
    → で休符 (1つ進む)、← で戻る、Esc で終了。グリッドの細かさで音符の長さが変わります。
  ドラムマップで送り先を変えている行は、その番号で入ってきたパッドの行に入ります。

■ 拍子とまとまりの入力
  「タップ拍子」を押して (または J / F キーをいきなり押しても) 入力を始め、1小節分を
  J (まとまりの頭) と F (それ以外) で入れます。リズムは関係ありません。
  手を止めると決定します (タップ拍子 か Enter ですぐ決定、BackSpace で1つ戻す、Esc でやめる)。
  例: ●・・●・・●・ → 4/4 (3+3+2)、●・・●・・●・・●・ → 3+3+3+2/8、●・●・●・・ → 2+2+3/8
  1打 = 8分音符 (入力中に Tab で 16分に切替)。2小節以上続けて叩いても、くり返しの1回分になります。
  MIDI パッドは、タップ拍子を押して入力を始めてから叩いたときだけ使います。
  登録しなければ、入力中に最初に叩いたパッドが「頭」、ほかのパッドが「・」です。
  決まったパッドにしたいときは「再生 → MIDI入力」で「頭 ●」「刻み ・」のパッドを登録します。

■ その他
  Space … 再生 / 停止   Home / Enter … 先頭へ   {m}Z / {m}Y … 元に戻す / やり直し
  {m}S … 保存   {m}E … MIDI書き出し (ch10 / SMF1)
  スウィング 50% = ストレート、66% ≒ 3連のハネ
""").format(g=GHOST_KEY, m=MODL)


def _png_rgba(w, h, px):
    """RGBA の画素 (行ごとの bytes) から PNG を作る (Tk 8.6 は PNG の透明度に対応)"""
    import struct
    import zlib

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + row for row in px)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def round_rect_image(r, fill, border, bw=1, ss=4, w=None, h=None):
    """角の丸い四角 (9分割で伸ばして使う)。真ん中を大きめにしておくと、
    伸ばすときに小さく並べ直す回数が減って描画が軽い。縁の丸い所だけ ss 倍で計算してなめらかにする"""
    import base64
    w = w or 2 * r + 64
    h = h or 2 * r + 24
    hx = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    fc, bc = hx(fill), hx(border)
    fillpx, borderpx = bytes(fc + [255]), bytes(bc + [255])
    rows = []
    for y in range(h):
        if y < bw or y >= h - bw:
            row = bytearray(borderpx * w)
        else:
            row = bytearray(borderpx * bw + fillpx * (w - 2 * bw) + borderpx * bw)
        rows.append(row)
    n = ss * ss
    for y in list(range(r + 1)) + list(range(h - r - 1, h)):      # 四隅だけ計算し直す
        for x in list(range(r + 1)) + list(range(w - r - 1, w)):
            outer = inner = 0
            for sy in range(ss):
                for sx in range(ss):
                    px_, py_ = x + (sx + 0.5) / ss, y + (sy + 0.5) / ss
                    cx = min(max(px_, r), w - r)
                    cy = min(max(py_, r), h - r)
                    d2 = (px_ - cx) ** 2 + (py_ - cy) ** 2
                    if d2 <= r * r:
                        outer += 1
                        ri = max(0.0, r - bw)
                        cx2 = min(max(px_, bw + ri), w - bw - ri)
                        cy2 = min(max(py_, bw + ri), h - bw - ri)
                        if bw <= px_ <= w - bw and bw <= py_ <= h - bw and \
                                (px_ - cx2) ** 2 + (py_ - cy2) ** 2 <= ri * ri:
                            inner += 1
            a_out = outer / n
            t = inner / outer if outer else 0
            col = [int(bc[i] + (fc[i] - bc[i]) * t) for i in range(3)]
            rows[y][4 * x:4 * x + 4] = bytes(col + [int(255 * a_out)])
    return base64.b64encode(_png_rgba(w, h, [bytes(rw) for rw in rows])).decode()


def arrow_image(w, h, color, up=False, ss=4):
    """小さな三角 (プルダウン・数字の欄の矢印)"""
    import base64
    c = [int(color[i:i + 2], 16) for i in (1, 3, 5)]
    tw, th = w * 0.62, h * 0.42
    x0, y0 = (w - tw) / 2, (h - th) / 2
    rows = []
    for y in range(h):
        row = bytearray()
        for x in range(w):
            n = 0
            for sy in range(ss):
                for sx in range(ss):
                    px_, py_ = x + (sx + 0.5) / ss, y + (sy + 0.5) / ss
                    t = (py_ - y0) / th
                    if up:
                        t = 1 - t
                    if 0 <= t <= 1 and abs(px_ - w / 2) <= (1 - t) * tw / 2:
                        n += 1
            row += bytes(c + [int(255 * n / (ss * ss))])
        rows.append(bytes(row))
    return base64.b64encode(_png_rgba(w, h, rows)).decode()


def apply_round_style(root, st):
    """ボタン・入力欄・枠を角丸にする (画像で描く)。うまくいかない環境では四角のまま"""
    S = max(1.0, root.winfo_fpixels("1i") / 96.0)
    R, RB = int(round(6 * S)), int(round(9 * S))
    keep = root._round_imgs = []

    def img(fill, border, r=R):
        im = tk.PhotoImage(master=root, data=round_rect_image(r, fill, border))
        keep.append(im)
        return im

    def elem(name, states, r=R, pad=(3, 2)):
        base = img(*states[0][1], r=r)
        spec = [(st_, img(*c, r=r)) for st_, c in states[1:]]
        # 画像は大きめ (伸ばすのが軽い) だが、最小の大きさは角が収まる分だけにする
        st.element_create(name, "image", base, *spec, border=r + 1, padding=pad, sticky="nsew",
                          width=2 * r + 4, height=2 * r + 4)

    btn_inner = [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]
    looks = {
        "TButton": [(None, (C_FIELD, C_BORDER)), ("disabled", (C_BAR, C_BORDER)),
                    ("pressed", (C_PRESSED, C_BORDER)), ("active", (C_HOVER, C_BORDER))],
        "Accent.TButton": [(None, (C_ACC, C_ACC)), ("pressed", (C_ACC_PRESS, C_ACC_PRESS)),
                           ("active", (C_ACC_HOVER, C_ACC_HOVER))],
        "Tap.TButton": [(None, (C_FIELD, C_ACC)), ("pressed", (C_ACC, C_ACC)), ("active", (C_LOOP_BG, C_ACC))],
        "Rec.TButton": [(None, (C_FIELD, C_BORDER)), ("pressed", ("#d9534f", "#d9534f")),
                        ("active", (C_HOVER, C_BORDER))],
    }
    for i, (style, states) in enumerate(looks.items()):
        name = "R%d.rbutton" % i
        elem(name, states)
        st.layout(style, [(name, {"sticky": "nswe", "children": btn_inner})])
    elem("R.rtool", [(None, (C_FIELD, C_BORDER)), ("selected", (C_LOOP_BG, C_ACC)),
                     ("pressed", (C_PRESSED, C_BORDER)), ("active", (C_HOVER, C_BORDER))])
    st.layout("Loop.Toolbutton", [("R.rtool", {"sticky": "nswe", "children": [
        ("Toolbutton.padding", {"sticky": "nswe", "children": [("Toolbutton.label", {"sticky": "nswe"})]})]})])
    for s_ in ("TButton", "Accent.TButton", "Tap.TButton", "Rec.TButton", "Loop.Toolbutton"):
        st.configure(s_, padding=(7, 1))
    # 入力欄 (数字・プルダウン)
    elem("R.rfield", [(None, (C_FIELD, C_BORDER)), ("focus", (C_FIELD, C_ACC)), ("disabled", (C_BAR, C_BORDER))],
         pad=(4, 1))
    # 矢印も画像にする (四角い矢印ボタンを描かせない)
    aw, ah = int(round(12 * S)), int(round(8 * S))

    def arrow(name, up, h):
        a = tk.PhotoImage(master=root, data=arrow_image(aw, h, C_TEXT, up))
        d = tk.PhotoImage(master=root, data=arrow_image(aw, h, C_DIM, up))
        keep.extend((a, d))
        st.element_create(name, "image", a, ("disabled", d), ("pressed", d), border=0, padding=(2, 0), sticky="")
    arrow("R.cdown", False, int(round(10 * S)))
    arrow("R.up", True, ah)
    arrow("R.down", False, ah)
    names = {"Spinbox.uparrow": "R.up", "Spinbox.downarrow": "R.down"}

    def swap(layout):
        out = []
        for nm, opt in layout:
            opt = dict(opt)
            if "children" in opt:
                opt["children"] = swap(opt["children"])
            out.append(("R.rfield" if nm.endswith(".field") else names.get(nm, nm), opt))
        return out
    for s_ in ("TEntry", "TSpinbox"):
        st.layout(s_, swap(st.layout(s_)))
    st.layout("TCombobox", [("R.rfield", {"sticky": "nswe", "children": [
        ("R.cdown", {"side": "right", "sticky": "ns"}),
        ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [
            ("Combobox.textarea", {"sticky": "nswe"})]})]})])
    # 画像のない角は、まわりの色 (ツールバーの色) で見せる
    for s_ in ("TButton", "Accent.TButton", "Tap.TButton", "Rec.TButton", "Loop.Toolbutton",
               "TEntry", "TSpinbox", "TCombobox"):
        st.configure(s_, background=C_BAR)
    for s_ in ("TButton", "Accent.TButton", "Tap.TButton", "Rec.TButton", "Loop.Toolbutton", "TCombobox",
               "TSpinbox"):
        st.map(s_, background=[])
    # 再生まわりを囲む枠 (中はツールバーと同じ色、フチだけ)
    elem("R.rbox", [(None, (C_BAR, C_BORDER))], r=RB, pad=(0, 0))
    st.layout("Box.TFrame", [("R.rbox", {"sticky": "nswe"})])
    st.configure("Box.TFrame", padding=(int(5 * S), int(4 * S)))
    return True


def setup_style(root):
    st = ttk.Style(root)
    st.theme_use("clam")
    st.configure(".", background=C_BAR, foreground=C_TEXT, fieldbackground=C_FIELD, bordercolor=C_BORDER,
                 lightcolor=C_FIELD, darkcolor=C_FIELD, troughcolor=C_TROUGH, focuscolor=C_ACC,
                 selectbackground=C_SELBG, selectforeground=C_TEXT, insertcolor=C_TEXT,
                 arrowcolor=C_TEXT, font=FONT)
    st.configure("TFrame", background=C_BAR)
    st.configure("Menu.TFrame", background=C_PANEL)
    st.configure("TLabel", background=C_BAR, foreground=C_TEXT)
    st.configure("Dim.TLabel", foreground=C_DIM)
    st.configure("Status.TLabel", background=C_PANEL, foreground=C_STATUS)
    st.configure("StatusDim.TLabel", background=C_PANEL, foreground=C_DIM)
    st.configure("TButton", background=C_FIELD, padding=(8, 2))
    st.map("TButton", background=[("pressed", C_PRESSED), ("active", C_HOVER)])
    st.configure("Accent.TButton", background=C_ACC, foreground=C_ON_ACC, bordercolor=C_ACC,
                 lightcolor=C_ACC, darkcolor=C_ACC, font=FONTB, padding=(10, 2))
    st.map("Accent.TButton", background=[("pressed", C_ACC_PRESS), ("active", C_ACC_HOVER)])
    # タップ系: ふだんはオレンジの枠と文字だけ、押している間 (タップ中・入力中) は塗りつぶす
    st.configure("Tap.TButton", background=C_FIELD, foreground=C_ACC, bordercolor=C_ACC,
                 lightcolor=C_FIELD, darkcolor=C_FIELD, font=FONTB, padding=(10, 2))
    st.map("Tap.TButton", background=[("pressed", C_ACC), ("active", C_LOOP_BG)],
           foreground=[("pressed", C_ON_ACC)], lightcolor=[("pressed", C_ACC)], darkcolor=[("pressed", C_ACC)])
    st.configure("Rec.TButton", background=C_FIELD, foreground="#d9534f", padding=(8, 2))
    st.map("Rec.TButton", background=[("pressed", "#d9534f"), ("active", C_HOVER)],
           foreground=[("pressed", "#ffffff")])
    st.configure("Loop.Toolbutton", background=C_FIELD, foreground=C_TEXT, padding=(8, 2), bordercolor=C_BORDER)
    st.map("Loop.Toolbutton", background=[("selected", C_LOOP_BG), ("active", C_HOVER)],
           foreground=[("selected", C_LOOP_FG)], bordercolor=[("selected", C_ACC)])
    st.configure("TCheckbutton", background=C_BAR, foreground=C_TEXT)
    st.map("TCheckbutton", background=[("active", C_BAR)])
    st.configure("TCombobox", fieldbackground=C_FIELD, background=C_FIELD, foreground=C_TEXT, arrowcolor=C_TEXT)
    st.map("TCombobox", fieldbackground=[("readonly", C_FIELD)], foreground=[("readonly", C_TEXT)],
           selectbackground=[("readonly", C_FIELD)], selectforeground=[("readonly", C_TEXT)],
           background=[("readonly", C_FIELD), ("active", C_HOVER), ("pressed", C_HOVER)],
           arrowcolor=[("disabled", C_DIM), ("readonly", C_TEXT)])
    st.map("TSpinbox", background=[("readonly", C_FIELD), ("active", C_HOVER), ("pressed", C_HOVER)])
    st.configure("TSpinbox", fieldbackground=C_FIELD, background=C_FIELD, foreground=C_TEXT, arrowcolor=C_TEXT)
    st.configure("Horizontal.TScale", background=C_ACC, troughcolor=C_BORDER, bordercolor=C_BAR,
                 lightcolor=C_ACC, darkcolor=C_ACC)
    for o in ("Vertical", "Horizontal"):
        st.configure(o + ".TScrollbar", background=C_TROUGH, troughcolor=C_BG, arrowcolor=C_DIM,
                     bordercolor=C_BG, lightcolor=C_TROUGH, darkcolor=C_TROUGH)
    root.option_add("*TCombobox*Listbox.background", C_FIELD)
    root.option_add("*TCombobox*Listbox.foreground", C_TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", C_ACC)
    root.option_add("*TCombobox*Listbox.selectForeground", C_ON_ACC)
    root.option_add("*TCombobox*Listbox.font", FONT)
    root.configure(bg=C_BAR)
    st.configure("Box.TFrame", background=C_PANEL, borderwidth=1, relief="solid", bordercolor=C_BORDER,
                 padding=4)
    global ROUNDED
    try:
        ROUNDED = _BOOT.get("rounded", True) and apply_round_style(root, st)
    except Exception as e:                  # 古い Tk など: 四角いまま使う
        ROUNDED = False
        print("round style:", e)


ROUNDED = False


class FlowBar(ttk.Frame):
    """ツールバー: 中身を「まとまり」(group) ごとに左から並べ、入りきらなければ次の段へ折り返す"""

    def __init__(self, master, gap=18, pad=8, vgap=6, **kw):
        super().__init__(master, **kw)
        self.groups, self.gap, self.pad, self.vgap = [], gap, pad, vgap
        self._last_width = None          # (名前に _w は使えない: tkinter の内部で使っている)
        self.bind("<Configure>", self._on_configure)

    def group(self, newline=False):
        """newline=True: 広い画面でもここで改行する (今までの2段の区切り)"""
        f = ttk.Frame(self)
        self.groups.append((f, newline))
        return f

    def _on_configure(self, e):
        if e.width != self._last_width:
            self._last_width = e.width
            self.layout()

    def layout(self):
        """段ごとに並べ、同じ段のまとまりの間に細い縦線を引く。段の中では縦の中央にそろえる"""
        W = max(1, self.winfo_width()) - 2 * self.pad
        rows, cur, x = [], [], 0
        for f, nl in self.groups:
            w = f.winfo_reqwidth()
            if cur and (nl or x + w > W):
                rows.append(cur)
                cur, x = [], 0
            cur.append(f)
            x += w + self.gap
        if cur:
            rows.append(cur)
        seps = getattr(self, "_seps", [])
        for sp in seps:
            sp.place_forget()
        k, y = 0, 0
        for row in rows:
            rowh = max(f.winfo_reqheight() for f in row)
            x = 0
            for i, f in enumerate(row):
                if i:
                    if k >= len(seps):
                        seps.append(tk.Frame(self, width=1, bg=C_BORDER))
                    seps[k].place(x=self.pad + x - self.gap // 2, y=self.pad + y + 3, width=1, height=rowh - 6)
                    k += 1
                f.place(x=self.pad + x, y=self.pad + y + (rowh - f.winfo_reqheight()) // 2)
                x += f.winfo_reqwidth() + self.gap
            y += rowh + self.vgap
        self._seps = seps
        self.configure(height=y - self.vgap + 2 * self.pad)


class Tooltip:
    """アイコンだけのボタンに、マウスを乗せると説明を出す"""

    def __init__(self, widget, text):
        self.w, self.text, self.tip, self.job = widget, text, None, None
        try:
            widget.bind("<Enter>", self.enter, add="+")
            widget.bind("<Leave>", self.leave, add="+")
            widget.bind("<ButtonPress>", self.leave, add="+")
        except Exception:
            pass

    def enter(self, e=None):
        self.job = self.w.after(450, self.show)

    def show(self):
        if self.tip:
            return
        x = self.w.winfo_rootx() + 4
        y = self.w.winfo_rooty() + self.w.winfo_height() + 4
        self.tip = tk.Toplevel(self.w)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry("+%d+%d" % (x, y))
        tk.Label(self.tip, text=self.text, bg=C_HOVER, fg=C_TEXT, font=FONT, padx=8, pady=3,
                 relief="solid", bd=1).pack()

    def leave(self, e=None):
        if self.job:
            self.w.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


class App:
    def __init__(self, root):
        self.root = root
        self.S = max(1.0, root.winfo_fpixels("1i") / 96.0)
        S = self.S
        self.RH = int(24 * S)
        self.HW = int(176 * S)
        self.RUL = int(28 * S)
        self.LH = int(100 * S)
        self.cfg = load_config()

        self.song = Song()
        self.path = None
        self.dirty = False
        self.undo_stack, self.redo_stack = [], []
        self.sel = None
        self.start_tick = 0
        self.sel_row = 38
        self.ppb = 96 * S
        self.res = 16
        self.clip = None
        self.note_items = {}
        self.drag = None
        self.selnotes = set()        # 選択モードで選んだノート {(行, tick)}
        self.note_clip = None        # ノート単位のコピー
        self.clip_kind = None        # 最後にコピーしたもの "notes" / "measures"
        self.paste_tick = None       # 選択モードでクリックした貼り付け位置
        self.sdrag = None
        self.r_anchor, self.r_moved = None, False
        self.l_last = (0, 0)
        self._poll_id = None
        self.player = None          # MidiPlayer
        self.playing_audio = False
        self.play_start = 0
        self.exporting = False

        self.midi = MidiOut()
        self.midi_in = MidiIn(self.midi.cm)
        self.learn_pad = None
        self.rec = False
        self.row_hits = {}
        self._hit_after = None
        self.rec_count = 0
        self.step_rec = False
        self.srec_pos = None
        self.srec_t = None
        self.row_drag = None
        self.tap_last = None
        self._tap_after = None
        self.step_first_note = None
        self._step_after = None
        self.step_on = False
        self.step_taps = []
        self.step_unit = 8
        self.last_midi = None
        self.tapper = TapTempo()
        self.tempo_tap = TempoTap()
        self.engine = None          # AudioEngine
        self.vst = None             # pedalboard plugin
        self.vst_name = ""
        self.out = ("none",)        # ("synth",) / ("vst",) / ("midi", key) / ("none",)

        self.v_norm = tk.IntVar(value=100)
        self.v_acc = tk.IntVar(value=127)
        self.v_ghost = tk.IntVar(value=40)
        self.loop = tk.BooleanVar(value=True)
        self.follow = tk.BooleanVar(value=True)
        self.swing_export = tk.BooleanVar(value=True)
        self.map_export = tk.BooleanVar(value=True)
        self.mode = tk.StringVar(value="pencil")
        self.wheel_mode = tk.StringVar(value=self.cfg.get("wheel", "v"))

        setup_style(root)
        self.build_ui()
        self.root.after_idle(self.flow.layout)
        self.sync_vars()
        self.redraw_all()
        self.update_title()
        self.init_output()
        self.root.after(400, self.watchdog)
        self.root.after(15, self.poll_midi_in)
        if self.cfg.get("midi_in"):
            self.set_midi_in(tuple(self.cfg["midi_in"]), quiet=True)
        lm = self.cfg.get("last_map")
        if lm and os.path.exists(lm):          # 前回使ったドラムマップを使う
            try:
                with open(lm, encoding="utf-8") as f:
                    self.song.apply_map_json(json.load(f))
                self.redraw_all()
                self.update_out_label()
            except Exception:
                pass

    # ------------------------------------------------ UI
    @property
    def ppx(self):
        return self.ppb / PPQ

    def build_ui(self):
        r = self.root
        r.title("%s — %s" % (APP, APP_SUB))
        self.set_window_icon()
        r.geometry("%dx%d" % (int(1280 * self.S), int(780 * self.S)))
        r.minsize(int(480 * self.S), int(400 * self.S))
        r.protocol("WM_DELETE_WINDOW", self.quit)
        if IS_MAC:
            r.createcommand("tk::mac::Quit", self.quit)
        self.build_menu()

        # ツールバーは「まとまり」ごとに並べ、ウィンドウが狭いときは自動で折り返す
        self.flow = FlowBar(r, gap=int(18 * self.S), pad=int(8 * self.S))
        self.flow.grid(row=0, column=0, sticky="ew")
        tk.Frame(r, bg=C_SEP, height=1).grid(row=1, column=0, sticky="ew")
        G = self.flow.group

        def lbl(p, t, padl=14):
            ttk.Label(p, text=t, style="Dim.TLabel").pack(side="left", padx=(padl, 6))

        self._fields = []        # 数字などを打つ欄 (ショートカットを効かせるため後でまとめて設定)
        num_ok = r.register(lambda P: all(c in "0123456789." for c in P))

        def spin(p, var, lo, hi, w, cb, inc=1):
            s = ttk.Spinbox(p, from_=lo, to=hi, increment=inc, width=w, textvariable=var, command=cb, font=FONT,
                            validate="key", validatecommand=(num_ok, "%P"))     # 数字以外は入らない
            s.bind("<Return>", lambda e: (cb(), self.grid.focus_set()))
            s.bind("<Escape>", lambda e: (cb(), self.grid.focus_set(), "break")[-1])
            s.bind("<FocusOut>", lambda e: cb())
            s.pack(side="left")
            self._fields.append(s)
            return s

        def combo(p, var, values, w, cb):
            c = ttk.Combobox(p, values=values, width=w, state="readonly", textvariable=var, takefocus=0, font=FONT)
            c.bind("<<ComboboxSelected>>", lambda e: (cb(), self.grid.focus_set()))
            c.pack(side="left")
            return c

        self.load_icons()
        g_play0 = G()
        # 再生・録音のボタンはフチで囲んでひとまとめにする
        g_play = ttk.Frame(g_play0, style="Box.TFrame", padding=(int(5 * self.S), int(4 * self.S)))
        g_play.pack()
        b = self.icon_button(g_play, "to_start", "⏮", self.to_start)
        b.pack(side="left")
        Tooltip(b, tr("先頭へ (Home / Enter)"))
        self.play_btn = self.icon_button(g_play, "play", "▶", self.toggle_play, style="Accent.TButton", width=5)
        self.play_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.play_btn, tr("再生 / 停止 (Space)"))
        self.loop_btn = ttk.Checkbutton(g_play, text=tr("全体"), variable=self.loop, takefocus=0,
                                        style="Loop.Toolbutton", command=self.update_loop_label)
        if self.icons.get("loop"):
            self.loop_btn.config(image=self.icons["loop"], compound="left")
        self.loop_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.loop_btn, tr("ループ再生 (範囲はルーラーをドラッグで選択)"))
        self.rec_btn = ttk.Button(g_play, text=tr("● 録音"), width=12 if LANG == "en" else 7, takefocus=0, style="Rec.TButton",
                                  command=self.toggle_rec)
        self.rec_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.rec_btn, tr("MIDI パッドでリアルタイム録音 (R キー)。再生しながら叩いた音をグリッドに合わせて記録"))
        self.srec_btn = ttk.Button(g_play, text=tr("ステップ録音"), takefocus=0, command=self.toggle_step_rec)
        self.srec_btn.pack(side="left", padx=(3, 0))
        Tooltip(self.srec_btn, tr("MIDI パッドでステップ録音。叩くたびにカーソル位置に置いてグリッド1つ分進む "
                               "(→ で休符、← で戻る、同時に叩くと和音)"))

        g_tempo = G(newline=True)
        lbl(g_tempo, tr("テンポ"), 0)
        self.tempo_var = tk.StringVar()
        spin(g_tempo, self.tempo_var, 20, 400, 6, self.on_tempo)
        self.tap_btn = ttk.Button(g_tempo, text=tr("タップテンポ"), takefocus=0, style="Tap.TButton")
        self.tap_btn.pack(side="left", padx=(6, 0))
        self.tap_btn.bind("<ButtonPress-1>", lambda e: (self.do_tap(time.perf_counter()), "break")[1])
        Tooltip(self.tap_btn, tr("タップテンポ (T キー)。4分音符で叩きます。押している間は MIDI パッドでも叩けます"))
        g_meter = G()
        lbl(g_meter, tr("拍子"), 0)
        self.num_var = tk.StringVar()
        spin(g_meter, self.num_var, 1, 32, 3, self.on_ts)
        ttk.Label(g_meter, text="/").pack(side="left", padx=3)
        self.den_var = tk.StringVar()
        combo(g_meter, self.den_var, [str(d) for d in DENS], 3, self.on_ts)
        lbl(g_meter, tr("まとまり"), 10)
        self.group_var = tk.StringVar()
        grp_ok = r.register(lambda P: all(c in "0123456789+＋ ," for c in P))
        gc = ttk.Combobox(g_meter, textvariable=self.group_var, width=9, font=FONT, takefocus=0,
                          values=["", "3+3+2", "2+2+3", "3+2+2", "2+3+2", "3+3+2+2", "3+3+3+3+2+2", "3+2", "2+3"],
                          validate="key", validatecommand=(grp_ok, "%P"))
        gc.bind("<Escape>", lambda e: (self.on_grouping(), self.grid.focus_set(), "break")[-1])
        self._fields.append(gc)
        gc.bind("<<ComboboxSelected>>", lambda e: (self.on_grouping(), self.grid.focus_set()))
        gc.bind("<Return>", lambda e: (self.on_grouping(), self.grid.focus_set()))
        gc.bind("<FocusOut>", lambda e: self.on_grouping())
        gc.pack(side="left")
        self.meter_btn = ttk.Button(g_meter, text=tr("タップ拍子"), takefocus=0, style="Tap.TButton",
                                    command=self.meter_btn_click)
        self.meter_btn.pack(side="left", padx=(6, 0))
        Tooltip(self.meter_btn, tr("拍子とまとまりの入力を始める。J (またはパッド) = まとまりの頭、F = それ以外。"
                                "手を止めるか、もう一度押すと決定"))
        self.sec_var = tk.StringVar()
        ttk.Label(g_meter, textvariable=self.sec_var, style="Dim.TLabel").pack(side="left", padx=(6, 0))
        g_meas = G()
        lbl(g_meas, tr("小節数"), 0)
        self.meas_var = tk.StringVar()
        spin(g_meas, self.meas_var, 1, 999, 5, self.on_measures)
        # 編集ツール (左端) とズーム (右端) は、グリッドのすぐ上の段に置く
        vb = ttk.Frame(r, padding=(int(8 * self.S), int(4 * self.S)))
        vb.grid(row=2, column=0, sticky="ew")
        self.viewbar = vb
        g_mode = ttk.Frame(vb)
        g_mode.pack(side="left")
        for icon, txt, val, tip in (("pencil", tr("鉛筆"), "pencil", tr("鉛筆: 打ち込み (P)")),
                                    ("select", tr("選択"), "select", tr("選択: 囲んで選ぶ・移動・コピー (S)"))):
            rb = ttk.Radiobutton(g_mode, text=txt, value=val, variable=self.mode, style="Loop.Toolbutton",
                                 takefocus=0, command=self.on_mode)
            if self.icons.get(icon):
                rb.config(image=self.icons[icon], compound="image", width=0)
            rb.pack(side="left", padx=(0, 2))
            Tooltip(rb, tip)
        g_grid = G(newline=True)
        lbl(g_grid, tr("グリッド"), 0)
        self.grid_var = tk.StringVar(value="1/16")
        combo(g_grid, self.grid_var, [g[0] for g in GRIDS], 8, self.on_grid)
        g_sw = G()
        lbl(g_sw, tr("スウィング"), 0)
        self.swing_var = tk.DoubleVar(value=50)
        ttk.Scale(g_sw, from_=50, to=75, length=int(100 * self.S), variable=self.swing_var,
                  command=lambda v: self.on_swing(), takefocus=0).pack(side="left")
        self.swing_lbl = ttk.Label(g_sw, text="50%", width=4)
        self.swing_lbl.pack(side="left", padx=(6, 4))
        self.swu_var = tk.StringVar(value=tr("16分"))
        combo(g_sw, self.swu_var, [tr("8分"), tr("16分")], 5, self.on_swing)

        g_vel = G()
        lbl(g_vel, tr("ベロシティ  通常"), 0)
        spin(g_vel, self.v_norm, 1, 127, 4, lambda: None)
        lbl(g_vel, "Shift", 10)
        spin(g_vel, self.v_acc, 1, 127, 4, lambda: None)
        lbl(g_vel, GHOST_KEY, 10)
        spin(g_vel, self.v_ghost, 1, 127, 4, lambda: None)
        g_zoom = ttk.Frame(vb)
        g_zoom.pack(side="right")
        ttk.Label(g_zoom, text=tr("ズーム"), style="Dim.TLabel").pack(side="left", padx=(0, 6))
        ttk.Button(g_zoom, text="+", width=2, command=lambda: self.zoom(1.25), takefocus=0).pack(side="left", padx=(0, 3))
        ttk.Button(g_zoom, text="−", width=2, command=lambda: self.zoom(1 / 1.25), takefocus=0).pack(side="left")

        tk.Frame(vb, width=1, height=int(18 * self.S), bg=C_BORDER).pack(side="right", padx=int(10 * self.S))
        g_out = ttk.Frame(vb)
        g_out.pack(side="right")
        lbl(g_out, tr("音源"), 0)
        self.out_var = tk.StringVar()
        self.out_combo = ttk.Combobox(g_out, textvariable=self.out_var, width=24, state="readonly",
                                      takefocus=0, font=FONT, postcommand=self.fill_out_combo)
        self.out_combo.bind("<<ComboboxSelected>>", lambda e: (self.on_out_combo(), self.grid.focus_set()))
        self.out_combo.pack(side="left")
        self.edit_btn = ttk.Button(g_out, text=tr("エディタ"), command=self.open_vst_editor, takefocus=0)
        self.edit_btn.pack(side="left", padx=(6, 0))
        g_kit = g_out
        lbl(g_kit, tr("GMキット"))
        self.kit_var = tk.StringVar()
        combo(g_kit, self.kit_var, ["%s (%d)" % k for k in KITS], 12, self.on_kit)
        main = tk.Frame(r, bg=C_BG)
        main.grid(row=3, column=0, sticky="nsew")
        r.rowconfigure(3, weight=1)
        r.columnconfigure(0, weight=1)
        mk = lambda **kw: tk.Canvas(main, **dict(dict(bg=C_BG, highlightthickness=0, bd=0), **kw))
        self.corner = mk(width=self.HW, height=self.RUL, bg=C_PANEL)
        self.ruler = mk(height=self.RUL, xscrollincrement=20)
        self.header = mk(width=self.HW, yscrollincrement=self.RH, bg=C_PANEL)
        self.grid = mk(xscrollincrement=20, yscrollincrement=self.RH, takefocus=1)
        self.lanelbl = mk(width=self.HW, height=self.LH, bg=C_PANEL)
        self.lane = mk(height=self.LH, xscrollincrement=20, bg=C_LANE)
        self.vbar = ttk.Scrollbar(main, orient="vertical", command=self.yview)
        self.hbar = ttk.Scrollbar(main, orient="horizontal", command=self.xview)
        self.grid.config(xscrollcommand=self.hbar.set, yscrollcommand=self.vbar.set)
        self.corner.grid(row=0, column=0, sticky="nsew")
        self.ruler.grid(row=0, column=1, sticky="ew")
        self.header.grid(row=1, column=0, sticky="ns")
        self.grid.grid(row=1, column=1, sticky="nsew")
        self.vbar.grid(row=1, column=2, sticky="ns")
        tk.Frame(main, bg=C_SEP2, height=1).grid(row=2, column=0, columnspan=3, sticky="ew")
        self.lanelbl.grid(row=3, column=0, sticky="nsew")
        self.lane.grid(row=3, column=1, sticky="ew")
        self.hbar.grid(row=4, column=1, sticky="ew")
        main.rowconfigure(1, weight=1)
        main.columnconfigure(1, weight=1)
        self.corner.create_text(int(12 * self.S), self.RUL / 2, anchor="w", text=tr("音色 ／ ノート番号"),
                                fill=C_DIM, font=FONT)

        sb = ttk.Frame(r, style="Menu.TFrame", padding=(12, 4))
        sb.grid(row=4, column=0, sticky="ew")
        self.status_var = tk.StringVar()
        self.out_status = tk.StringVar()
        ttk.Label(sb, textvariable=self.status_var, style="Status.TLabel").pack(side="left")
        ttk.Label(sb, textvariable=self.out_status, style="StatusDim.TLabel").pack(side="right")

        g = self.grid
        g.bind("<ButtonPress-1>", lambda e: self.g_press(e, 1))
        g.bind("<B1-Motion>", self.g_drag)
        g.bind("<ButtonRelease-1>", self.g_release)
        rbtns = (2, 3) if IS_MAC else (3,)
        for b in rbtns:
            g.bind("<ButtonPress-%d>" % b, lambda e: self.g_press(e, 3))
            g.bind("<B%d-Motion>" % b, self.g_drag)
            g.bind("<ButtonRelease-%d>" % b, self.g_release)
            self.header.bind("<ButtonPress-%d>" % b, self.h_menu)
        g.bind("<Motion>", self.g_hover)
        self.header.bind("<ButtonPress-1>", self.h_press)
        self.header.bind("<B1-Motion>", self.h_drag)
        self.header.bind("<ButtonRelease-1>", self.h_release)
        self.ruler.bind("<ButtonPress-1>", self.r_press)
        self.ruler.bind("<B1-Motion>", self.r_drag)
        self.ruler.bind("<ButtonRelease-1>", self.r_release)
        for b in ((2, 3) if IS_MAC else (3,)):
            self.ruler.bind("<ButtonPress-%d>" % b, self.r_menu)
        self.lane.bind("<ButtonPress-1>", self.l_press)
        self.lane.bind("<B1-Motion>", self.l_drag)
        for c in (g, self.header, self.ruler, self.lane):
            c.bind("<MouseWheel>", self.on_wheel)
            c.bind("<Shift-MouseWheel>", self.on_wheel)
            c.bind("<Button-4>", lambda e: self.on_wheel(e, 1))
            c.bind("<Button-5>", lambda e: self.on_wheel(e, -1))

        keys = {"<space>": self.toggle_play, "<Home>": self.to_start, "<Delete>": self.delete_any,
                "<BackSpace>": self.delete_any, "<Escape>": self.escape,
                "<KeyPress-p>": lambda: self.set_mode("pencil"), "<KeyPress-s>": lambda: self.set_mode("select"),
                "<Left>": lambda: self.step_rec_move(-1) if self.step_rec else self.nudge(-1),
                "<Right>": lambda: self.step_rec_move(1) if self.step_rec else self.nudge(1),
                "<KeyPress-r>": self.toggle_rec,
                "<Up>": lambda: self.vel_sel(5), "<Down>": lambda: self.vel_sel(-5),
                "<KeyPress-t>": lambda: self.do_tap(time.perf_counter()),
                "<KeyPress-T>": lambda: self.do_tap(time.perf_counter()),
                "<KeyPress-j>": lambda: self.step_add(True),
                "<KeyPress-f>": lambda: self.step_add(False)}
        mods = {"z": self.undo, "y": self.redo, "Z": self.redo, "c": self.copy_any, "x": self.cut_any,
                "v": self.paste_any, "d": self.dup_any, "a": self.select_all_any, "s": self.save,
                "o": self.open_file, "n": self.new, "e": self.export_mid}
        for k, fn in keys.items():
            r.bind_all(k, self._key(fn))
        # 数字の欄に入力中でも、タップ・再生・モード切替のキーはグリッドに戻して実行する
        passthru = ("<space>", "<KeyPress-t>", "<KeyPress-T>", "<KeyPress-j>", "<KeyPress-f>",
                    "<KeyPress-p>", "<KeyPress-s>")
        for w in self._fields:
            for k in passthru:
                w.bind(k, lambda e, fn=keys[k], w=w: self._field_key(w, fn))
        for k, fn in mods.items():
            r.bind_all("<%s-%s>" % (MOD, k), self._key(fn, k in "soneZ"))
        # ステップ入力中だけ: Enter で決定、Tab で 8分/16分 切り替え
        r.bind_all("<Return>", self.on_enter)
        r.bind_all("<KP_Enter>", self.on_enter)
        r.bind_all("<Tab>", lambda e: (self.step_unit_toggle(), "break")[1] if self.step_on else None)

    def on_enter(self, e):
        """Enter: 拍子の入力中は決定、それ以外は頭出し (数字の欄やダイアログの中では何もしない)"""
        if self.step_on:
            self.step_commit()
            return "break"
        w = e.widget
        if isinstance(w, (tk.Entry, ttk.Entry, tk.Spinbox, tk.Text)):
            return None
        try:
            if str(w.winfo_toplevel()) != str(self.root):     # ダイアログの中
                return None
        except Exception:
            pass
        self.to_start()
        return "break"

    def relayout_toolbar(self):
        """ツールバーの中身の幅が変わったら並べ直す"""
        if getattr(self, "flow", None) is not None:
            self.root.after_idle(self.flow.layout)

    def load_icons(self):
        self.icons = {}
        for k, v in ICONS.items():
            if THEME == "light":
                v = ICONS_LIGHT.get(k, v)
            try:
                im = tk.PhotoImage(data=v)
                self.icons[k] = im if self.S >= 1.5 else im.subsample(2)
            except Exception:           # 古い Tk などで PNG が読めないときは文字で代用
                self.icons = {}
                break

    def icon_button(self, parent, icon, fallback, cmd, style="TButton", width=3):
        if self.icons.get(icon):
            return ttk.Button(parent, image=self.icons[icon], command=cmd, takefocus=0, style=style, width=0)
        return ttk.Button(parent, text=fallback, width=width, command=cmd, takefocus=0, style=style)

    def set_play_icon(self, playing):
        if self.icons.get("play"):
            self.play_btn.config(image=self.icons["stop" if playing else "play"])
        else:
            self.play_btn.config(text="■" if playing else "▶")

    def set_window_icon(self):
        """assets/icon.png をウィンドウ (と Linux のタスクバー) のアイコンにする"""
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base, "assets", "icon.png")
        try:
            if os.path.exists(path):
                self._icon = tk.PhotoImage(file=path)
                self.root.iconphoto(True, self._icon)
        except Exception:
            pass

    def _field_key(self, w, fn):
        try:
            w.event_generate("<FocusOut>")        # 入力中の値を確定
        except Exception:
            pass
        self.grid.focus_set()
        fn()
        return "break"                            # 文字として入力させない

    def _key(self, fn, always=False):
        def h(e):
            w = e.widget
            if not always and isinstance(w, (tk.Entry, ttk.Entry, tk.Spinbox, tk.Text)):
                return
            fn()
            return "break"
        return h

    def build_menu(self):
        m = tk.Menu(self.root)
        f = tk.Menu(m, tearoff=0)
        f.add_command(label=tr("新規"), accelerator=MODL + "N", command=self.new)
        f.add_command(label=tr("開く…"), accelerator=MODL + "O", command=self.open_file)
        f.add_command(label=tr("上書き保存"), accelerator=MODL + "S", command=self.save)
        f.add_command(label=tr("名前を付けて保存…"), command=self.save_as)
        f.add_separator()
        f.add_command(label=tr("MIDIファイルを読み込み…"), command=self.import_mid)
        f.add_command(label=tr("MIDIファイルに書き出し…"), accelerator=MODL + "E", command=self.export_mid)
        f.add_command(label=tr("オーディオ(WAV)に書き出し…"), command=self.export_wav)
        if not IS_MAC:
            f.add_separator()
            f.add_command(label=tr("終了"), command=self.quit)
        m.add_cascade(label=tr("ファイル"), menu=f)
        e = tk.Menu(m, tearoff=0)
        e.add_command(label=tr("元に戻す"), accelerator=MODL + "Z", command=self.undo)
        e.add_command(label=tr("やり直し"), accelerator=MODL + "Y", command=self.redo)
        e.add_separator()
        e.add_command(label=tr("コピー"), accelerator=MODL + "C", command=self.copy_any)
        e.add_command(label=tr("切り取り"), accelerator=MODL + "X", command=self.cut_any)
        e.add_command(label=tr("貼り付け (上書き)"), accelerator=MODL + "V", command=self.paste_any)
        e.add_command(label=tr("直後に複製"), accelerator=MODL + "D", command=self.dup_any)
        e.add_command(label=tr("選択範囲を消去"), accelerator="Delete", command=self.delete_any)
        e.add_separator()
        e.add_command(label=tr("全部選択 (選択モード: 全ノート / それ以外: 全小節)"), accelerator=MODL + "A",
                      command=self.select_all_any)
        e.add_command(label=tr("選択を解除"), accelerator="Esc", command=self.escape)
        e.add_separator()
        e.add_command(label=tr("小節を挿入…"), command=self.insert_measures)
        e.add_command(label=tr("選択した小節を削除 (詰める)"), command=self.delete_measures)
        e.add_command(label=tr("ヒューマナイズ (ベロシティを人間らしく)…"), command=self.humanize)
        e.add_command(label=tr("ベロシティを一括で増減…"), command=self.scale_vel)
        m.add_cascade(label=tr("編集"), menu=e)
        k = tk.Menu(m, tearoff=0)
        k.add_command(label=tr("表示する音色…"), command=self.rows_dialog)
        k.add_command(label=tr("音色の並びを初期状態に戻す"), command=self.reset_rows)
        k.add_separator()
        k.add_command(label=tr("ドラムマップを読み込む…"), command=self.map_load)
        k.add_command(label=tr("ドラムマップを保存…"), command=self.map_save)
        k.add_command(label=tr("ドラムマップを GM に戻す"), command=self.map_reset)
        k.add_checkbutton(label=tr("MIDI書き出しにドラムマップを反映"), variable=self.map_export)
        k.add_separator()
        k.add_command(label=tr("(行を右クリック →「送るノート番号を変更」で1行ずつ設定)"), state="disabled")
        m.add_cascade(label=tr("キット"), menu=k)
        p = tk.Menu(m, tearoff=0)
        p.add_command(label=tr("再生 / 停止"), accelerator="Space", command=self.toggle_play)
        p.add_command(label=tr("先頭へ"), accelerator="Home", command=self.to_start)
        p.add_checkbutton(label=tr("ループ再生"), variable=self.loop, command=self.update_loop_label)
        p.add_checkbutton(label=tr("再生位置に自動スクロール"), variable=self.follow)
        p.add_checkbutton(label=tr("スウィングを書き出しに反映"), variable=self.swing_export)
        p.add_separator()
        self.src_menu = tk.Menu(p, tearoff=0, postcommand=self.fill_src_menu)
        p.add_cascade(label=tr("音源"), menu=self.src_menu)
        self.min_menu = tk.Menu(p, tearoff=0, postcommand=self.fill_min_menu)
        p.add_cascade(label=tr("MIDI入力"), menu=self.min_menu)
        self.adev_menu = tk.Menu(p, tearoff=0, postcommand=self.fill_adev_menu)
        p.add_cascade(label=tr("オーディオ出力デバイス"), menu=self.adev_menu)
        p.add_command(label=tr("VST / AU プラグインを読み込む…"), command=self.vst_dialog)
        p.add_command(label=tr("プラグインのエディタを開く"), command=self.open_vst_editor)
        m.add_cascade(label=tr("再生"), menu=p)
        v = tk.Menu(m, tearoff=0)
        v.add_radiobutton(label=tr("マウスホイールで上下にスクロール"), value="v", variable=self.wheel_mode,
                          command=self.save_wheel)
        v.add_radiobutton(label=tr("マウスホイールで左右にスクロール"), value="h", variable=self.wheel_mode,
                          command=self.save_wheel)
        v.add_command(label=tr("(Shift を押しながらだと逆の向き / %sホイールでズーム)") % MODL, state="disabled")
        v.add_separator()
        self._theme_var = tk.StringVar(value=THEME)
        v.add_radiobutton(label=tr("ダークテーマ"), value="dark", variable=self._theme_var,
                          command=lambda: self.set_pref("theme", self._theme_var.get()))
        v.add_radiobutton(label=tr("ライトテーマ"), value="light", variable=self._theme_var,
                          command=lambda: self.set_pref("theme", self._theme_var.get()))
        self._round_var = tk.BooleanVar(value=_BOOT.get("rounded", True))
        v.add_checkbutton(label=tr("ボタンの角を丸くする"), variable=self._round_var,
                          command=lambda: self.set_pref("rounded", self._round_var.get()))
        v.add_separator()
        self._lang_var = tk.StringVar(value=LANG)
        v.add_radiobutton(label=tr("日本語"), value="ja", variable=self._lang_var,
                          command=lambda: self.set_pref("lang", self._lang_var.get()))
        v.add_radiobutton(label="English", value="en", variable=self._lang_var,
                          command=lambda: self.set_pref("lang", self._lang_var.get()))
        m.add_cascade(label=tr("設定"), menu=v)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label=tr("操作方法"), command=self.show_help)
        h.add_command(label=tr("音源の準備 (インストール状況)"), command=self.show_deps)
        h.add_separator()
        h.add_command(label=tr("%s について") % APP, command=lambda: messagebox.showinfo(
            APP, tr("%s — %s\n\nドラムトラック専用の MIDI シーケンサー\nhttps://github.com/mackie1985/Drumseq") % (APP, APP_SUB)))
        m.add_cascade(label=tr("ヘルプ"), menu=h)
        self.root.config(menu=m)

    def save_wheel(self):
        self.cfg["wheel"] = self.wheel_mode.get()
        save_config(self.cfg)
        self.status(tr("マウスホイール: %s にスクロール (Shift で逆)") % (tr("左右") if self.cfg["wheel"] == "h" else tr("上下")))

    def focus_changed(self):
        """カーソル (再生開始位置) のある小節の区間を、ツールバーのテンポ・拍子の編集対象にする"""
        s = self.song
        s.focus_bar = s.bar_at(self.start_tick)
        self.sync_vars()

    def sync_vars(self):
        s = self.song
        multi = len(s.meters) > 1 or len(s.tempos) > 1 or s.is_cycle(0)
        if multi:
            mk, tk = s.meter_key(s.focus_bar), s.tempo_key(s.focus_bar)
            self.sec_var.set(tr("%d小節目〜%s") % (max(mk, tk) + 1, tr(" (拍子の並び)") if s.is_cycle() else ""))
        else:
            self.sec_var.set("")
        self.relayout_toolbar()
        self.tempo_var.set("%g" % s.tempo)
        self.num_var.set(str(s.num))
        self.den_var.set(str(s.den))
        self.meas_var.set(str(s.measures))
        self.kit_var.set(next(("%s (%d)" % k for k in KITS if k[1] == s.kit), "%s (%d)" % KITS[0]))
        self.swing_var.set(s.swing)
        self.swing_lbl.config(text="%d%%" % s.swing)
        self.swu_var.set(tr("8分") if s.swing_unit == 8 else tr("16分"))
        self.group_var.set("+".join(map(str, s.grouping)))
        self.update_loop_label()

    # ------------------------------------------------ 音源
    def audio_ok(self):
        return np is not None and sd is not None

    def ensure_engine(self):
        if self.engine:
            return True
        if not self.audio_ok():
            return False
        try:
            self.engine = AudioEngine(self.cfg.get("audio_device"))
            return True
        except Exception as ex:
            try:
                self.engine = AudioEngine(None)
                return True
            except Exception:
                self.status(tr("オーディオ出力を開けませんでした: %s") % ex)
                return False

    def init_output(self):
        want = self.cfg.get("output", "synth")
        ok = False
        if want == "midi" and self.midi.available:
            key = self.cfg.get("midi_key")
            if key:
                ok = self.set_output(("midi", tuple(key)), quiet=True)
        if not ok and want == "vst" and self.cfg.get("vst_path"):
            ok = self.load_vst(self.cfg["vst_path"], quiet=True)
        if not ok and self.audio_ok():
            ok = self.set_output(("synth",), quiet=True)
        if not ok and IS_WIN:
            ok = self.set_output(("midi", ("win", -1)), quiet=True)
        if not ok and self.midi.available and not IS_WIN:
            ok = self.set_output(("midi", ("virtual",)), quiet=True)
        if not ok:
            self.out = ("none",)
            self.status(tr("音が出せる環境がありません。「ヘルプ → 音源の準備」を見てください (打ち込みと書き出しはできます)"))
        self.update_out_label()

    def set_output(self, out, quiet=False):
        self.stop()
        if out[0] in ("synth", "vst"):
            if not self.ensure_engine():
                if not quiet:
                    messagebox.showwarning(APP, tr("内蔵音源/VSTには numpy と sounddevice が必要です。\n\npip install numpy sounddevice"))
                return False
            if self.midi.is_open():
                self.midi.close()
            if out[0] == "synth":
                self.engine.instr = SynthKit(self.engine.sr)
            else:
                if not self.vst:
                    return False
                self.engine.instr = self.vst
            self.engine.paused = False
        elif out[0] == "midi":
            if self.engine:
                self.engine.paused = True
            if not self.midi.open(out[1]):
                if not quiet:
                    messagebox.showwarning(APP, tr("MIDI出力を開けませんでした (他のソフトが使用中かもしれません)"))
                return False
            self.midi.send(0xC0 | CH, self.song.kit)
            self.cfg["midi_key"] = list(out[1])
        self.out = out
        self.cfg["output"] = out[0]
        save_config(self.cfg)
        self.update_out_label()
        return True

    def out_label(self):
        k = self.out[0]
        if k == "synth":
            return tr("内蔵ドラム音源")
        if k == "vst":
            return "VST: " + self.vst_name
        if k == "midi":
            return "MIDI: " + self.midi.name
        return tr("(音源なし)")

    def update_out_label(self):
        self.out_var.set(self.out_label())
        self.edit_btn.state(["!disabled"] if self.out[0] == "vst" else ["disabled"])
        kit = tr("GMキット: ") + self.kit_var.get().split(" (")[0] if self.out[0] == "midi" else ""
        self.out_status.set(tr("音源: %s   %s   ドラムマップ: %s") % (self.out_label(), kit, self.song.map_name))

    def out_choices(self):
        ch = []
        if self.audio_ok():
            ch.append((tr("内蔵ドラム音源"), ("synth",)))
        if self.vst:
            ch.append(("VST: " + self.vst_name, ("vst",)))
        for key, nm in self.midi.devices():
            ch.append(("MIDI: " + nm, ("midi", key)))
        ch.append((tr("VST / AU を読み込む…"), ("load",)))
        return ch

    def fill_out_combo(self):
        self._choices = self.out_choices()
        self.out_combo["values"] = [c[0] for c in self._choices]

    def on_out_combo(self):
        lab = self.out_var.get()
        for nm, out in getattr(self, "_choices", []):
            if nm == lab:
                if out[0] == "load":
                    self.update_out_label()
                    self.vst_dialog()
                elif not self.set_output(out):
                    self.update_out_label()
                return

    def fill_src_menu(self):
        mm = self.src_menu
        mm.delete(0, "end")
        self._src_var = tk.StringVar(value=self.out_label())
        for nm, out in self.out_choices():
            if out[0] == "load":
                mm.add_separator()
                mm.add_command(label=nm, command=self.vst_dialog)
            else:
                mm.add_radiobutton(label=nm, value=nm, variable=self._src_var,
                                   command=lambda o=out: self.set_output(o))
        if not self.midi.available:
            mm.add_command(label=tr("(Linux の MIDI出力には python-rtmidi が必要)"), state="disabled")

    def fill_adev_menu(self):
        mm = self.adev_menu
        mm.delete(0, "end")
        if not self.audio_ok():
            mm.add_command(label=tr("(numpy と sounddevice が必要)"), state="disabled")
            return
        self._adev_var = tk.StringVar(value=str(self.cfg.get("audio_device")))
        mm.add_radiobutton(label=tr("既定のデバイス"), value="None", variable=self._adev_var,
                           command=lambda: self.set_audio_device(None))
        try:
            for i, d in enumerate(sd.query_devices()):
                if d["max_output_channels"] >= 2:
                    mm.add_radiobutton(label=d["name"], value=str(i), variable=self._adev_var,
                                       command=lambda i=i: self.set_audio_device(i))
        except Exception:
            pass

    def set_audio_device(self, dev):
        self.stop()
        old = self.engine
        try:
            new = AudioEngine(dev)
        except Exception as ex:
            messagebox.showwarning(APP, tr("そのデバイスを開けませんでした:\n%s") % ex)
            return
        if old:
            old.close()
        self.engine = new
        self.cfg["audio_device"] = dev
        save_config(self.cfg)
        if self.out[0] == "synth":
            new.instr = SynthKit(new.sr)
        elif self.out[0] == "vst" and self.vst:
            if self.vst.sr != new.sr:              # サンプルレートが変わったら読み込み直す
                path, st = self.vst.path, self.vst.get_state()
                self.unload_vst()
                self.load_vst(path, quiet=False, state=st)
            else:
                new.instr = self.vst
        else:
            new.paused = True
        self.update_out_label()

    def vst_dialog(self):
        if not (self.audio_ok() and pedalboard()):
            messagebox.showinfo(APP, tr("VST3 / AU を使うには次のインストールが必要です:\n\n"
                                     "pip install numpy sounddevice pedalboard\n\n"
                                     "インストール後に Tsucchi を起動し直してください。"))
            return
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("VST / AU プラグインを読み込む"))
        top.transient(self.root)
        ttk.Label(top, text=tr("見つかったプラグイン (インストゥルメントを選んでください)"), padding=10).pack(anchor="w")
        fr = ttk.Frame(top, padding=(10, 0))
        fr.pack(fill="both", expand=True)
        lb = tk.Listbox(fr, height=16, width=60, font=FONT, bg=C_FIELD, fg=C_TEXT, selectbackground=C_ACC,
                        selectforeground=C_ON_ACC, highlightthickness=0, bd=0)
        sbar = ttk.Scrollbar(fr, command=lb.yview)
        lb.config(yscrollcommand=sbar.set)
        lb.pack(side="left", fill="both", expand=True)
        sbar.pack(side="left", fill="y")
        plugs = find_plugins()
        for p in plugs:
            lb.insert("end", "%s    (%s)" % (os.path.basename(p), os.path.dirname(p)))
        if not plugs:
            lb.insert("end", tr("(標準の場所にプラグインが見つかりませんでした)"))

        def load(path):
            if path:
                top.destroy()
                self.load_vst(path)

        def pick():
            sel = lb.curselection()
            if sel and plugs:
                load(plugs[sel[0]])

        lb.bind("<Double-Button-1>", lambda e: pick())
        bf = ttk.Frame(top, padding=10)
        bf.pack(fill="x")
        ttk.Button(bf, text=tr("読み込む"), style="Accent.TButton", command=pick).pack(side="right")
        ttk.Button(bf, text=tr("キャンセル"), command=top.destroy).pack(side="right", padx=6)
        ttk.Button(bf, text=tr("ファイルから…"), command=lambda: load(filedialog.askopenfilename(
            parent=top, title=tr("プラグインを選択"),
            filetypes=[(tr("プラグイン"), "*.vst3 *.component *.dll *.so"), (tr("すべて"), "*.*")]))).pack(side="left")
        ttk.Button(bf, text=tr("フォルダから…"), command=lambda: load(filedialog.askdirectory(
            parent=top, title=tr(".vst3 / .component フォルダを選択")))).pack(side="left", padx=6)

    def load_vst(self, path, quiet=False, state=None):
        if not (pedalboard() and self.audio_ok()):
            return False
        self.stop()
        if not self.ensure_engine():
            return False
        nm = os.path.splitext(os.path.basename(path.rstrip("/\\")))[0]
        self.status(tr("プラグインを読み込み中… %s  (大きな音源は時間がかかります)") % nm)
        self.root.config(cursor="watch")
        self.root.update()
        vp = VSTProcess(path, state, self.engine.sr)
        ok, info = vp.wait_ready(300, self.root.update)
        self.root.config(cursor="")
        if ok and not info:
            vp.close()
            ok, info = False, tr("このプラグインはエフェクトです。インストゥルメント(音源)を選んでください。")
        if not ok:
            if self.cfg.get("vst_path") == path:     # 次の起動で自動的に読まない
                self.cfg.pop("vst_path", None)
                if self.cfg.get("output") == "vst":
                    self.cfg["output"] = "synth"
                save_config(self.cfg)
            self.status(tr("プラグインを読み込めませんでした: %s") % nm)
            if not quiet:
                messagebox.showerror(APP, tr("プラグインを読み込めませんでした:\n%s") % info)
            return False
        self.unload_vst()
        self.vst = vp
        self.vst_path = path
        self.vst_name = vp.name or nm
        self.cfg["vst_path"] = path
        ok = self.set_output(("vst",), quiet=quiet)
        if ok:
            self.status(tr("VST を読み込みました: %s  (「エディタ」で音色を設定できます)") % self.vst_name)
        return ok

    def unload_vst(self):
        if self.vst:
            if self.engine and self.engine.instr is self.vst:
                self.engine.instr = SynthKit(self.engine.sr)
            self.vst.close()
            self.vst = None

    def open_vst_editor(self):
        if not self.vst:
            self.status(tr("先に VST / AU プラグインを読み込んでください"))
            return
        if self.vst.editor_open:
            self.status(tr("エディタはすでに開いています"))
            return
        self.vst.open_editor()
        self.status(tr("プラグインのエディタを開きました (開いたまま Tsucchi を操作できます)"))

    def watchdog(self):
        """プラグインの異常終了・エディタが閉じたことを見張る"""
        try:
            if self.vst:
                if self.vst.poll_ctrl():
                    self.set_dirty()
                    if self.vst.editor_err:
                        messagebox.showwarning(APP, tr("この環境ではエディタを表示できませんでした:\n%s") % self.vst.editor_err)
                    self.status(tr("エディタを閉じました"))
                if not self.vst.alive():
                    name = self.vst_name
                    code = self.vst.proc.exitcode
                    self.stop()
                    self.unload_vst()
                    self.cfg.pop("vst_path", None)
                    save_config(self.cfg)
                    if self.out[0] == "vst":
                        self.set_output(("synth",), quiet=True)
                    self.update_out_label()
                    messagebox.showwarning(APP, tr("プラグイン「%s」が停止しました (終了コード %s)。\n内蔵ドラム音源に切り替えました。") % (name, code))
        finally:
            self.root.after(400, self.watchdog)

    def preview(self, n, v=100):
        if self.is_playing():
            return
        if self.out[0] in ("synth", "vst") and self.engine:
            self.engine.preview(self.song.out_note(n) if self.out[0] == "vst" else self.song.synth_note(n), v)
        elif self.out[0] == "midi":
            self.preview_raw(self.song.out_note(n), v)

    # ------------------------------------------------ タップテンポ (テンポだけ)
    def do_tap(self, t, strong=None, note=None, vel=None):
        """TAP ボタン / T キー。押すとタップ中になり、2秒あくまでは MIDI パッドもタップとして数える"""
        if self.step_on:
            self.step_toggle(False)
        self.tap_last = t
        self._tap_end_timer()
        bpm, n, reset = self.tempo_tap.tap(t)
        if bpm is None:
            self.status(tr("タップ: あと%d回 … (4分音符で叩いてください)") % (3 - n))
            return
        s = self.song
        bpm = clamp(bpm, 20, 400)
        bpm = round(bpm) if abs(bpm - round(bpm)) < 0.15 else round(bpm, 1)
        if bpm != s.tempo:
            s.tempo = float(bpm)
            self.set_dirty()
        self.tempo_var.set("%g" % bpm)
        self.status(tr("タップ: %g BPM (%d回)%s") % (bpm, n, tr("  (間隔が変わったので数え直しました)") if reset else ""))

    def tapping(self, t=None):
        t = time.perf_counter() if t is None else t
        return self.tap_last is not None and t - self.tap_last <= TempoTap.RESET

    def _tap_end_timer(self):
        if getattr(self, "_tap_after", None):
            try:
                self.root.after_cancel(self._tap_after)
            except Exception:
                pass
        self.tap_btn.state(["pressed"])
        self._tap_after = self.root.after(int(TempoTap.RESET * 1000) + 50, self._tap_end)

    def _tap_end(self):
        self._tap_after = None
        self.tap_last = None
        self.tap_btn.state(["!pressed"])

    def flash(self, b):
        b.state(["pressed"])
        self.root.after(90, lambda: b.state(["!pressed"]))

    # ------------------------------------------------ 拍子とまとまりのステップ入力
    STEP_WAIT = 1800        # 手を止めてからこの時間 (ms) で決定

    def step_toggle(self, on=None):
        on = (not self.step_on) if on is None else on
        self._step_cancel_timer()
        self.step_on = on
        self.step_taps = []
        self.step_first_note = None
        self.meter_btn.state(["pressed"] if on else ["!pressed"])
        if on:
            if self.tap_last is not None:
                self._tap_end()
            self.step_unit = 16 if self.song.den == 16 else 8
            self.step_show()
        else:
            self.status(tr("拍子の入力をやめました"))

    def _step_cancel_timer(self):
        if getattr(self, "_step_after", None):
            try:
                self.root.after_cancel(self._step_after)
            except Exception:
                pass
            self._step_after = None

    def meter_btn_click(self):
        if self.step_on and self.step_taps:
            self.step_commit()
        else:
            self.step_toggle()

    def step_unit_toggle(self):
        self.step_unit = 16 if self.step_unit == 8 else 8
        self.step_show()
        self._step_arm()

    def step_groups(self):
        """●・ の並び → まとまり。2小節以上続けて叩いたときは、くり返しの1回分にする"""
        h = [True] + [bool(x) for x in self.step_taps[1:]] if self.step_taps else []
        if not h:
            return []
        idx = [i for i, f in enumerate(h) if f] + [len(h)]
        g = [b - a for a, b in zip(idx, idx[1:])]
        closed, last = g[:-1], g[-1]
        for p in range(2, len(closed) // 2 + 1):
            pat = closed[:p]
            if len(set(pat)) > 1 and all(closed[i] == pat[i % p] for i in range(len(closed))) \
                    and last <= pat[len(closed) % p]:
                return pat
        return g

    def step_meter(self, g):
        """まとまり → (拍子の分子, 分母, まとまり)"""
        n, u = sum(g), self.step_unit
        grp = list(g) if len(set(g)) > 1 else []
        if len(g) == 1 and (n * 4) % u == 0:
            return n * 4 // u, 4, []                  # 頭が1つだけ: 8分8つ → 4/4
        if len(set(g)) == 1 and g[0] == u // 4:
            return n // g[0], 4, []                   # 2+2+2 (8分) → 3/4
        if grp and n * 4 // u in (2, 4) and (n * 4) % u == 0:
            return n * 4 // u, 4, grp                 # 3+3+2 (8分) → 4/4 (3+3+2)
        return n, u, grp

    def step_show(self):
        h = ["●" if (i == 0 or f) else tr("・") for i, f in enumerate(self.step_taps)]
        msg = tr("拍子の入力 [%d分単位・Tabで切替]: %s") % (self.step_unit, "".join(h[-40:]) or tr("(まだ空)"))
        g = self.step_groups()
        if g:
            num, den, grp = self.step_meter(g)
            msg += "  → %d/%d" % (num, den) + (" (%s)" % "+".join(map(str, grp)) if grp else "")
            msg += tr("    手を止めると決定 (タップ拍子 / Enter ですぐ決定、BackSpace 1つ戻す、Esc やめる)")
        else:
            msg += tr("    J (またはパッド) = まとまりの頭   F = それ以外")
        self.status(msg)

    def _step_arm(self):
        self._step_cancel_timer()
        if self.step_on and self.step_taps:
            self._step_after = self.root.after(self.STEP_WAIT, self.step_commit)

    def step_add(self, head):
        """J / F / 頭パッド / 刻みパッド。押すと拍子の入力が始まる"""
        if not self.step_on:
            self.step_toggle(True)
        if len(self.step_taps) < 64:
            self.step_taps.append(bool(head))
        self.step_show()
        self._step_arm()

    def step_back(self):
        if self.step_taps:
            self.step_taps.pop()
        self.step_show()
        self._step_arm()

    def step_commit(self):
        self._step_after = None
        if not self.step_on:
            return
        g = self.step_groups()
        if not g:
            self.step_toggle(False)
            return
        num, den, grp = self.step_meter(g)
        self.step_on = False
        self.step_taps = []
        self.meter_btn.state(["!pressed"])
        self._step_cancel_timer()
        if num > 32:
            self.status(tr("拍子の入力: 長すぎます (1小節 32 まで)"))
            return
        s = self.song
        self.stop()
        self.push_undo()
        s.set_meter(num, den)
        if grp:
            s.grouping = grp
        self.start_tick = s.bar_start(s.bar_at(self.start_tick))
        self.sel = None
        self.set_dirty()
        self.redraw_all()
        self.focus_changed()
        self.status(tr("拍子を %s にしました") % s.meter_label(s.meter_key(s.focus_bar)))

    def poll_midi_in(self):
        try:
            q = self.midi_in.q
            while q:
                t, note, vel = q.popleft()
                self.last_midi = (note, vel)
                self.flash_row(note, vel)
                if self.learn_pad:                      # パッドの登録
                    key, self.learn_pad = self.learn_pad, None
                    other = "tap_sub_note" if key == "tap_head_note" else "tap_head_note"
                    if self.cfg.get(other) == note:
                        self.cfg.pop(other, None)
                    self.cfg[key] = note
                    save_config(self.cfg)
                    self.status(tr("ノート %d のパッドを「%s」にしました") % (note, tr("頭 ●") if key == "tap_head_note" else tr("刻み ・")))
                    continue
                # パッドは、画面で TAP / ● 頭・「・」を押して入力を始めたときだけ使う
                # (ふだんパッドを叩いてもテンポや拍子は変わらない)
                if self.step_on:
                    head, sub = self.cfg.get("tap_head_note"), self.cfg.get("tap_sub_note")
                    if head is None and sub is None:    # 登録なし: 入力中に最初に叩いたパッドが「頭」
                        if self.step_first_note is None:
                            self.step_first_note = note
                        head = self.step_first_note
                    self.step_add(note == head if head is not None else note != sub)
                elif self.tapping(t):
                    self.do_tap(t, None, note, vel)
                else:
                    self.midi_note_in(t, note, vel)
        finally:
            self.root.after(15, self.poll_midi_in)

    # ------------------------------------------------ MIDI パッドの演奏・録音
    def flash_row(self, note, vel):
        """MIDI パッドを叩いたら、その音が入る行を光らせる (パッドの割り当て確認用)"""
        s = self.song
        n = self.row_for_input(note)
        if n not in s.rows:
            if not (self.rec or self.step_rec or self.step_on or self.tapping()):
                self.status(tr("パッド: ノート %d (%s) … この音色の行は表示されていません") % (note, nname(note)))
            return
        self.row_hits[n] = (time.perf_counter(), vel)
        if not (self.rec or self.step_rec or self.step_on or self.tapping()):
            self.status(tr("パッド: ノート %d → %s  (強さ %d)") % (note, s.row_name(n), vel))
        self.draw_header()
        if self._hit_after:
            self.root.after_cancel(self._hit_after)
        self._hit_after = self.root.after(260, self._hit_clear)

    def _hit_clear(self):
        self._hit_after = None
        self.row_hits.clear()
        self.draw_header()

    def set_cfg(self, k, v):
        self.cfg[k] = v
        save_config(self.cfg)

    def row_for_input(self, note):
        """入ってきたノート番号 → 行。ドラムマップで送り先がその番号の行があればそれ"""
        s = self.song
        if note in s.rows and s.out_note(note) == note:
            return note
        for r in s.rows:
            if s.out_note(r) == note:
                return r
        return note

    def monitor(self, n, v):
        """再生中でも鳴らす (パッドの音)"""
        if self.out[0] in ("synth", "vst") and self.engine:
            self.engine.preview(self.song.out_note(n) if self.out[0] == "vst" else self.song.synth_note(n), v)
        elif self.out[0] == "midi":
            nn = self.song.out_note(n)
            self.midi.send(0x90 | CH, nn, v)
            self.root.after(150, lambda: self.midi.send(0x80 | CH, nn, 0))

    def ensure_row(self, n):
        s = self.song
        if n not in s.rows:
            s.rows.append(n)
            self.draw_header()
            return True
        return False

    def midi_note_in(self, t, note, vel):
        s = self.song
        n = self.row_for_input(note)
        if self.cfg.get("midi_monitor", True):
            self.monitor(n, vel)
        if self.step_rec:
            self.step_rec_hit(t, n, vel)
        elif self.rec and self.is_playing():
            cur = self.current_tick()
            if cur is None:
                return
            tick = cur - (time.perf_counter() - t) * s.tempo_at(int(cur)) * PPQ / 60.0
            if self.cfg.get("rec_quantize", True):
                st = self.step()
                bs = s.bar_start(s.bar_at(int(max(0, tick))))
                tick = bs + round((tick - bs) / st) * st
            tick = int(max(0, tick))
            if self.loop.get() and self.sel:
                a, b = self.sel_ticks()
                if tick >= b:
                    tick = a + (tick - b)
            if tick >= s.total():
                return
            grew = self.ensure_row(n)
            s.put(n, tick, vel)
            self.rec_count += 1
            self.set_dirty()
            if grew:
                self.redraw_all()
            else:
                self.draw_note(n, tick)
                self.draw_lane()
            self.status(tr("録音中 … %d 音  (%s)") % (self.rec_count, s.row_name(n)))
        else:
            self.sel_row = n if n in s.rows else self.sel_row

    def toggle_rec(self):
        if self.rec:
            self.stop_here()
            return
        if not self.midi_in.key:
            messagebox.showinfo(APP, tr("先に「再生 → MIDI入力」で MIDI 入力 (パッド) を選んでください"))
            return
        if self.step_rec:
            self.toggle_step_rec()
        self.push_undo()
        self.rec, self.rec_count = True, 0
        self.rec_btn.state(["pressed"])
        self.rec_btn.config(text=tr("● 録音中"))
        if not self.is_playing():
            self.play()
        if not self.is_playing():
            self.rec = False
            self.rec_btn.state(["!pressed"])
            self.rec_btn.config(text=tr("● 録音"))
            return
        self.status(tr("録音中: パッドを叩くと記録します。止めるには もう一度「録音」か Space"))

    def end_rec(self):
        if self.rec:
            self.rec = False
            self.rec_btn.state(["!pressed"])
            self.rec_btn.config(text=tr("● 録音"))
            if self.rec_count:
                self.status(tr("録音: %d 音を記録しました (元に戻すは %sZ)") % (self.rec_count, MODL))
            elif self.undo_stack:
                self.undo_stack.pop()                   # 何も録れなかったら取り消しの履歴も残さない
                self.status(tr("録音を止めました"))

    def toggle_step_rec(self):
        if not self.step_rec and not self.midi_in.key:
            messagebox.showinfo(APP, tr("先に「再生 → MIDI入力」で MIDI 入力 (パッド) を選んでください"))
            return
        self.step_rec = not self.step_rec
        self.srec_t = None
        if self.step_rec:
            self.stop()
            self.srec_pos = self.start_tick
            self.srec_btn.state(["pressed"])
            self.status(tr("ステップ録音: パッドを叩くとカーソル位置に置いてグリッド1つ分進みます "
                        "(→ 休符 / ← 戻る / Esc 終了)"))
        else:
            self.srec_btn.state(["!pressed"])
            self.status(tr("ステップ録音を終了しました"))

    def step_rec_move(self, d):
        s = self.song
        self.srec_t = None
        self.start_tick = int(clamp(self.start_tick + d * self.step(), 0, s.total() - 1))
        self.srec_show()

    def srec_show(self):
        s = self.song
        self.focus_changed()
        self.draw_overlays()
        self.draw_ruler()
        W = self.dims()[0]
        x = self.start_tick * self.ppx
        x0, x1 = self.grid.xview() or (0.0, 1.0)
        if not (x0 * W <= x <= x1 * W - 40):
            self.xview("moveto", max(0, x - 80) / W)
        bar = s.bar_at(self.start_tick)
        self.status(tr("ステップ録音: %d小節 %d/%d   (→ 休符 / ← 戻る / Esc 終了)")
                    % (bar + 1, (self.start_tick - s.bar_start(bar)) // self.step() + 1,
                       max(1, (s.bar_start(bar + 1) - s.bar_start(bar)) // self.step())))

    def step_rec_hit(self, t, n, vel):
        s = self.song
        if self.srec_t is not None and t - self.srec_t < 0.07:
            pos = self.srec_pos                         # ほぼ同時: 和音として同じ位置
        else:
            pos = self.start_tick
            self.push_undo()
        if pos >= s.total():
            self.status(tr("ステップ録音: 最後の小節まで来ました。小節数を増やしてください"))
            return
        grew = self.ensure_row(n)
        s.put(n, pos, vel)
        self.srec_pos, self.srec_t = pos, t
        self.set_dirty()
        if grew:
            self.redraw_all()
        else:
            self.draw_note(n, pos)
            self.draw_lane()
        self.start_tick = min(pos + self.step(), s.total() - 1)
        self.srec_show()

    def fill_min_menu(self):
        mm = self.min_menu
        mm.delete(0, "end")
        if not self.midi_in.available:
            mm.add_command(label=tr("(Linux では python-rtmidi が必要)"), state="disabled")
            return
        cur = self.midi_in.key
        self._min_var = tk.StringVar(value=repr(cur))
        mm.add_radiobutton(label=tr("使わない"), value=repr(None), variable=self._min_var,
                           command=lambda: self.set_midi_in(None))
        devs = self.midi_in.devices()
        for key, nm in devs:
            mm.add_radiobutton(label=nm, value=repr(key), variable=self._min_var,
                               command=lambda k=key: self.set_midi_in(k))
        if not devs:
            mm.add_command(label=tr("(MIDI入力が見つかりません)"), state="disabled")
        mm.add_separator()
        self._mon_var = tk.BooleanVar(value=self.cfg.get("midi_monitor", True))
        mm.add_checkbutton(label=tr("叩いたパッドの音を鳴らす"), variable=self._mon_var,
                           command=lambda: self.set_cfg("midi_monitor", self._mon_var.get()))
        self._quant_var = tk.BooleanVar(value=self.cfg.get("rec_quantize", True))
        mm.add_checkbutton(label=tr("リアルタイム録音をグリッドに合わせる"), variable=self._quant_var,
                           command=lambda: self.set_cfg("rec_quantize", self._quant_var.get()))
        mm.add_separator()
        head, sub = self.cfg.get("tap_head_note"), self.cfg.get("tap_sub_note")
        cur = lambda v: "" if v is None else tr(" (今: ノート %d)") % v
        mm.add_command(label=tr("拍子の入力:「頭 ●」にするパッドを登録…") + cur(head),
                       command=lambda: self.start_learn_pad("tap_head_note"))
        mm.add_command(label=tr("拍子の入力:「刻み ・」にするパッドを登録…") + cur(sub),
                       command=lambda: self.start_learn_pad("tap_sub_note"))
        mm.add_command(label=tr("パッドの登録を解除"), command=self.clear_head_pad,
                       state="normal" if head is not None or sub is not None else "disabled")

    def start_learn_pad(self, key):
        if not self.midi_in.key:
            messagebox.showinfo(APP, tr("先に「再生 → MIDI入力」で MIDI 入力を選んでください"))
            return
        self.learn_pad = key
        self.status(tr("「%s」にしたいパッドを叩いてください…") % (tr("頭 ●") if key == "tap_head_note" else tr("刻み ・")))

    def start_learn_head(self):
        self.start_learn_pad("tap_head_note")

    def clear_head_pad(self):
        self.cfg.pop("tap_head_note", None)
        self.cfg.pop("tap_sub_note", None)
        save_config(self.cfg)
        self.status(tr("パッドの登録を解除しました。拍子の入力中は、最初に叩いたパッドが「頭」になります"))

    def set_midi_in(self, key, quiet=False):
        if key is None:
            self.midi_in.close()
            self.cfg.pop("midi_in", None)
            save_config(self.cfg)
            self.status(tr("MIDI入力を使わない設定にしました"))
            return True
        if not self.midi_in.open(key):
            if not quiet:
                messagebox.showwarning(APP, tr("MIDI入力を開けませんでした"))
            return False
        self.cfg["midi_in"] = list(key)
        save_config(self.cfg)
        if not quiet:
            self.status(tr("MIDI入力: %s  (パッドで音が鳴ります。録音・ステップ録音で記録、タップテンポ/タップ拍子でタップ)") % self.midi_in.name)
        return True

    def preview_raw(self, nn, v=100):
        """ノート番号をそのまま鳴らす (マップ編集の試聴用)"""
        if self.out[0] in ("synth", "vst") and self.engine:
            self.engine.preview(nn, v)
        elif self.out[0] == "midi":
            self.midi.send(0x90 | CH, nn, v)
            self.root.after(200, lambda: self.midi.send(0x80 | CH, nn, 0))

    def show_deps(self):
        def yn(b):
            return "OK" if b else tr("未インストール")
        txt = (tr("内蔵ドラム音源 (numpy, sounddevice): %s\n"
               "VST3 / AU (pedalboard): %s\n"
               "MIDI出力: %s\n\n"
               "入れ方:  pip install numpy sounddevice pedalboard python-rtmidi\n"
               "(Linux で sounddevice が動かないときは  sudo apt install libportaudio2)")) % (
            yn(self.audio_ok()), yn(bool(pedalboard())),
            tr("OK (Windows標準)") if IS_WIN else ("OK (CoreMIDI)" if IS_MAC and self.midi.cm else yn(rtmidi is not None)))
        messagebox.showinfo(APP, txt)

    # ------------------------------------------------ 状態
    def status(self, msg):
        self.status_var.set(msg)

    def update_title(self):
        nm = os.path.basename(self.path) if self.path else tr("無題")
        self.root.title("%s%s — %s  %s" % ("*" if self.dirty else "", nm, APP, APP_SUB))

    def push_undo(self):
        self.undo_stack.append(self.song.snapshot())
        if len(self.undo_stack) > 200:
            self.undo_stack.pop(0)
        self.redo_stack.clear()
        self.set_dirty()

    def set_dirty(self):
        if not self.dirty:
            self.dirty = True
            self.update_title()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.song.snapshot())
            self.song.restore(self.undo_stack.pop())
            self.after_restore()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.song.snapshot())
            self.song.restore(self.redo_stack.pop())
            self.after_restore()

    def after_restore(self):
        self.meas_var.set(str(self.song.measures))
        self.set_dirty()
        self.redraw_all()

    # ------------------------------------------------ 描画
    def step(self):
        return PPQ * 4 // self.res

    def dims(self):
        return int(self.song.total() * self.ppx) + 2, len(self.song.rows) * self.RH

    def redraw_all(self):
        s, ppx, RH = self.song, self.ppx, self.RH
        s.rev += 1
        tot = s.total()
        bars = s.bars()
        W, H = self.dims()
        self.row_index = {n: i for i, n in enumerate(s.rows)}
        g = self.grid
        g.delete("all")
        g.config(scrollregion=(0, 0, W, H))
        beats = []                              # 拍 (まとまり) の頭。小節ごとに拍子が違ってもよい
        for m in range(s.measures):
            for k, b in enumerate(s.beat_ticks(m)):
                beats.append((bars[m] + b, k))
        beats.append((tot, 0))
        for (b0, k), (b1, _) in zip(beats, beats[1:]):
            g.create_rectangle(b0 * ppx, 0, b1 * ppx, H, width=0, tags="bg",
                               fill=C_BEAT_A if k % 2 == 0 else C_BEAT_B)
        st = self.step()
        bset = {b for b, _ in beats}
        mset = set(bars)
        steps = set()
        for m in range(s.measures):             # 細かい線は小節の頭から刻む
            steps.update(range(bars[m], bars[m + 1], st))
        for t in sorted(steps | bset | mset):
            col = C_MEAS if t in mset else C_BEAT if t in bset else C_STEP
            g.create_line(t * ppx, 0, t * ppx, H, fill=col, tags="lines", width=2 if t in mset else 1)
        for i in range(len(s.rows) + 1):
            g.create_line(0, i * RH, W, i * RH, fill=C_ROWLINE, tags="lines")
        self.note_items = {}
        self.selnotes = {k for k in self.selnotes if k[1] in s.notes.get(k[0], {})}
        for n, d in s.notes.items():
            if n in self.row_index:
                for t in d:
                    if t < tot:
                        self.draw_note(n, t)
        self.draw_overlays()
        self.draw_header()
        self.draw_ruler()
        self.draw_lane()
        self.draw_lanelbl()

    def note_box(self, n, t):
        i = self.row_index[n]
        x0 = t * self.ppx + 1
        # ドラムは「打点」なので、グリッドが粗くても横に伸ばさない (最大14px、隣と必ずすき間)
        w = clamp(self.step() * self.ppx - 3, 3, 14 * self.S)
        p = max(2, int(4 * self.S))
        return x0, i * self.RH + p, x0 + w, (i + 1) * self.RH - p + 1

    def draw_note(self, n, t):
        self.song.rev += 1
        key = (n, t)
        if key in self.note_items:
            self.grid.delete(self.note_items.pop(key))
        d = self.song.notes.get(n, {})
        if t not in d or n not in self.row_index or t >= self.song.total():
            return
        v = d[t]
        col = blend(C_BG, ncolor(n), 0.3 + 0.7 * v / 127)
        if key in self.selnotes:
            self.note_items[key] = self.grid.create_rectangle(*self.note_box(n, t), fill=blend(col, C_HI, .35),
                                                              outline=C_HI, width=2, tags="note")
            return
        edge = C_HI if v >= 120 else col
        self.note_items[key] = self.grid.create_rectangle(*self.note_box(n, t), fill=col, outline=edge, tags="note")

    def draw_overlays(self):
        g, RH = self.grid, self.RH
        W, H = self.dims()
        g.delete("selrow", "selarea", "cursor")
        if self.sel_row in self.row_index:
            i = self.row_index[self.sel_row]
            g.create_rectangle(0, i * RH, W, (i + 1) * RH, fill=C_SELROW, width=0, tags="selrow")
            g.tag_raise("selrow", "bg")
        if self.sel:
            a, b = self.sel_ticks()
            g.create_rectangle(a * self.ppx, 0, b * self.ppx, H,
                               fill=C_ACC, stipple="gray12", width=0, tags="selarea")
            g.tag_raise("selarea", "bg")
            if g.find_withtag("selrow"):
                g.tag_raise("selarea", "selrow")
        x = self.start_tick * self.ppx
        g.create_line(x, 0, x, H, fill=C_CURSOR, dash=(4, 3), tags="cursor")
        g.delete("pastepos")
        if self.paste_tick is not None and self.mode.get() == "select":
            x = self.paste_tick * self.ppx
            g.create_line(x, 0, x, H, fill=C_ACC, width=2, dash=(2, 2), tags="pastepos")

    def draw_header(self):
        h, s, RH, HW = self.header, self.song, self.RH, self.HW
        s.rev += 1
        h.delete("all")
        h.config(scrollregion=(0, 0, HW, len(s.rows) * RH))
        mw = int(22 * self.S)
        for i, n in enumerate(s.rows):
            y0 = i * RH
            sel = n == self.sel_row
            hit = self.row_hits.get(n)
            bg = C_SELHDR if sel else C_PANEL
            if hit and time.perf_counter() - hit[0] < 0.25:        # MIDI パッドで叩かれた行を光らせる
                bg = blend(bg, ncolor(n), 0.35 + 0.4 * hit[1] / 127.0)
            h.create_rectangle(0, y0, HW, y0 + RH, fill=bg, outline=C_HDRLINE)
            h.create_rectangle(0, y0 + 1, int(4 * self.S), y0 + RH - 1, fill=ncolor(n), width=0)
            muted = n in s.mute
            h.create_text(int(12 * self.S), y0 + RH / 2, anchor="w", text=s.row_name(n),
                          fill=C_DIM if muted else (C_HI if sel else C_TEXT), font=FONTB if sel else FONT)
            on = s.out_note(n)
            remap = n >= 128 or on != n
            h.create_text(HW - mw - int(8 * self.S), y0 + RH / 2, anchor="e", text=("→%d" % on) if remap else str(n),
                          fill=C_ACC if remap else C_DIM, font=FONT)
            h.create_rectangle(HW - mw - 4, y0 + 3, HW - 6, y0 + RH - 3,
                               fill="#d9534f" if muted else C_TROUGH, outline="#d9534f" if muted else C_SEP2)
            h.create_text(HW - mw / 2 - 5, y0 + RH / 2, text="M", fill="#fff" if muted else C_DIM, font=FONT)

    def draw_ruler(self):
        r, s, ppx = self.ruler, self.song, self.ppx
        W, _ = self.dims()
        bars = s.bars()
        r.delete("all")
        r.config(scrollregion=(0, 0, W, self.RUL))
        r.create_rectangle(0, 0, W, self.RUL, fill=C_PANEL, width=0)
        if self.sel:
            a, b = self.sel_ticks()
            r.create_rectangle(a * ppx, 0, b * ppx, self.RUL, fill=C_SELRUL, width=0)
        last_x = -1e9
        for mi in range(s.measures + 1):
            x = bars[mi] * ppx
            r.create_line(x, 0, x, self.RUL, fill=C_MEAS)
            if mi >= s.measures:
                break
            marks = []
            if mi in s.meters and (mi > 0 or len(s.meters) > 1 or s.is_cycle(0) or s.meters[0].get("grouping")):
                marks.append(s.meter_label(mi))
            if mi in s.tempos and (mi > 0 or len(s.tempos) > 1):
                marks.append("♩%g" % s.tempos[mi])
            if marks or x - last_x > 26 * self.S:      # 狭い小節は番号を間引く (変化のある小節は必ず表示)
                insel = self.sel and self.sel[0] <= mi < self.sel[1]
                r.create_text(x + 5, self.RUL / 2, anchor="w", text=str(mi + 1),
                              fill=C_RULSEL_TEXT if insel else C_TEXT, font=FONTB)
                last_x = x
            if marks:
                r.create_text(x + 5 + (len(str(mi + 1)) * 8 + 6) * self.S, self.RUL / 2, anchor="w",
                              text="  ".join(marks), fill=C_ACC, font=FONT)
            for bt in s.beat_ticks(mi)[1:]:
                bx = x + bt * ppx
                r.create_line(bx, self.RUL * 0.6, bx, self.RUL, fill=C_BEAT)
        x = self.start_tick * ppx
        k = 6 * self.S
        r.create_polygon(x - k, 0, x + k, 0, x, k * 1.4, fill=C_CURSOR, outline="")
        r.create_line(0, self.RUL - 1, W, self.RUL - 1, fill=C_SEP)
        self.update_loop_label()

    def update_loop_label(self):
        if self.sel:
            a, b = self.sel[0] + 1, self.sel[1]
            txt = "%d" % a if a == b else "%d–%d" % (a, b)
        else:
            txt = tr("全体")
        self.loop_btn.config(text=txt)
        self.relayout_toolbar()

    def draw_lane(self):
        L, s, ppx, LH = self.lane, self.song, self.ppx, self.LH
        W, _ = self.dims()
        tot = s.total()
        L.delete("all")
        L.config(scrollregion=(0, 0, W, LH))
        top, bot = 8, LH - 6
        for v in (32, 64, 96, 127):
            y = bot - (bot - top) * v / 127
            L.create_line(0, y, W, y, fill=C_LANELINE)
        for x in s.bars():
            L.create_line(x * ppx, 0, x * ppx, LH, fill=C_BEAT)
        w = max(3, min(self.step() * ppx * .6, 12 * self.S))
        col = ncolor(self.sel_row)
        for t, v in s.notes.get(self.sel_row, {}).items():
            if t >= tot:
                continue
            x = t * ppx + 2
            y = bot - (bot - top) * v / 127
            L.create_rectangle(x, y, x + w, bot, fill=col, outline="")

    def draw_lanelbl(self):
        c = self.lanelbl
        c.delete("all")
        S = self.S
        c.create_text(int(12 * S), int(16 * S), anchor="w", text=tr("ベロシティ"), fill=C_DIM, font=FONT)
        c.create_text(int(12 * S), int(38 * S), anchor="w", text=self.song.row_name(self.sel_row),
                      fill=ncolor(self.sel_row), font=FONTL)
        c.create_text(int(12 * S), self.LH - int(16 * S), anchor="w", text=tr("なぞって一括変更"), fill=C_DIM, font=FONT)

    def draw_playhead(self, tick):
        x = tick * self.ppx
        _, H = self.dims()
        for c, h in ((self.grid, H), (self.ruler, self.RUL), (self.lane, self.LH)):
            if c.find_withtag("ph"):
                c.coords("ph", x, 0, x, h)
                c.tag_raise("ph")
            else:
                c.create_line(x, 0, x, h, fill=C_PLAY, width=max(2, int(2 * self.S)), tags="ph")
        if self.follow.get():
            W, _ = self.dims()
            left = self.grid.canvasx(0)
            vw = self.grid.winfo_width()
            if x > left + vw * 0.92 or x < left:
                self.xview("moveto", max(0.0, (x - vw * 0.08) / W))

    # ------------------------------------------------ スクロール/ズーム
    def xview(self, *a):
        for c in (self.grid, self.ruler, self.lane):
            c.xview(*a)

    def yview(self, *a):
        for c in (self.grid, self.header):
            c.yview(*a)

    def on_wheel(self, e, d=None):
        if d is None:
            if not e.delta:
                return "break"
            d = 1 if e.delta > 0 else -1
        zoom_mask = 0x4 | (0x8 if IS_MAC else 0)
        if e.state & zoom_mask:
            self.zoom(1.15 if d > 0 else 1 / 1.15)
        else:
            horiz = self.wheel_mode.get() == "h"
            if e.state & 0x1:                  # Shift を押している間は逆の向き
                horiz = not horiz
            if horiz:
                self.xview("scroll", -d * 4, "units")
            else:
                self.yview("scroll", -d * (1 if IS_MAC else 2), "units")
        return "break"

    def zoom(self, f):
        left_tick = self.grid.canvasx(0) / self.ppx
        self.ppb = clamp(self.ppb * f, 24 * self.S, 640 * self.S)
        self.redraw_all()
        W, _ = self.dims()
        self.xview("moveto", left_tick * self.ppx / W)

    # ------------------------------------------------ グリッド操作
    def g_pos(self, e):
        x, y = self.grid.canvasx(e.x), self.grid.canvasy(e.y)
        i = int(y // self.RH)
        t = int(x / self.ppx)
        if not (0 <= i < len(self.song.rows)) or not (0 <= t < self.song.total()):
            return None
        st = self.step()
        return i, t // st * st, t

    def g_press(self, e, btn):
        self.grid.focus_set()
        m = self.mode.get()
        if m == "select":
            return self.s_press(e) if btn == 1 else self.s_menu(e)
        p = self.g_pos(e)
        if not p:
            return
        i, cell, _ = p
        n = self.song.rows[i]
        self.push_undo()
        ghost = e.state & (0x10 if IS_MAC else 0x4)
        if btn == 3 or self.song.in_range(n, cell, cell + self.step()):
            mode, vel = "erase", 0
        else:
            mode = "paint"
            vel = self.vget(self.v_acc, 127) if e.state & 0x1 else self.vget(self.v_ghost, 40) if ghost \
                else self.vget(self.v_norm, 100)
        self.drag = {"mode": mode, "vel": vel, "last": None}
        if n != self.sel_row:
            self.sel_row = n
            self.draw_overlays()
            self.draw_header()
            self.draw_lanelbl()
        self.apply_cell(i, cell)

    def g_drag(self, e):
        if self.sdrag:
            return self.s_drag(e)
        if not self.drag:
            return
        p = self.g_pos(e)
        if p:
            self.apply_cell(p[0], p[1])
        self.g_hover(e)

    def g_release(self, e):
        if self.sdrag:
            return self.s_release(e)
        self.drag = None

    # ------------------------------------------------ 編集モード / 選択モード
    def on_mode(self):
        m = self.mode.get()
        cur = {"pencil": "pencil", "select": "arrow"}.get(m, "")
        try:
            self.grid.config(cursor=cur)
        except Exception:
            self.grid.config(cursor="")
        if m != "select" and self.selnotes:
            self.set_selnotes(set())
        self.draw_overlays()
        self.status({"pencil": tr("鉛筆: クリック/ドラッグで置く (置いてある所から始めると消す)。右クリックで消す"),
                     "select": tr("選択: ドラッグで囲んで選ぶ / Shift+クリックで追加 / 選んだノートをドラッグで移動。"
                               "空いた所をクリックした位置に貼り付け")}.get(m, ""))

    def set_mode(self, m):
        self.mode.set(m)
        self.on_mode()

    def set_selnotes(self, new):
        old = self.selnotes
        self.selnotes = set(new)
        for k in old ^ self.selnotes:
            if k[1] in self.song.notes.get(k[0], {}):
                self.draw_note(*k)
        if self.selnotes:
            self.status(tr("%d音を選択中  (%sC コピー / %sV 貼り付け / %sD 複製 / Delete 削除 / ←→ 移動 / ↑↓ 強弱)")
                        % (len(self.selnotes), MODL, MODL, MODL))

    def hit_note(self, e):
        p = self.g_pos(e)
        if not p:
            return None
        n = self.song.rows[p[0]]
        x = self.grid.canvasx(e.x)
        for t in self.song.notes.get(n, {}):
            x0, _, x1, _ = self.note_box(n, t)
            if x0 - 2 <= x <= x1 + 2:
                return (n, t)
        return None

    def s_press(self, e):
        x, y = self.grid.canvasx(e.x), self.grid.canvasy(e.y)
        hit = self.hit_note(e)
        shift = e.state & 0x1
        if hit:
            if shift:
                self.set_selnotes(self.selnotes ^ {hit})
                self.sdrag = None
                return
            if hit not in self.selnotes:
                self.set_selnotes({hit})
            if hit[0] != self.sel_row:
                self.sel_row = hit[0]
                self.draw_overlays()
                self.draw_header()
                self.draw_lane()
                self.draw_lanelbl()
            self.preview(hit[0], self.song.notes[hit[0]][hit[1]])
            self.sdrag = {"kind": "move", "x0": x, "y0": y, "dt": 0, "dr": 0, "px": 0, "py": 0}
        else:
            p = self.g_pos(e)
            self.sdrag = {"kind": "band", "x0": x, "y0": y, "base": set(self.selnotes) if shift else set(),
                          "cell": p[1] if p else None, "moved": False}
            if not shift:
                self.set_selnotes(set())

    def s_drag(self, e):
        d = self.sdrag
        x, y = self.grid.canvasx(e.x), self.grid.canvasy(e.y)
        g, s = self.grid, self.song
        if d["kind"] == "band":
            if abs(x - d["x0"]) + abs(y - d["y0"]) > 4:
                d["moved"] = True
            g.delete("band")
            g.create_rectangle(d["x0"], d["y0"], x, y, outline=C_ACC, dash=(3, 2), tags="band")
            t0, t1 = sorted((d["x0"] / self.ppx, x / self.ppx))
            r0, r1 = sorted((int(d["y0"] // self.RH), int(y // self.RH)))
            inside = set()
            for i in range(max(0, r0), min(len(s.rows) - 1, r1) + 1):
                n = s.rows[i]
                for t in s.notes.get(n, {}):
                    bx0, _, bx1, _ = self.note_box(n, t)
                    if bx1 / self.ppx >= t0 and bx0 / self.ppx <= t1:
                        inside.add((n, t))
            self.set_selnotes(d["base"] | inside)
            return
        st = self.step()
        dt = int(round((x - d["x0"]) / self.ppx / st)) * st
        dr = int(round((y - d["y0"]) / self.RH))
        idx = [self.row_index[n] for n, _ in self.selnotes if n in self.row_index]
        ts = [t for _, t in self.selnotes]
        if not idx:
            return
        dr = clamp(dr, -min(idx), len(s.rows) - 1 - max(idx))
        dt = clamp(dt, -min(ts), s.total() - 1 - max(ts))
        px, py = dt * self.ppx, dr * self.RH
        for k in self.selnotes:
            it = self.note_items.get(k)
            if it:
                g.move(it, px - d["px"], py - d["py"])
        d.update(dt=dt, dr=dr, px=px, py=py)
        self.status(tr("移動: %+d マス / %+d 行") % (dt // st, dr))

    def s_release(self, e):
        d, self.sdrag = self.sdrag, None
        if d["kind"] == "band":
            self.grid.delete("band")
            if not d["moved"] and d["cell"] is not None:     # 空いた所をクリック = 貼り付け位置
                self.paste_tick = d["cell"]
                self.draw_overlays()
                if self.note_clip:
                    self.status(tr("貼り付け位置を決めました。%sV で貼り付け") % MODL)
                return
            self.set_selnotes(self.selnotes)
            return
        if not (d["dt"] or d["dr"]):
            return
        s = self.song
        self.push_undo()
        moved = [(n, t, s.notes[n][t]) for n, t in self.selnotes if t in s.notes.get(n, {})]
        for n, t, v in moved:
            del s.notes[n][t]
        new = set()
        for n, t, v in moved:
            nn = s.rows[self.row_index[n] + d["dr"]] if n in self.row_index else n
            s.put(nn, t + d["dt"], v)
            new.add((nn, t + d["dt"]))
        self.selnotes = new
        self.redraw_all()
        self.set_selnotes(new)

    def s_menu(self, e):
        hit = self.hit_note(e)
        if hit and hit not in self.selnotes:
            self.set_selnotes({hit})
        p = self.g_pos(e)
        if p and not hit:
            self.paste_tick = p[1]
            self.draw_overlays()
        m = tk.Menu(self.root, tearoff=0)
        on = "normal" if self.selnotes else "disabled"
        m.add_command(label=tr("コピー"), accelerator=MODL + "C", command=self.copy_notes, state=on)
        m.add_command(label=tr("切り取り"), accelerator=MODL + "X", command=self.cut_any, state=on)
        m.add_command(label=tr("ここに貼り付け"), accelerator=MODL + "V", command=self.paste_notes,
                      state="normal" if self.note_clip else "disabled")
        m.add_command(label=tr("直後に複製"), accelerator=MODL + "D", command=self.dup_notes, state=on)
        m.add_command(label=tr("削除"), accelerator="Delete", command=self.delete_notes, state=on)
        m.add_separator()
        m.add_command(label=tr("ベロシティを一括で増減…"), command=self.scale_vel, state=on)
        m.add_command(label=tr("ベロシティをばらつかせる…"), command=self.humanize, state=on)
        m.tk_popup(e.x_root, e.y_root)

    def sel_span(self, keys):
        """選んだノートの先頭 (グリッドに合わせる) と、拍単位に切り上げた長さ"""
        ts = [t for _, t in keys]
        st, beat = self.step(), PPQ * 4 // self.song.meter_of(self.song.bar_at(min(ts)))[1]
        base = min(ts) // st * st
        span = -(-(max(ts) - base + 1) // beat) * beat
        return base, span

    def copy_notes(self):
        if not self.selnotes:
            return
        s = self.song
        base, span = self.sel_span(self.selnotes)
        self.note_clip = (span, [(n, t - base, s.notes[n][t]) for n, t in sorted(self.selnotes)
                                 if t in s.notes.get(n, {})])
        self.clip_kind = "notes"
        self.paste_tick = base + span          # 何もしなければ直後に貼る。空いた所をクリックすればそこへ
        self.draw_overlays()
        self.status(tr("%d音をコピーしました (貼り付けは空いた所をクリックしてから %sV)") % (len(self.note_clip[1]), MODL))

    def paste_notes(self, dest=None):
        if not self.note_clip:
            self.status(tr("ノートがコピーされていません"))
            return
        s = self.song
        span, items = self.note_clip
        if dest is None:
            dest = self.paste_tick if self.paste_tick is not None else self.start_tick
        self.push_undo()
        new = set()
        for n, t, v in items:
            s.put(n, dest + t, v)
            new.add((n, dest + t))
        self.extend_to(dest + span)
        self.paste_tick = dest + span           # 続けて貼ると後ろにつながる
        if self.mode.get() != "select":
            self.mode.set("select")
            self.on_mode()
        self.selnotes = new
        self.redraw_all()
        self.set_selnotes(new)

    def dup_notes(self):
        if not self.selnotes:
            return
        base, span = self.sel_span(self.selnotes)
        self.copy_notes()
        self.paste_notes(base + span)

    def delete_notes(self):
        if not self.selnotes:
            return
        self.push_undo()
        for n, t in self.selnotes:
            self.song.notes.get(n, {}).pop(t, None)
        self.selnotes = set()
        self.redraw_all()

    def nudge(self, d):
        if not self.selnotes:
            return
        s, dt = self.song, d * self.step()
        ts = [t for _, t in self.selnotes]
        if min(ts) + dt < 0 or max(ts) + dt >= s.total():
            return
        self.push_undo()
        moved = [(n, t, s.notes[n][t]) for n, t in self.selnotes]
        for n, t, v in moved:
            del s.notes[n][t]
        for n, t, v in moved:
            s.put(n, t + dt, v)
        self.selnotes = {(n, t + dt) for n, t, v in moved}
        self.redraw_all()

    def vel_sel(self, d):
        if not self.selnotes:
            return
        self.push_undo()
        for n, t in self.selnotes:
            dd = self.song.notes[n]
            dd[t] = clamp(dd[t] + d, 1, 127)
            self.draw_note(n, t)
        self.draw_lane()
        vs = [self.song.notes[n][t] for n, t in self.selnotes]
        self.status(tr("ベロシティ %d〜%d") % (min(vs), max(vs)))

    # 選択モードのノート選択と、ルーラーの小節選択を状況で使い分ける
    def copy_any(self):
        if self.selnotes:
            self.copy_notes()
        else:
            self.copy_sel()
            if self.sel:
                self.clip_kind = "measures"

    def cut_any(self):
        if self.selnotes:
            self.copy_notes()
            self.delete_notes()
        else:
            self.cut_sel()
            if self.sel:
                self.clip_kind = "measures"

    def paste_any(self):
        if self.clip_kind == "notes" and self.note_clip:
            self.paste_notes()
        else:
            self.paste()

    def dup_any(self):
        if self.selnotes:
            self.dup_notes()
        else:
            self.duplicate()

    def delete_any(self):
        if self.step_on:
            self.step_back()
            return
        if self.selnotes:
            self.delete_notes()
        else:
            self.clear_sel()

    def select_all_any(self):
        if self.mode.get() == "select":
            self.set_selnotes({(n, t) for n, d in self.song.notes.items() if n in self.row_index
                               for t in d if t < self.song.total()})
        else:
            self.select_all()

    def escape(self):
        if self.step_rec:
            self.toggle_step_rec()
            return
        if self.step_on:
            self.step_toggle(False)
            return
        if self.selnotes:
            self.set_selnotes(set())
            self.status(tr("選択を解除しました"))
        else:
            self.clear_selection()

    def apply_cell(self, i, cell):
        if self.drag["last"] == (i, cell):
            return
        self.drag["last"] = (i, cell)
        n, st = self.song.rows[i], self.step()
        if self.drag["mode"] == "paint":
            if not self.song.in_range(n, cell, cell + st):
                self.song.put(n, cell, self.drag["vel"])
                self.draw_note(n, cell)
                self.preview(n, self.drag["vel"])
        else:
            for t in self.song.in_range(n, cell, cell + st):
                del self.song.notes[n][t]
                self.draw_note(n, t)
        if n == self.sel_row:
            self.draw_lane()

    def g_hover(self, e):
        p = self.g_pos(e)
        if not p:
            return
        i, cell, _ = p
        s = self.song
        n = s.rows[i]
        hit = s.in_range(n, cell, cell + self.step())
        vel = tr("  ｜  ベロシティ %d") % s.notes[n][hit[0]] if hit else ""
        bar = s.bar_at(cell)
        bt = s.beat_ticks(bar)
        r = cell - s.bar_start(bar)
        bi = max(i for i, b in enumerate(bt) if b <= r)
        num, den, _ = s.meter_of(bar)
        self.status(tr("%d小節 %d拍 %03d  ｜  %d/%d  ♩%g  ｜  %s (%d)%s") % (
            bar + 1, bi + 1, r - bt[bi], num, den, s.tempo_at_bar(bar), s.row_name(n), s.out_note(n), vel))

    @staticmethod
    def vget(var, default):
        try:
            return int(clamp(int(var.get()), 1, 127))
        except (tk.TclError, ValueError):
            var.set(default)
            return default

    # ------------------------------------------------ 音色の列
    def h_row(self, e):
        i = int(self.header.canvasy(e.y) // self.RH)
        return i if 0 <= i < len(self.song.rows) else None

    def h_press(self, e):
        i = self.h_row(e)
        if i is None:
            return
        n = self.song.rows[i]
        self.row_drag = None
        if e.x >= self.HW - 30 * self.S:
            self.song.mute ^= {n}
            self.set_dirty()
            self.draw_header()
            return
        self.sel_row = n
        self.row_drag = {"from": i, "y": e.y, "to": None}
        self.preview(n, self.vget(self.v_norm, 100))
        self.draw_overlays()
        self.draw_header()
        self.draw_lane()
        self.draw_lanelbl()

    # 左の音色の行をドラッグで並べ替え
    def h_drag(self, e):
        d = getattr(self, "row_drag", None)
        if not d:
            return
        if d["to"] is None and abs(e.y - d["y"]) < self.RH * 0.4:
            return
        h = self.header
        if e.y < 0:                                  # 端まで行ったらスクロール
            self.yview("scroll", -1, "units")
        elif e.y > h.winfo_height():
            self.yview("scroll", 1, "units")
        n = len(self.song.rows)
        to = int(clamp(round(h.canvasy(e.y) / self.RH), 0, n))   # 行と行の間 (0〜n)
        d["to"] = to
        h.config(cursor="sb_v_double_arrow")
        h.delete("dragmark")
        y = to * self.RH
        h.create_rectangle(0, d["from"] * self.RH, self.HW, (d["from"] + 1) * self.RH,
                           outline=C_ACC, width=1, tags="dragmark")
        h.create_line(0, y, self.HW, y, fill=C_ACC, width=3, tags="dragmark")
        self.status(tr("%s を移動: 離したところに入ります") % self.song.row_name(self.song.rows[d["from"]]))

    def h_release(self, e):
        d, self.row_drag = getattr(self, "row_drag", None), None
        h = self.header
        h.delete("dragmark")
        h.config(cursor="")
        if not d or d["to"] is None:
            return
        i, to = d["from"], d["to"]
        if to > i:
            to -= 1
        if to == i:
            self.draw_header()
            return
        self.push_undo()
        r = self.song.rows
        r.insert(to, r.pop(i))
        self.set_dirty()
        self.redraw_all()
        self.status(tr("%s を %d 行目に移動しました") % (self.song.row_name(r[to]), to + 1))

    def h_menu(self, e):
        i = self.h_row(e)
        if i is None:
            return
        n = self.song.rows[i]
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label=tr("上へ移動"), command=lambda: self.move_row(i, -1), state="normal" if i > 0 else "disabled")
        m.add_command(label=tr("下へ移動"), command=lambda: self.move_row(i, 1),
                      state="normal" if i < len(self.song.rows) - 1 else "disabled")
        m.add_separator()
        m.add_command(label=tr("送るノート番号を変更… (ドラムマップ)"), command=lambda: self.map_dialog(n))
        m.add_command(label=tr("名前を変更…"), command=lambda: self.rename_row(n))
        m.add_command(label=tr("この下に行を追加…"), command=lambda: self.add_row(i))
        m.add_separator()
        m.add_command(label=tr("この行をヒューマナイズ…"), command=lambda: self.humanize_row(n))
        m.add_command(label=tr("この行のノートをクリア (選択範囲 / 全体)"), command=lambda: self.clear_row(n))
        m.add_command(label=tr("この行を非表示"), command=lambda: self.hide_row(n))
        m.tk_popup(e.x_root, e.y_root)

    # ------------------------------------------------ ドラムマップ
    def map_dialog(self, n, new_row_at=None):
        """行が実際に送るノート番号を決める。番号を変えるたびに試聴できる。"""
        s = self.song
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("送るノート番号"))
        top.transient(self.root)
        fr = ttk.Frame(top, padding=14)
        fr.pack(fill="both", expand=True)
        name_var = tk.StringVar(value=s.row_name(n) if new_row_at is None else "")
        num_var = tk.StringVar(value=str(s.out_note(n) if new_row_at is None else 38))
        ttk.Label(fr, text=tr("名前")).grid(row=0, column=0, sticky="w", pady=4)
        ent = ttk.Entry(fr, textvariable=name_var, width=24, font=FONT)
        ent.grid(row=0, column=1, columnspan=3, sticky="ew", pady=4)
        ttk.Label(fr, text=tr("送るノート番号")).grid(row=1, column=0, sticky="w", pady=4)
        hint = ttk.Label(fr, text="", style="Dim.TLabel")

        def cur():
            try:
                return int(clamp(int(num_var.get()), 0, 127))
            except ValueError:
                return None

        def changed(*_):
            v = cur()
            hint.config(text=(tr("GM では「%s」") % GM.get(v, tr("割り当てなし"))) if v is not None else tr("0〜127 で入力"))

        def listen(*_):
            changed()
            v = cur()
            if v is not None:
                self.preview_raw(v, self.vget(self.v_norm, 100))

        sp = ttk.Spinbox(fr, from_=0, to=127, width=5, textvariable=num_var, command=listen, font=FONT)
        sp.grid(row=1, column=1, sticky="w", pady=4)
        sp.bind("<Return>", listen)
        ttk.Button(fr, text=tr("試聴"), command=listen).grid(row=1, column=2, padx=6)
        hint.grid(row=2, column=1, columnspan=3, sticky="w")
        ttk.Label(fr, text=tr("▲▼で番号を変えると、その番号の音が鳴ります。\n音源 (BFD など) 側で鳴った楽器を確かめながら合わせてください。"),
                  style="Dim.TLabel").grid(row=3, column=0, columnspan=4, sticky="w", pady=(10, 0))
        changed()

        def ok():
            v = cur()
            if v is None:
                return
            self.push_undo()
            row = n
            if new_row_at is not None:
                row = s.new_row_id()
                s.rows.insert(new_row_at + 1, row)
            nm = name_var.get().strip()
            if row < 128 and v == row:
                s.outmap.pop(row, None)
            else:
                s.outmap[row] = v
            if nm and nm != (nname(row) if row < 128 else ""):
                s.names[row] = nm
            elif row in s.names and not nm:
                s.names.pop(row)
            if row >= 128 and not nm:
                s.names[row] = "%s (%d)" % (GM.get(v, tr("音色")), v)
            if s.map_name == tr("GM (標準)"):
                s.map_name = tr("カスタム")
            self.sel_row = row
            top.destroy()
            self.redraw_all()

        bf = ttk.Frame(top, padding=(14, 0, 14, 14))
        bf.pack(fill="x")
        ttk.Button(bf, text="OK", style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(bf, text=tr("キャンセル"), command=top.destroy).pack(side="right", padx=6)
        top.grab_set()
        (ent if new_row_at is not None else sp).focus_set()

    def rename_row(self, n):
        v = simpledialog.askstring(APP, tr("行の名前"), initialvalue=self.song.row_name(n), parent=self.root)
        if v is None:
            return
        self.push_undo()
        if v.strip():
            self.song.names[n] = v.strip()
        else:
            self.song.names.pop(n, None)
        self.redraw_all()

    def add_row(self, i):
        self.map_dialog(None, new_row_at=i)

    def map_reset(self):
        if not messagebox.askyesno(APP, tr("ドラムマップを標準の GM に戻しますか?\n(自分で追加した行の名前と送り先も消えます。ノートは残ります)")):
            return
        self.push_undo()
        s = self.song
        s.outmap, s.names, s.map_name = {}, {}, tr("GM (標準)")
        s.rows = [n for n in s.rows if n < 128 or s.notes.get(n)]
        self.redraw_all()
        self.status(tr("ドラムマップを GM に戻しました"))

    def map_save(self):
        p = filedialog.asksaveasfilename(defaultextension=".dmap", initialfile=self.song.map_name + ".dmap",
                                         filetypes=[(tr("ドラムマップ"), "*.dmap")])
        if not p:
            return
        self.song.map_name = os.path.splitext(os.path.basename(p))[0]
        try:
            with open(p, "w", encoding="utf-8") as f:
                json.dump(self.song.map_json(), f, ensure_ascii=False, indent=1)
            self.cfg["last_map"] = p
            save_config(self.cfg)
            self.status(tr("ドラムマップを保存しました: ") + p)
            self.update_out_label()
        except Exception as ex:
            messagebox.showerror(APP, tr("保存できませんでした:\n%s") % ex)

    def map_load(self, p=None):
        p = p or filedialog.askopenfilename(filetypes=[(tr("ドラムマップ"), "*.dmap"), (tr("すべて"), "*.*")])
        if not p:
            return
        try:
            with open(p, encoding="utf-8") as f:
                j = json.load(f)
        except Exception as ex:
            messagebox.showerror(APP, tr("読み込めませんでした:\n%s") % ex)
            return
        self.push_undo()
        self.song.apply_map_json(j)
        self.cfg["last_map"] = p
        save_config(self.cfg)
        self.redraw_all()
        self.update_out_label()
        self.status(tr("ドラムマップ「%s」を読み込みました") % self.song.map_name)

    def move_row(self, i, d):
        self.push_undo()
        r = self.song.rows
        r[i], r[i + d] = r[i + d], r[i]
        self.redraw_all()

    def clear_row(self, n):
        self.push_undo()
        a, b = self.sel_ticks() if self.sel else (0, self.song.total())
        self.song.clear_range(a, b, only=n)
        self.redraw_all()

    def hide_row(self, n):
        if self.song.notes.get(n) and not messagebox.askyesno(
                APP, tr("%s にはノートがあります。行を隠しますか?\n(ノートは残り、書き出しにも含まれます)") % self.song.row_name(n)):
            return
        self.push_undo()
        self.song.rows.remove(n)
        self.redraw_all()

    def rows_dialog(self):
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("表示する音色"))
        top.transient(self.root)
        ttk.Label(top, text=tr("表示する音色を選んでください (複数選択可 / ● はノートあり)"), padding=10).pack(anchor="w")
        fr = ttk.Frame(top, padding=(10, 0))
        fr.pack(fill="both", expand=True)
        lb = tk.Listbox(fr, selectmode="multiple", height=24, width=44, exportselection=False, font=FONT,
                        bg=C_FIELD, fg=C_TEXT, selectbackground=C_ACC, selectforeground=C_ON_ACC,
                        highlightthickness=0, bd=0)
        sbar = ttk.Scrollbar(fr, command=lb.yview)
        lb.config(yscrollcommand=sbar.set)
        lb.pack(side="left", fill="both", expand=True)
        sbar.pack(side="left", fill="y")
        allnotes = list(range(27, 88))
        for k, n in enumerate(allnotes):
            used = "  ●" if self.song.notes.get(n) else ""
            lb.insert("end", "%3d  %s  (%s)%s" % (n, nname(n), GM.get(n, ""), used))
            if n in self.song.rows:
                lb.selection_set(k)

        def ok():
            chosen = {allnotes[k] for k in lb.curselection()}
            rows = [n for n in self.song.rows if n in chosen or n >= 128]
            rows += [n for n in sorted(chosen, reverse=True) if n not in rows]
            if not rows:
                messagebox.showwarning(APP, tr("少なくとも1つ選んでください"), parent=top)
                return
            self.push_undo()
            self.song.rows = rows
            top.destroy()
            self.redraw_all()

        bf = ttk.Frame(top, padding=10)
        bf.pack(fill="x")
        ttk.Button(bf, text="OK", style="Accent.TButton", command=ok).pack(side="right")
        ttk.Button(bf, text=tr("キャンセル"), command=top.destroy).pack(side="right", padx=6)
        top.grab_set()

    def reset_rows(self):
        self.push_undo()
        extra = [n for n in self.song.rows if n not in DEFAULT_ROWS]
        self.song.rows = extra + list(DEFAULT_ROWS)
        self.redraw_all()

    # ------------------------------------------------ ルーラー
    def r_meas(self, e):
        t = self.ruler.canvasx(e.x) / self.ppx
        return self.song.bar_at(t)

    # ------------------------------------------------ 曲の途中で拍子・テンポを変える
    def r_menu(self, e):
        bar = self.r_meas(e)
        s = self.song
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label=tr("%d小節目から拍子を変える…") % (bar + 1), command=lambda: self.meter_dialog(bar))
        m.add_command(label=tr("%d小節目からテンポを変える…") % (bar + 1), command=lambda: self.tempo_dialog(bar))
        has = bar > 0 and (bar in s.meters or bar in s.tempos)
        m.add_command(label=tr("%d小節目の拍子・テンポの変更を消す") % (bar + 1), command=lambda: self.remove_change(bar),
                      state="normal" if has else "disabled")
        m.add_separator()
        m.add_command(label=tr("ここから再生"), command=lambda: self.start_at_bar(bar))
        m.tk_popup(e.x_root, e.y_root)

    def start_at_bar(self, bar):
        self.start_tick = self.song.bar_start(bar)
        self.focus_changed()
        self.draw_ruler()
        self.draw_overlays()

    @staticmethod
    def parse_meter(text):
        """'7/8' / '3/16 3/16 2/16' / '4/4 (3+3+2)' を ([(分子,分母),...], まとまり) に"""
        import re
        text = text.replace("＋", "+").replace("／", "/").replace("（", "(").replace("）", ")")
        grp = []
        mg = re.search(r"\(([\d+\s]+)\)", text)
        if mg:
            grp = [int(x) for x in mg.group(1).replace(" ", "").split("+") if x]
            text = text[:mg.start()] + text[mg.end():]
        mc = re.fullmatch(r"\s*(\d+(?:\s*\+\s*\d+)+)\s*/\s*(\d+)\s*", text)
        if mc:                                   # 3+3+2+2/8 の書き方
            grp = [int(x) for x in mc.group(1).replace(" ", "").split("+")]
            text = "%d/%s" % (sum(grp), mc.group(2))
        seq = [(int(a), int(b)) for a, b in re.findall(r"(\d+)\s*/\s*(\d+)", text)]
        if not seq or any(not (1 <= a <= 32 and b in (1, 2, 4, 8, 16, 32)) for a, b in seq):
            raise ValueError
        return seq, (grp if len(seq) == 1 else [])

    def meter_dialog(self, bar):
        s = self.song
        cur = s.meter_label(s.meter_key(bar))
        txt = simpledialog.askstring(
            APP, tr("%d小節目からの拍子\n\n"
                 "例:  7/8\n"
                 "      3+3+2+2/8   … まとまり付き (10/8 を 3+3+2+2 で数える)\n"
                 "      4/4 (3+3+2)   … 4/4 の中のまとまり\n"
                 "      3/16 3/16 2/16  … この並びを小節ごとにくり返す\n\n"
                 "次に拍子を変える小節まで続きます。") % (bar + 1),
            initialvalue=cur, parent=self.root)
        if txt is None:
            return
        try:
            seq, grp = self.parse_meter(txt)
        except ValueError:
            messagebox.showwarning(APP, tr("拍子は 7/8 や 3/16 3/16 2/16 のように入力してください"))
            return
        if grp:
            L = PPQ * 4 * seq[0][0] // seq[0][1]
            if L % sum(grp) or L // sum(grp) not in Song.UNITS:
                messagebox.showwarning(APP, tr("%d/%d は %s では割り切れません") % (seq[0][0], seq[0][1], "+".join(map(str, grp))))
                return
        self.stop()
        self.push_undo()
        s.set_meter_at(bar, seq, grp)
        self.meas_var.set(str(s.measures))
        self.start_tick = s.bar_start(s.bar_at(self.start_tick))
        self.sel = None
        self.redraw_all()
        self.focus_changed()
        self.status(tr("%d小節目から %s") % (bar + 1, s.meter_label(bar)))

    def tempo_dialog(self, bar):
        s = self.song
        v = simpledialog.askfloat(APP, tr("%d小節目からのテンポ (BPM)") % (bar + 1), initialvalue=s.tempo_at_bar(bar),
                                  minvalue=20, maxvalue=400, parent=self.root)
        if v is None:
            return
        self.push_undo()
        s.set_tempo_at(bar, round(v, 2))
        self.redraw_all()
        self.focus_changed()
        self.status(tr("%d小節目からテンポ %g") % (bar + 1, v))

    def remove_change(self, bar):
        self.push_undo()
        self.song.remove_changes_at(bar)
        self.redraw_all()
        self.focus_changed()
        self.status(tr("%d小節目の変更を消しました") % (bar + 1))

    def r_press(self, e):
        m = self.r_meas(e)
        if e.state & 0x1 and self.sel:
            a = self.sel[0]
            self.sel = (a, m + 1) if m >= a else (m, self.sel[1])
            self.r_anchor, self.r_moved = None, True
            self.draw_ruler()
            self.draw_overlays()
            return
        self.r_anchor, self.r_moved = m, False

    def r_drag(self, e):
        if self.r_anchor is None:
            return
        m = self.r_meas(e)
        if m != self.r_anchor or self.r_moved:
            self.r_moved = True
            self.sel = (min(m, self.r_anchor), max(m, self.r_anchor) + 1)
            self.draw_ruler()
            self.draw_overlays()

    def r_release(self, e):
        if self.r_anchor is not None and not self.r_moved:
            self.start_tick = self.song.bar_start(self.r_anchor)
            self.focus_changed()
            self.sel = None
            self.draw_ruler()
            self.draw_overlays()
            if self.is_playing():
                self.stop()
                self.play()
        elif self.sel:
            self.status(tr("%d〜%d小節を選択中 (ループ範囲)") % (self.sel[0] + 1, self.sel[1]))
        self.r_anchor = None

    # ------------------------------------------------ ベロシティレーン
    def l_vel(self, y):
        top, bot = 8, self.LH - 6
        return int(clamp(round((bot - y) / (bot - top) * 127), 1, 127))

    def l_press(self, e):
        if self.song.notes.get(self.sel_row):
            self.push_undo()
        x, y = self.lane.canvasx(e.x), e.y
        self.l_last = (x, y)
        self.l_apply(x, y, x, y)

    def l_drag(self, e):
        x, y = self.lane.canvasx(e.x), e.y
        self.l_apply(self.l_last[0], self.l_last[1], x, y)
        self.l_last = (x, y)

    def l_apply(self, x0, y0, x1, y1):
        d = self.song.notes.get(self.sel_row, {})
        if not d:
            return
        ppx, st = self.ppx, self.step()
        lo, hi = min(x0, x1), max(x0, x1)
        changed = False
        for t in list(d):
            nx0, nx1 = t * ppx, max(t * ppx + 4, (t + st) * ppx)
            if nx1 < lo or nx0 > hi:
                continue
            cx = clamp(t * ppx, lo, hi)
            y = y0 if x1 == x0 else y0 + (y1 - y0) * (cx - x0) / (x1 - x0)
            v = self.l_vel(y)
            if d[t] != v:
                d[t] = v
                self.draw_note(self.sel_row, t)
                changed = True
                self.status(tr("ベロシティ %d") % v)
        if changed:
            self.draw_lane()

    # ------------------------------------------------ 編集
    def sel_ticks(self):
        return self.song.bar_start(self.sel[0]), self.song.bar_start(self.sel[1])

    def need_sel(self):
        if not self.sel:
            self.status(tr("先に上のルーラー(小節番号)をドラッグして小節範囲を選んでください"))
            return False
        return True

    def select_all(self):
        self.sel = (0, self.song.measures)
        self.draw_ruler()
        self.draw_overlays()

    def clear_selection(self):
        self.sel = None
        self.draw_ruler()
        self.draw_overlays()

    def copy_sel(self):
        if not self.need_sel():
            return
        a, b = self.sel_ticks()
        items = [(n, t - a, v) for n, d in self.song.notes.items() for t, v in d.items() if a <= t < b]
        self.clip = (b - a, items)
        self.status(tr("%d小節分をコピーしました (%d音)") % (self.sel[1] - self.sel[0], len(items)))

    def cut_sel(self):
        if not self.need_sel():
            return
        self.copy_sel()
        self.push_undo()
        self.song.clear_range(*self.sel_ticks())
        self.redraw_all()

    def clear_sel(self):
        if not self.need_sel():
            return
        self.push_undo()
        self.song.clear_range(*self.sel_ticks())
        self.redraw_all()

    def extend_to(self, tick):
        """tick まで入るように小節を足す (足した小節は最後の小節の拍子)"""
        s = self.song
        while s.total() < tick and s.measures < 999:
            s.measures = s.measures + 1
        self.meas_var.set(str(s.measures))

    def paste(self, dest=None):
        if not self.clip:
            self.status(tr("クリップボードが空です"))
            return
        s = self.song
        if dest is None:
            dest = s.bar_start(self.sel[0]) if self.sel else s.bar_start(s.bar_at(self.start_tick))
        length, items = self.clip
        self.push_undo()
        self.extend_to(dest + length)
        s.clear_range(dest, dest + length)
        for n, t, v in items:
            s.put(n, dest + t, v)
        a = s.bar_at(dest)
        b = s.bar_at(dest + length - 1) + 1
        self.sel = (a, b)
        self.redraw_all()
        self.status(tr("%d小節目に貼り付けました") % (a + 1))

    def duplicate(self):
        if not self.need_sel():
            return
        self.copy_sel()
        self.paste(self.sel_ticks()[1])

    def insert_measures(self):
        s = self.song
        at = self.sel[0] if self.sel else s.bar_at(self.start_tick)
        k = simpledialog.askinteger(APP, tr("%d小節目の前に挿入する小節数") % (at + 1), initialvalue=1,
                                    minvalue=1, maxvalue=256, parent=self.root)
        if not k:
            return
        self.push_undo()
        s.insert_bars(at, k)
        self.meas_var.set(str(s.measures))
        self.sel = (at, at + k)
        self.redraw_all()

    def delete_measures(self):
        if not self.need_sel():
            return
        s = self.song
        k = self.sel[1] - self.sel[0]
        if k >= s.measures:
            self.status(tr("全小節は削除できません"))
            return
        self.push_undo()
        s.delete_bars(self.sel[0], self.sel[1])
        self.meas_var.set(str(s.measures))
        self.sel = None
        self.start_tick = min(self.start_tick, s.bar_start(s.measures - 1))
        self.focus_changed()
        self.redraw_all()

    # ------------------------------------------------ ヒューマナイズ (ベロシティ)
    HUM_DEF = {"hh": (10, 12), "ride": (8, 10), "crash": (4, 0), "snare": (6, 0), "kick": (4, 0),
               "tom": (6, 0), "perc": (8, 0)}

    def hum_kind(self, n):
        g = n if n < 128 else self.song.out_note(n)
        if g in (42, 44, 46):
            return "hh"
        if g in (51, 53, 59):
            return "ride"
        if g in (49, 52, 55, 57):
            return "crash"
        if g in (37, 38, 39, 40):
            return "snare"
        if g in (35, 36):
            return "kick"
        if g in (41, 43, 45, 47, 48, 50):
            return "tom"
        return "perc"

    def hum_targets(self):
        """(説明, {行: [tick,...]})  選んだノート → 選択範囲 → 曲全体"""
        s = self.song
        tg = {}
        if self.selnotes:
            for n, t in self.selnotes:
                tg.setdefault(n, []).append(t)
            return tr("選んだ %d 音") % len(self.selnotes), tg
        a, b = self.sel_ticks() if self.sel else (0, s.total())
        for n in s.rows:
            ts = [t for t in s.notes.get(n, {}) if a <= t < b]
            if ts:
                tg[n] = ts
        if self.sel:
            return tr("選択範囲 (%d〜%d小節)") % (s.bar_at(a) + 1, s.bar_at(max(a, b - 1)) + 1), tg
        return tr("曲全体"), tg

    def is_beat_head(self, t):
        s = self.song
        bar = s.bar_at(t)
        return (t - s.bar_start(bar)) in s.beat_ticks(bar)

    def humanize(self):
        s = self.song
        label, tg = self.hum_targets()
        if not tg:
            self.status(tr("ヒューマナイズ: 対象のノートがありません"))
            return
        orig = {n: {t: s.notes[n][t] for t in ts} for n, ts in tg.items()}
        self.push_undo()
        saved = self.cfg.get("humanize", {})
        seed = [random.randrange(1 << 30)]
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("ヒューマナイズ (ベロシティ)"))
        top.transient(self.root)
        fr = ttk.Frame(top, padding=14)
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text=tr("対象: %s") % label, font=FONTB).grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(fr, text=tr("ばらつき = 強さを ± どのくらい揺らすか / 拍の頭の強調 = まとまりの頭を強く、それ以外を弱く"),
                  style="Dim.TLabel").grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 10))
        for c, h in enumerate((tr("音色"), tr("ばらつき ±"), tr("拍の頭の強調"), "")):
            ttk.Label(fr, text=h, style="Dim.TLabel").grid(row=2, column=c, sticky="w", padx=(0, 12))
        rows = {}
        pending = [None]

        def apply_now():
            pending[0] = None
            rnd = random.Random(seed[0])
            for n, ts in tg.items():
                on, va, ac = rows[n]
                try:
                    amt, acc = int(va.get()), int(ac.get())
                except (ValueError, tk.TclError):
                    continue
                d = s.notes[n]
                for t in sorted(ts):
                    v = orig[n][t]
                    j = rnd.gauss(0, amt / 2.0)             # 人の手の揺れに近い (中心付近が多い)
                    if on.get():
                        v += max(-amt, min(amt, j))
                        if acc:
                            v += acc / 2.0 if self.is_beat_head(t) else -acc / 2.0
                    d[t] = int(clamp(round(v), 1, 127))
            s.rev += 1
            self.redraw_all()

        def later(*_):
            if pending[0] is None:
                pending[0] = self.root.after(60, apply_now)

        for i, n in enumerate(sorted(tg, key=lambda x: s.rows.index(x) if x in s.rows else 999)):
            k = self.hum_kind(n)
            dv = saved.get(str(n), self.HUM_DEF[k])
            on = tk.BooleanVar(value=True)
            va, ac = tk.StringVar(value=str(dv[0])), tk.StringVar(value=str(dv[1]))
            rows[n] = (on, va, ac)
            r = i + 3
            ttk.Checkbutton(fr, text=tr("%s (%d音)") % (s.row_name(n), len(tg[n])), variable=on,
                            command=later).grid(row=r, column=0, sticky="w", padx=(0, 12), pady=1)
            for c, var, hi in ((1, va, 40), (2, ac, 40)):
                sp = ttk.Spinbox(fr, from_=0, to=hi, textvariable=var, width=4, font=FONT, command=later)
                sp.grid(row=r, column=c, sticky="w", padx=(0, 12))
                sp.bind("<KeyRelease>", later)
            ttk.Button(fr, text=tr("試聴"), width=4, command=lambda n=n: self.monitor(n, 100)).grid(row=r, column=3)

        bf = ttk.Frame(top, padding=(14, 0, 14, 14))
        bf.pack(fill="x")

        def reroll():
            seed[0] = random.randrange(1 << 30)
            apply_now()

        def finish(ok):
            if pending[0] is not None:
                self.root.after_cancel(pending[0])
                apply_now()
            if ok:
                self.cfg["humanize"] = dict(saved, **{str(n): [int(v[1].get() or 0), int(v[2].get() or 0)]
                                                     for n, v in rows.items()
                                                     if v[1].get().isdigit() and v[2].get().isdigit()})
                save_config(self.cfg)
                self.set_dirty()
                self.status(tr("ヒューマナイズしました (%s)。元に戻すは %sZ") % (label, MODL))
            else:
                for n, d in orig.items():
                    s.notes[n].update(d)
                s.rev += 1
                if self.undo_stack:
                    self.undo_stack.pop()
                self.redraw_all()
            top.destroy()

        ttk.Button(bf, text=tr("振り直す"), command=reroll).pack(side="left")
        ttk.Button(bf, text=tr("▶ 再生 / 停止"), command=self.toggle_play).pack(side="left", padx=6)
        ttk.Button(bf, text="OK", style="Accent.TButton", command=lambda: finish(True)).pack(side="right")
        ttk.Button(bf, text=tr("キャンセル"), command=lambda: finish(False)).pack(side="right", padx=6)
        top.protocol("WM_DELETE_WINDOW", lambda: finish(False))
        apply_now()
        top.grab_set()

    def humanize_row(self, n):
        keep = self.selnotes
        a, b = self.sel_ticks() if self.sel else (0, self.song.total())
        self.selnotes = {(n, t) for t in self.song.notes.get(n, {}) if a <= t < b}
        if not self.selnotes:
            self.selnotes = keep
            self.status(tr("この行にはノートがありません"))
            return
        try:
            self.humanize()
        finally:
            self.selnotes = keep

    def scale_vel(self):
        if self.selnotes:
            amt = simpledialog.askinteger(APP, tr("選んだ %d音のベロシティに足す値 (マイナス可)") % len(self.selnotes),
                                          initialvalue=-10, minvalue=-126, maxvalue=126, parent=self.root)
            if amt is None:
                return
            self.push_undo()
            for n, t in self.selnotes:
                d = self.song.notes[n]
                d[t] = clamp(d[t] + amt, 1, 127)
            self.redraw_all()
            return
        amt = simpledialog.askinteger(APP, tr("表示中の行「%s」のベロシティに足す値 (マイナス可)\n(選択範囲、なければ全体)")
                                      % self.song.row_name(self.sel_row), initialvalue=-10, minvalue=-126, maxvalue=126,
                                      parent=self.root)
        if amt is None:
            return
        self.push_undo()
        a, b = self.sel_ticks() if self.sel else (0, self.song.total())
        d = self.song.notes.get(self.sel_row, {})
        for t in d:
            if a <= t < b:
                d[t] = clamp(d[t] + amt, 1, 127)
        self.redraw_all()

    # ------------------------------------------------ 曲の設定
    def on_tempo(self):
        try:
            v = clamp(float(self.tempo_var.get()), 20, 400)
        except ValueError:
            v = self.song.tempo
        if v != self.song.tempo:
            self.song.tempo = v
            self.set_dirty()
        self.tempo_var.set("%g" % v)

    def on_ts(self):
        try:
            num = int(clamp(int(self.num_var.get()), 1, 32))
            den = int(self.den_var.get())
        except ValueError:
            num, den = self.song.num, self.song.den
        self.num_var.set(str(num))
        s = self.song
        if (num, den) != (s.num, s.den) or s.is_cycle():
            self.stop()
            self.push_undo()
            was_cycle = s.is_cycle()
            s.set_meter(num, den)               # カーソルのある区間の拍子 (まとまりは入れ直し)
            self.group_var.set("")
            self.start_tick = s.bar_start(s.bar_at(self.start_tick))
            self.sel = None
            self.redraw_all()
            self.focus_changed()
            if was_cycle:
                self.status(tr("拍子の並びを %d/%d だけにしました") % (num, den))

    def parse_grouping(self, text):
        text = text.replace("＋", "+").replace(" ", "").replace(",", "+")
        if not text:
            return []
        g = [int(x) for x in text.split("+") if x]
        if not g or min(g) < 1:
            raise ValueError
        return g

    def on_grouping(self):
        s = self.song
        try:
            g = self.parse_grouping(self.group_var.get())
        except ValueError:
            self.status(tr("まとまりは 3+3+2 のように数字を + でつないで入力してください"))
            self.group_var.set("+".join(map(str, s.grouping)))
            return
        if g and not s.group_unit(g) and not s.is_cycle():
            # 今の拍子に入りきらない: 合計に合わせて拍子を変える (3+3+2+2 → 10/8。分母16なら 16分の単位)
            n = sum(g)
            num, den = (n, 16) if s.den == 16 else (n, 8)
            if num > 32:
                self.status(tr("まとまりが大きすぎます (合計32まで)"))
                self.group_var.set("+".join(map(str, s.grouping)))
                return
            self.stop()
            self.push_undo()
            s.set_meter(num, den)
            s.grouping = g
            self.start_tick = s.bar_start(s.bar_at(self.start_tick))
            self.sel = None
            self.redraw_all()
            self.focus_changed()
            self.status(tr("拍子を %s/%d にしました (%d分音符のまとまり)。16分のまとまりにしたいときは分母を16に")
                        % ("+".join(map(str, g)), den, den))
            return
        if s.is_cycle():
            self.status(tr("拍子の並び (3/16 3/16 2/16 など) の区間には、まとまりは設定できません"))
            self.group_var.set("")
            return
        if g != s.grouping:
            self.push_undo()
            s.grouping = g
            self.redraw_all()
        if g:
            if True:
                u = s.group_unit(g)
                unit = {PPQ * 2: tr("2分"), PPQ: tr("4分"), PPQ // 2: tr("8分"), PPQ // 4: tr("16分"), PPQ // 8: tr("32分")}[u]
                self.status(tr("拍のまとまり: %s (%s音符単位)。グリッドの拍の線がこの区切りになります")
                            % ("+".join(map(str, g)), unit))

    def on_measures(self):
        try:
            v = int(clamp(int(self.meas_var.get()), 1, 999))
        except ValueError:
            v = self.song.measures
        self.meas_var.set(str(v))
        if v != self.song.measures:
            self.push_undo()
            self.song.measures = v
            if self.sel:
                self.sel = None if self.sel[0] >= v else (self.sel[0], min(self.sel[1], v))
            self.start_tick = min(self.start_tick, self.song.bar_start(v - 1))
            self.focus_changed()
            self.redraw_all()

    def on_grid(self):
        self.res = dict(GRIDS)[self.grid_var.get()]
        self.redraw_all()

    def on_swing(self):
        v = int(round(self.swing_var.get()))
        self.swing_lbl.config(text="%d%%" % v)
        u = 8 if self.swu_var.get() == tr("8分") else 16
        if (v, u) != (self.song.swing, self.song.swing_unit):
            self.song.swing, self.song.swing_unit = v, u
            self.song.rev += 1
            self.set_dirty()

    def on_kit(self):
        lbl = self.kit_var.get()
        for nm, pg in KITS:
            if lbl.startswith(nm + " "):
                self.song.kit = pg
        if self.out[0] == "midi":
            self.midi.send(0xC0 | CH, self.song.kit)
        self.update_out_label()
        self.set_dirty()

    # ------------------------------------------------ 再生
    def is_playing(self):
        if self.player is not None and self.player.is_alive():
            return True
        return self.playing_audio and self.engine is not None and self.engine.seq is not None

    def toggle_play(self):
        if self.is_playing():
            self.stop_here()
        else:
            self.play()

    def stop_here(self):
        """止めた位置にカーソルを残す (次の再生はそこから。頭に戻すのは Enter / Home)"""
        t = self.current_tick() if self.is_playing() else None
        self.stop()
        if t is None:
            return
        s = self.song
        st = self.step()
        bs = s.bar_start(s.bar_at(int(t)))
        self.start_tick = int(clamp(bs + int((t - bs) // st) * st, 0, max(0, s.total() - 1)))
        self.focus_changed()
        self.draw_overlays()
        self.draw_ruler()

    def play(self):
        if self.out[0] == "none":
            self.status(tr("音源がありません。「ヘルプ → 音源の準備」を見てください"))
            return
        if self.exporting:
            return
        s = self.song
        if self.loop.get() and self.sel:
            a, b = self.sel_ticks()
        else:
            a, b = 0, s.total()
        start = self.start_tick if a <= self.start_tick < b else a
        if self.out[0] in ("synth", "vst"):
            self.engine.seq = Sequencer(s, self.engine.sr, start, a, b, self.loop.get(), self.out[0] == "vst")
            self.playing_audio = True
        else:
            self.player = MidiPlayer(s, self.midi, start, a, b, self.loop.get())
            self.player.start()
        self.play_start = start
        self.set_play_icon(True)
        if self._poll_id:
            self.root.after_cancel(self._poll_id)
        self.poll()

    def stop(self):
        self.end_rec()
        if self.player:
            self.player.stop()
            self.player.join(timeout=1)
            self.player = None
        if self.engine and self.engine.seq is not None:
            seq = self.engine.seq
            self.engine.seq = None
            for _, n in seq.offs:            # 鳴りっぱなし防止
                if self.out[0] == "vst":
                    self.engine.q.append((n, 0))
        self.playing_audio = False

    def current_tick(self):
        if self.player:
            return self.player.current_tick()
        seq = self.engine.seq if self.engine else None
        if seq is None:
            return None
        lat = self.engine.latency()
        t = seq.cur - lat * self.song.tempo_at(int(seq.cur)) * PPQ / 60.0
        if seq.abs / float(self.engine.sr) <= lat * 2 + 0.05:
            return max(t, float(self.play_start))
        if t < seq.a and seq.loop:
            t += min(seq.b, self.song.total()) - seq.a
        return max(0.0, t)

    def poll(self):
        if self.engine and self.engine.error:
            self.status(tr("オーディオエラー: %s") % self.engine.error)
            self.engine.error = None
        if self.is_playing():
            t = self.current_tick()
            if t is not None:
                self.draw_playhead(t)
            self._poll_id = self.root.after(25, self.poll)
        else:
            self._poll_id = None
            self.end_rec()
            self.player = None
            self.playing_audio = False
            self.set_play_icon(False)
            for c in (self.grid, self.ruler, self.lane):
                c.delete("ph")

    def to_start(self):
        was = self.is_playing()
        self.stop()
        self.start_tick = self.song.bar_start(self.sel[0]) if self.sel else 0
        self.focus_changed()
        self.draw_overlays()
        self.draw_ruler()
        self.xview("moveto", self.start_tick * self.ppx / self.dims()[0])
        if was:
            self.play()

    # ------------------------------------------------ ファイル
    def confirm_discard(self):
        if not self.dirty:
            return True
        r = messagebox.askyesnocancel(APP, tr("変更を保存しますか?"))
        if r is None:
            return False
        return self.save() if r else True

    def load_song(self, song, path):
        self.stop()
        self.song, self.path = song, path
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.sel, self.start_tick, self.dirty = None, 0, False
        song.focus_bar = 0
        self.sel_row = 38 if 38 in song.rows else song.rows[0]
        self.sync_vars()
        if self.out[0] == "midi":
            self.midi.send(0xC0 | CH, song.kit)
        if song.vst and song.vst.get("path") and pedalboard() and os.path.exists(song.vst["path"]):
            if self.load_vst(song.vst["path"], quiet=True, state=song.vst.get("state")):
                self.status(tr("プロジェクトの VST を読み込みました: %s") % self.vst_name)
            else:
                self.status(tr("プロジェクトの VST を読み込めませんでした: %s") % song.vst["path"])
        self.redraw_all()
        self.xview("moveto", 0)
        self.yview("moveto", 0)
        self.update_title()
        self.update_out_label()

    def new(self):
        if self.confirm_discard():
            s = Song()
            if self.song.outmap or self.song.names:       # ドラムマップは引き継ぐ
                s.apply_map_json(self.song.map_json())
                s.rows = [n for n in s.rows if n < 128 or n in self.song.names or n in self.song.outmap]
            self.load_song(s, None)

    def open_file(self):
        if not self.confirm_discard():
            return
        p = filedialog.askopenfilename(filetypes=[(tr("Tsucchi プロジェクト"), "*.dseq"),
                                                  (tr("MIDIファイル"), "*.mid *.midi"), (tr("すべて"), "*.*")])
        if not p:
            return
        if p.lower().endswith((".mid", ".midi")):
            self.import_mid(p, ask=False)
            return
        try:
            with open(p, encoding="utf-8") as f:
                self.load_song(Song.from_json(json.load(f)), p)
            self.status(tr("開きました: ") + p)
        except Exception as ex:
            messagebox.showerror(APP, tr("開けませんでした:\n%s") % ex)

    def save(self):
        if not self.path:
            return self.save_as()
        s = self.song
        if self.out[0] == "vst" and self.vst:
            s.vst = {"path": self.vst_path}
            st = self.vst.get_state()
            if st:
                s.vst["state"] = st
            elif self.vst.editor_open:
                self.status(tr("エディタを開いている間は音色の設定を保存できません (閉じてから保存してください)"))
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(s.to_json(), f, ensure_ascii=False)
        except Exception as ex:
            messagebox.showerror(APP, tr("保存できませんでした:\n%s") % ex)
            return False
        self.dirty = False
        self.update_title()
        self.status(tr("保存しました: ") + self.path)
        return True

    def save_as(self):
        p = filedialog.asksaveasfilename(defaultextension=".dseq", filetypes=[(tr("Tsucchi プロジェクト"), "*.dseq")])
        if not p:
            return False
        self.path = p
        return self.save()

    def base_name(self):
        return os.path.splitext(os.path.basename(self.path))[0] if self.path else "drums"

    def export_mid(self):
        base = self.base_name()
        p = filedialog.asksaveasfilename(defaultextension=".mid", initialfile=base + ".mid",
                                         filetypes=[(tr("MIDIファイル"), "*.mid")])
        if not p:
            return
        try:
            with open(p, "wb") as f:
                f.write(build_smf(self.song, self.swing_export.get(), base, self.map_export.get()))
            self.status(tr("MIDIファイルを書き出しました: ") + p)
        except Exception as ex:
            messagebox.showerror(APP, tr("書き出せませんでした:\n%s") % ex)

    def export_wav(self):
        if np is None:
            messagebox.showinfo(APP, tr("WAV書き出しには numpy が必要です。\n\npip install numpy"))
            return
        if self.exporting:
            return
        p = filedialog.asksaveasfilename(defaultextension=".wav", initialfile=self.base_name() + ".wav",
                                         filetypes=[(tr("WAVファイル"), "*.wav")])
        if not p:
            return
        self.stop()
        sr = self.engine.sr if self.engine else 48000
        use_vst = self.out[0] == "vst" and self.vst is not None
        if use_vst:
            self.engine.paused = True
            vp = self.vst
            vp.sync()
            vp.reset()

            class _Offline:
                def render(self, ev, n):
                    return vp.render(ev, n, wait=10.0)

                def reset(self):
                    vp.reset()
            instr = _Offline()
        else:
            instr = SynthKit(sr)
            if self.out[0] == "midi":
                self.status(tr("MIDI出力中のため、内蔵ドラム音源で書き出します"))
        self.exporting = True
        self.export_prog = 0.0
        self.export_err = None
        song = self.song

        def work():
            try:
                seq = Sequencer(song, sr, 0, 0, song.total(), False, use_vst)
                chunks, blk = [], 1024
                while not seq.finished():
                    chunks.append(instr.render(seq.advance(blk), blk))
                    self.export_prog = seq.cur / max(1, song.total())
                for _ in range(int(2.5 * sr / blk)):          # 余韻
                    chunks.append(instr.render([], blk))
                a = np.concatenate(chunks) * 0.8
                pk = np.max(np.abs(a))
                if pk > 0.99:
                    a *= 0.99 / pk
                pcm = (a * 32767).astype("<i2")
                with wave.open(p, "wb") as w:
                    w.setnchannels(2)
                    w.setsampwidth(2)
                    w.setframerate(sr)
                    w.writeframes(pcm.tobytes())
            except Exception as ex:
                self.export_err = ex
            finally:
                if use_vst:
                    instr.reset()
                self.exporting = False

        threading.Thread(target=work, daemon=True).start()

        def watch():
            if self.exporting:
                self.status(tr("WAV書き出し中… %d%%") % int(self.export_prog * 100))
                self.root.after(150, watch)
            else:
                if use_vst and self.engine and self.out[0] == "vst":
                    self.engine.paused = False
                if self.export_err:
                    messagebox.showerror(APP, tr("書き出せませんでした:\n%s") % self.export_err)
                else:
                    self.status(tr("WAVを書き出しました: ") + p)
        watch()

    def import_mid(self, p=None, ask=True):
        if ask and not self.confirm_discard():
            return
        if not p:
            p = filedialog.askopenfilename(filetypes=[(tr("MIDIファイル"), "*.mid *.midi"), (tr("すべて"), "*.*")])
        if not p:
            return
        try:
            with open(p, "rb") as f:
                ppq, tempo, ts, notes = parse_smf(f.read())
        except Exception as ex:
            messagebox.showerror(APP, tr("読み込めませんでした:\n%s") % ex)
            return
        use = [x for x in notes if x[1] == CH]
        if not use:
            if notes and messagebox.askyesno(APP, tr("チャンネル10にノートがありません。\n全チャンネルのノートをドラムとして読み込みますか?")):
                use = notes
            else:
                return
        s = Song()
        cur = self.song
        if cur.outmap or cur.names:       # 今のドラムマップを引き継ぎ、送り先の番号から行に戻す
            s.apply_map_json(cur.map_json())
        back = {}
        for r in s.rows:
            back.setdefault(s.out_note(r), r)
        if tempo:
            s.tempo = round(tempo, 2)
        if ts and ts[1] in DENS and 1 <= ts[0] <= 16:
            s.set_meter(*ts)
        for t, ch, n, v in use:
            n = back.get(n, n)
            tt = int(round(t * PPQ / ppq))
            if s.notes.get(n, {}).get(tt, 0) < v:
                s.put(n, tt, v)
        last = max(t for d in s.notes.values() for t in d)
        tempos_ev, sigs_ev = getattr(parse_smf, "last_maps", ([], []))
        sc = PPQ / float(ppq)
        sigs_ev = [(int(round(t * sc)), a, b) for t, a, b in sigs_ev if b in (2, 4, 8, 16, 32) and 1 <= a <= 32]
        cur, tick, bar, i = (s.num, s.den), 0, 0, 0
        s.meters = {0: {"seq": [cur], "grouping": []}}
        while tick <= last or bar == 0:                     # 拍子の変化を小節に置き換える
            while i < len(sigs_ev) and sigs_ev[i][0] <= tick:
                if (sigs_ev[i][1], sigs_ev[i][2]) != cur:
                    cur = (sigs_ev[i][1], sigs_ev[i][2])
                    s.meters[bar] = {"seq": [cur], "grouping": []}
                i += 1
            tick += PPQ * 4 * cur[0] // cur[1]
            bar += 1
            if bar >= 999:
                break
        s.measures = bar
        for t, bpm in tempos_ev:                            # テンポの変化 (小節の頭に寄せる)
            b = s.bar_at(int(round(t * sc)))
            if b not in s.tempos or b == 0 and t == 0:
                s.tempos[b] = round(bpm, 2)
        s.touch_meter()
        s.rows = sorted([n for n in s.notes if n not in s.rows], reverse=True) + s.rows
        self.load_song(s, None)
        self.dirty = True
        self.update_title()
        self.status(tr("読み込みました: %s (%d音)") % (os.path.basename(p), len(use)))

    def show_help(self):
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("操作方法"))
        top.transient(self.root)
        t = tk.Text(top, width=80, height=36, wrap="word", font=FONT, padx=16, pady=12,
                    bg=C_PANEL, fg=C_TEXT, highlightthickness=0, bd=0)
        t.insert("1.0", HELP)
        t.config(state="disabled")
        t.pack(fill="both", expand=True)

    def set_pref(self, key, val):
        """テーマ / 言語。画面を作り直す必要があるので再起動して切り替える"""
        if self.cfg.get(key) == val or (key == "theme" and val == THEME and key not in self.cfg) \
                or (key == "lang" and val == LANG and key not in self.cfg):
            return
        self.cfg[key] = val
        save_config(self.cfg)
        if messagebox.askyesno(APP, tr("切り替えるには Tsucchi を再起動します。今すぐ再起動しますか?\n"
                                    "(あとで起動し直しても切り替わります)\n\n"
                                    "Restart Tsucchi now to apply?")):
            self.restart()

    def restart(self):
        if not self.confirm_discard():
            return
        args = [sys.executable] + ([] if getattr(sys, "frozen", False) else [os.path.abspath(sys.argv[0])])
        if self.path and os.path.exists(self.path) and not self.dirty:
            args.append(self.path)
        self.dirty = False
        self.quit()
        try:
            os.execv(sys.executable, args)
        except Exception as e:
            print("restart failed:", e)

    def quit(self):
        if not self.confirm_discard():
            return
        self.stop()
        self.midi.close()
        self.midi_in.close()
        if self.engine:
            self.engine.close()
        self.unload_vst()
        self.root.destroy()


def main():
    root = tk.Tk()
    app = App(root)
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        p = sys.argv[1]
        if p.lower().endswith((".mid", ".midi")):
            app.import_mid(p, ask=False)
        else:
            with open(p, encoding="utf-8") as f:
                app.load_song(Song.from_json(json.load(f)), p)
    app.grid.focus_set()
    root.mainloop()


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()      # VST用の別プロセス (アプリ化したとき必要)
    main()
