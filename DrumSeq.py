#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tsucchi — Simple Drum Seq
ドラムトラック専用 MIDI シーケンサー (Windows / macOS / Linux)

  起動:  python3 DrumSeq.py   (Python 3.8 以降)

  音の出し方 (メニュー「再生 → 音源」またはツールバーの「音源」)
    * 内蔵ドラム音源 …… pip install numpy sounddevice
    * MIDI出力
        - Windows: 追加インストール不要 (Microsoft GS Wavetable Synth / loopMIDI など)
        - macOS: 追加インストール不要 (仮想ポート「Tsucchi」を GarageBand / Logic / DAW で受け取れます)
        - Linux: pip install python-rtmidi (仮想ポートを FluidSynth / DAW で受け取れます)
  どれも入っていなくても、打ち込み・保存・MIDI書き出しはできます。
  Linux で tkinter が無い場合は  sudo apt install python3-tk  などで入れてください。
"""
import sys, os, json, time, threading, heapq, random, copy, struct, base64, bisect, wave, math, re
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
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
try:                       # DAW へのドラッグ&ドロップ (tkdnd)。無くても動く
    from tkinterdnd2 import TkinterDnD as _TkDnD
except Exception:
    _TkDnD = None

APP = "Tsucchi"
APP_SUB = "Simple Drum Seq"
APP_VERSION = "1.4.0"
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
    'ライセンス情報': 'Licenses',
    '(同梱ライブラリのライセンス一覧は、配布用のビルドに含まれます)': '(The list of bundled library licenses is included in release builds)',
    'クリックで選択・試聴 / 右クリックで部位を追加': 'Click to select and listen / right-click to add a part',
    '＋ 叩き方を追加…': '+ Add articulation…',
    'ここに部位を追加': 'Add a part here',
    '「%s」に叩き方を追加…': 'Add an articulation to "%s"…',
    '「%s」を削除': 'Delete "%s"',
    '部位の名前': 'Part name',
    'この部位で鳴らすノート番号 (0〜127)\nメイン画面にこの番号の行が加わります': 'Note number this part plays (0–127)\nA row for it is added to the main screen',
    '「%s」を削除しますか?\n(割り当てた音の設定も消えます。打ち込んだノートは残ります)': 'Delete "%s"?\n(Its sound settings are removed. Notes you entered stay)',
    'メイン画面': 'Main window',
    'ウィンドウ': 'Window',
    'タム': 'Tom',
    'シンバル': 'Cymbal',
    'マイキット': 'My Kit',
    'WAV ファイルではありません': 'Not a WAV file',
    'ドラムキット (サンプラー)': 'Drum kit (sampler)',
    '内蔵音源': 'Built-in sound',
    '音量': 'Vol',
    'パン': 'Pan',
    '音程': 'Pitch',
    '追加する音のノート番号 (0〜127)\n例: 2つ目のスネアなら 40、カウベルなら 56': 'Note number of the sound to add (0–127)\ne.g. 40 for a second snare, 56 for a cowbell',
    'ドラムキット (サンプラー): 部位ごとに WAV を割り当てる': 'Drum kit (sampler): assign WAV files to each part',
    '保存': 'Save',
    '読み込めません: ': 'Cannot load: ',
    'サンプルを選択': 'Choose a sample',
    'この割り当てを消しますか?': 'Remove this slot?',
    '今のキットの割り当てを消して、新しいキットにしますか?': 'Clear the current kit and start a new one?',
    'キットを開く': 'Open kit',
    'キット…': 'Kit…',
    'ドラムキット (サンプラー)…': 'Drum kit (sampler)…',
    'キットの音は「内蔵ドラム音源」を選んでいるときに鳴ります': 'Kit sounds play when "Built-in drum synth" is the source',
    'キットを保存しました: ': 'Kit saved: ',
    'キット「%s」を読み込みました': 'Kit "%s" loaded',
    'ノート %d はもう「%s」で使っています': 'Note %d is already used by "%s"',
    '見つからないサンプルがあります (内蔵音源で鳴らします):\n': 'Some samples were not found (the built-in sound is used):\n',
    'キット: ': 'Kit: ',
    'パーカッション・その他…': 'Percussion and more…',
    '部位をクリックで選択・試聴': 'Click a part to select and listen',
    '＋ 割り当てを追加…': '+ Add slot…',
    '読み込み…': 'Load…',
    'WAV ファイル': 'WAV file',
    'Tsucchi キット': 'Tsucchi kit',
    '今は MIDI 出力です': 'MIDI output is selected',
    '内蔵ドラム音源に切り替える': 'Switch to built-in drum synth',
    '外す': 'Clear',
    'この形式の WAV には対応していません (%d bit)': 'This WAV format is not supported (%d bit)',
    'チャイナ': 'China',
    'クラッシュ1': 'Crash 1',
    'スプラッシュ': 'Splash',
    'クラッシュ2': 'Crash 2',
    'ライド': 'Ride',
    'ハイハット': 'Hi-hat',
    'タム1': 'Tom 1',
    'タム2': 'Tom 2',
    'タム3': 'Tom 3',
    'フロアタム1': 'Floor tom 1',
    'フロアタム2': 'Floor tom 2',
    'スネア': 'Snare',
    'キック': 'Kick',
    'パーカッション': 'Percussion',
    'クラッシュ': 'Crash',
    'ボウ': 'Bow',
    'ベル': 'Bell',
    'エッジ': 'Edge',
    'クローズ': 'Closed',
    'ペダル': 'Pedal',
    'オープン': 'Open',
    'ハイタム': 'High tom',
    'ミッドタム高': 'Hi-mid tom',
    'ミッドタム低': 'Low-mid tom',
    'ロータム': 'Low tom',
    'フロアタム高': 'High floor tom',
    'フロアタム低': 'Low floor tom',
    'ヘッド': 'Head',
    'リムショット': 'Rimshot',
    'サイドスティック': 'Side stick',
    'キック2': 'Kick 2',
    'クラップ': 'Clap',
    'タンバリン': 'Tambourine',
    'カウベル': 'Cowbell',
    '■ 打ち込み (グリッド)\n  クリック / ドラッグ … ノートを置く (置いてある所から始めると消すモード)\n  Shift + クリック … アクセント (ツールバーの「Shift」の値)\n  {g} + クリック … ゴースト (ツールバーの「{g}」の値)\n  右クリック / ドラッグ … 消す\n  ホイール … 上下 / Shift+ホイール … 左右 / {m}ホイール … ズーム (設定メニューで上下と左右を入れ替え可)\n\n■ 編集モード (ツールバー2段目の左のアイコン / P・S キー)\n  鉛筆 (P) … 上の通り打ち込み\n  選択 (S) … 空いた所からドラッグで四角く囲んで選ぶ / Shift+クリックで追加・解除\n             選んだノートをドラッグで移動 (グリッド単位、上下で別の音色へ) / ←→ で1マス移動 / ↑↓ で強弱\n             {m}C コピー → 空いた所をクリック (オレンジの点線が貼り付け位置) → {m}V 貼り付け\n             {m}D で直後に複製 / Delete で削除 / 右クリックでメニュー / {m}A で全ノート\n  消すとき … どちらのモードでも右クリック (ドラッグでまとめて消す)。選択モードでは Delete でも消せます\n\n■ 曲の途中で拍子・テンポを変える (ルーラーを右クリック)\n  「N小節目から拍子を変える…」: 7/8、4/4 (3+3+2)、3/16 3/16 2/16 (並びを小節ごとにくり返す) など\n  「N小節目からテンポを変える…」/「変更を消す」。ルーラーにオレンジで表示されます。\n  ツールバーのテンポ・拍子・まとまり・タップは、黄色いカーソル (再生開始位置) のある区間を変更します。\n\n■ 拍のまとまり (ツールバーの「まとまり」)\n  3+3+2 のように入れると、グリッドとルーラーの拍の線がその区切りになります (空欄で普通の拍)。\n  単位は1小節の長さから自動で決まります: 2/4 に 3+3+2 → 16分音符、4/4 に 3+3+2 → 8分音符、7/8 に 2+2+3 → 8分音符。\n  タップで「まとまり」を判定したときは自動で設定されます。\n\n■ 曲の組み立て (曲メニュー)\n  ルーラーで小節を選んで {m}G (または右クリック) →「パートにする」。イントロ、Aメロ、サビのように名前を付けます。\n  「パターン → 変拍子パターン集」の形には、イントロ・Aメロ・Bメロ・サビ用がそれぞれ6つずつあります。\n  「曲 → 曲の組み立て…」でパートを曲順に並べ、回数を決めると、曲を通して再生できます。\n  「曲順どおりに再生・書き出し」がオンのあいだは、再生・MIDI書き出し・WAV書き出し・DAW へドラッグが曲順になります\n  (パートの名前は MIDI のマーカーになります)。パートの小節を直すと、曲の中の同じパートが全部変わります。\n  「並べ直す…」で、タイムラインを曲順どおりの小節に置き換えられます (元に戻せます)。\n\n■ ベロシティ (下のレーン)\n  左の音色名をクリックした行のベロシティを表示。なぞった線の高さに揃う。\n\n■ 小節範囲 (上のルーラー)\n  クリック … 再生開始位置   ドラッグ / Shift+クリック … 範囲選択 (ループ範囲)\n  {m}C / {m}X / {m}V … コピー / 切り取り / 貼り付け(上書き)\n  {m}D … 直後に複製   Delete … 消去\n\n■ 音色の行 (左)\n  クリック … 試聴して選択   「M」… ミュート (再生のみ)   右クリック … 移動・非表示・クリア\n  音色名を上下にドラッグで並べ替え。  キット → 表示する音色… で行の追加/削除\n\n■ 音源 (ツールバー右の「音源」)\n  内蔵ドラム音源 / MIDI出力 を切り替え。\n  「キット…」(再生 → ドラムキット) で、キットの絵の部位ごとに自分の WAV を割り当てられます。\n  叩き方ごと (スネアのヘッド・リム、ハイハットのクローズ・オープンなど) に音量・パン・音程も調整でき、\n  絵を右クリック →「ここに部位を追加」で、タムやシンバルなどを絵に足して好きなノート番号で鳴らせます\n  (足した部位はドラッグで動かせます)。「＋ 叩き方を追加」でその部位の音を増やせます。割り当てのない音は内蔵音源。\n  macOS/Linux の MIDI出力は「仮想ポート Tsucchi」を選ぶと GarageBand や DAW から受け取れます。\n  (GarageBand は特別な設定なしで、選んでいるソフトウェア音源トラックが鳴ります)\n\n■ タップテンポ\n  「タップテンポ」ボタン (T キー) を4分音符で叩くとテンポが決まります。\n  MIDI パッドは、タップテンポを1回押して「タップ中」になってから叩いたときだけテンポに使います\n  (2秒あくとタップ終了。ふだんパッドを叩いてもテンポは変わりません)。\n  間隔が急に変わると数え直すので、途中でずれてもすぐ戻ります。2秒あくとやり直し。\n\n■ MIDI パッドで打ち込む (再生 → MIDI入力 でパッドを選ぶ)\n  叩くとその音が鳴ります (「叩いたパッドの音を鳴らす」でオフにできます)。\n  ● 録音 (R キー): 再生しながら叩いた音を記録します。グリッドに合わせて置きます (メニューでオフにもできます)。\n    ループ再生中は重ねて録音できます。もう一度押すか Space で止めます。\n  ステップ録音: 叩くたびにカーソル位置に置いて、グリッド1つ分進みます。同時に叩くと同じ位置 (和音)。\n    → で休符 (1つ進む)、← で戻る、Esc で終了。グリッドの細かさで音符の長さが変わります。\n  ドラムマップで送り先を変えている行は、その番号で入ってきたパッドの行に入ります。\n\n■ 拍子とまとまりの入力\n  「タップ拍子」を押して (または J / F キーをいきなり押しても) 入力を始め、1小節分を\n  J (まとまりの頭) と F (それ以外) で入れます。リズムは関係ありません。\n  手を止めると決定します (タップ拍子 か Enter ですぐ決定、BackSpace で1つ戻す、Esc でやめる)。\n  例: ●・・●・・●・ → 4/4 (3+3+2)、●・・●・・●・・●・ → 3+3+3+2/8、●・●・●・・ → 2+2+3/8\n  1打 = 8分音符 (入力中に Tab で 16分に切替)。2小節以上続けて叩いても、くり返しの1回分になります。\n  MIDI パッドは、タップ拍子を押して入力を始めてから叩いたときだけ使います。\n  登録しなければ、入力中に最初に叩いたパッドが「頭」、ほかのパッドが「・」です。\n  決まったパッドにしたいときは「再生 → MIDI入力」で「頭 ●」「刻み ・」のパッドを登録します。\n\n■ その他\n  Space … 再生 / 停止   Home / Enter … 先頭へ   {m}Z / {m}Y … 元に戻す / やり直し\n  {m}S … 保存   {m}E … MIDI書き出し (ch10 / SMF1)\n  スウィング 50% = ストレート、66% ≒ 3連のハネ\n': '■ Entering notes (grid)\n  Click / drag … place notes (starting on an existing note erases instead)\n  Shift + click … accent (the "Shift" value in the toolbar)\n  {g} + click … ghost note (the "{g}" value in the toolbar)\n  Right-click / drag … erase\n  Wheel … scroll up/down / Shift+wheel … left/right / {m}wheel … zoom (swap directions in Settings)\n\n■ Edit modes (icons at the left of the 2nd toolbar row / P・S keys)\n  Pencil (P) … enter notes as above\n  Select (S) … drag a box from an empty spot to select / Shift+click to add or remove\n             Drag selected notes to move them (by grid, up/down to another sound) / ←→ move 1 step / ↑↓ velocity\n             {m}C copy → click an empty spot (orange dotted line = paste position) → {m}V paste\n             {m}D duplicate right after / Delete to delete / right-click for menu / {m}A all notes\n  Erasing … right-click in either mode (drag to erase many). In Select mode, Delete also works\n\n■ Changing meter / tempo mid-song (right-click the ruler)\n  "Change meter from bar N…": 7/8, 4/4 (3+3+2), 3/16 3/16 2/16 (sequence repeated per bar), etc.\n  "Change tempo from bar N…" / "Remove change". Shown in orange on the ruler.\n  The toolbar tempo, meter, grouping and tap change the section where the yellow cursor (play start) is.\n\n■ Beat grouping (the "Grouping" field)\n  Enter something like 3+3+2 and the beat lines in the grid and ruler follow it (empty = normal beats).\n  The unit follows from the bar length: 3+3+2 in 2/4 → 16ths, 3+3+2 in 4/4 → 8ths, 2+2+3 in 7/8 → 8ths.\n  It is set automatically when you use Tap Meter.\n\n■ Song builder (Song menu)\n  Select bars on the ruler and press {m}G (or right-click) → \"Make a section\". Name it Intro, Verse, Chorus and so on.\n  Patterns → Odd-meter pattern library has six Intro, Verse, Pre-chorus and Chorus variations for every meter and genre.\n  In \"Song → Song builder…\" put sections in order and set how many times each plays to play the whole song.\n  While \"Play and export in song order\" is on, playback, MIDI export, WAV export and Drag to DAW follow the song order\n  (section names become MIDI markers). Editing the bars of a section changes every place it plays in the song.\n  \"Lay out…\" replaces the timeline with the bars in song order (can be undone).\n\n■ Velocity (bottom lane)\n  Shows the velocity of the row whose name you clicked on the left. Draw a line to set them.\n\n■ Bar range (ruler at the top)\n  Click … play start position   Drag / Shift+click … select a range (loop range)\n  {m}C / {m}X / {m}V … copy / cut / paste (overwrite)\n  {m}D … duplicate right after   Delete … clear\n\n■ Sound rows (left)\n  Click … audition and select   "M" … mute (playback only)   Right-click … move / hide / clear\n  Drag a row name up or down to reorder.  Kit → Shown sounds… to add/remove rows\n\n■ Sound source (the "Source" box in the toolbar)\n  Switch between the built-in drum synth / MIDI output.\n  "Kit…" (Play → Drum kit) lets you assign your own WAV files to each part of the kit picture.\n  Each articulation (snare head/rim, hi-hat closed/open, ...) has volume, pan and pitch,\n  right-click the picture → "Add a part here" to add toms, cymbals and more on any note number (drag to move them),\n  and "+ Add articulation" adds sounds to a part. Unassigned sounds use the built-in synth.\n  On macOS/Linux, choose MIDI output "Virtual port Tsucchi" to receive it in GarageBand or a DAW.\n  (GarageBand plays the selected software instrument track without any setup)\n\n■ Tap Tempo\n  Tap the "Tap Tempo" button (T key) in quarter notes to set the tempo.\n  MIDI pads only count after you press Tap Tempo once and it shows as active\n  (it ends after 2 seconds without taps; normally hitting pads never changes the tempo).\n  If the interval suddenly changes it starts counting again, so it recovers quickly.\n\n■ Playing with MIDI pads (choose the pad device in Play → MIDI input)\n  Hitting a pad plays its sound (turn off with "Play the pads I hit").\n  ● Rec (R key): records what you play while the song plays, snapped to the grid (can be turned off in the menu).\n    While looping you can keep layering. Press again or Space to stop.\n  Step rec: each hit is placed at the cursor and the cursor moves one grid step. Hits together = same position.\n    → rest (move 1 step), ← back, Esc to finish. The grid size sets the step length.\n  Rows whose output note was changed in the drum map receive pads that send that note number.\n\n■ Entering meter and grouping\n  Press "Tap Meter" (or just press J / F) and enter one bar with\n  J (start of a group) and F (other steps). The rhythm does not matter.\n  Stop to confirm (Tap Meter or Enter confirms at once, BackSpace undoes one, Esc cancels).\n  e.g. ●・・●・・●・ → 4/4 (3+3+2), ●・・●・・●・・●・ → 3+3+3+2/8, ●・●・●・・ → 2+2+3/8\n  1 hit = an 8th note (Tab switches to 16ths). Entering two or more bars counts as one repetition.\n  MIDI pads are only used after you press Tap Meter.\n  Without registered pads, the first pad you hit is the group start "●" and other pads are "・".\n  To fix the pads, register "Group start ●" and "Step ・" pads in Play → MIDI input.\n\n■ Other\n  Space … play / stop   Home / Enter … to start   {m}Z / {m}Y … undo / redo\n  {m}S … save   {m}E … export MIDI (ch10 / SMF1)\n  Swing 50% = straight, 66% ≈ triplet shuffle\n',
    '内蔵音源には numpy と sounddevice が必要です。\n\npip install numpy sounddevice': 'The built-in synth needs numpy and sounddevice.\n\npip install numpy sounddevice',
    '内蔵ドラム音源 (numpy, sounddevice): %s\nMIDI出力: %s\n\n入れ方:  pip install numpy sounddevice python-rtmidi\n(Linux で sounddevice が動かないときは  sudo apt install libportaudio2)': 'Built-in drum synth (numpy, sounddevice): %s\nMIDI output: %s\n\nInstall:  pip install numpy sounddevice python-rtmidi\n(If sounddevice fails on Linux:  sudo apt install libportaudio2)',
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
    '再生': 'Play',
    'マウスホイールで上下にスクロール': 'Mouse wheel scrolls up/down',
    'マウスホイールで左右にスクロール': 'Mouse wheel scrolls left/right',
    '(Shift を押しながらだと逆の向き / %sホイールでズーム)': '(Hold Shift for the other direction / %swheel to zoom)',
    'ダークテーマ': 'Dark theme',
    'ライトテーマ': 'Light theme',
    '日本語': '日本語',
    'ボタンの角を丸くする': 'Rounded buttons',
    'DAW へドラッグ': 'Drag to DAW',
    'パターン': 'Patterns',
    '変拍子パターン集…': 'Odd-meter pattern library…',
    '変拍子パターン集': 'Odd-meter pattern library',
    'フィルを作る…': 'Make a fill…',
    'フィルを作る': 'Make a fill',
    '拍子': 'Meter',
    'スタイル': 'Style',
    'ロック': 'Rock',
    'メタル (ツーバス)': 'Metal (double bass)',
    'ブラスト': 'Blast beat',
    'ジェント (シンコペーション)': 'Djent (syncopated)',
    'シャッフル': 'Shuffle',
    'ラテン (ボサノバ風)': 'Latin (bossa-style)',
    'ダンス (4つ打ち風)': 'Dance (four-on-the-floor style)',
    'レゲエ (ワンドロップ)': 'Reggae (one drop)',
    '基本': 'Basic',
    'キック多め': 'Busier kick',
    'シンコペーション': 'Syncopated',
    'ジャンル': 'Genre',
    '形': 'Variation',
    '%d 個': '%d patterns',
    'ハーフタイム': 'Half-time',
    'ファンク (16分・ゴースト)': 'Funk (16ths, ghost notes)',
    'ライド': 'Ride',
    'タム (トライバル)': 'Toms (tribal)',
    '小節数': 'Bars',
    '最後の小節にフィル': 'Fill in the last bar',
    '別の形にする': 'Try another variation',
    'カーソルの位置に挿入': 'Insert at cursor',
    '選んだ小節に上書き': 'Replace selected bars',
    '閉じる': 'Close',
    '「%s」%s を %d小節目から %d小節 入れました': 'Added "%s" %s from bar %d (%d bars)',
    '%d小節目 (%s) にフィルを入れます。次の小節の頭にはクラッシュが入ります': 'Fill for bar %d (%s). A crash goes on the first beat of the next bar.',
    '長さ': 'Length',
    '種類': 'Type',
    '最後のまとまり': 'Last group',
    '小節の後半': 'Second half of the bar',
    '1小節まるごと': 'Whole bar',
    'タム回し': 'Tom roll',
    'スネア (だんだん強く)': 'Snare (crescendo)',
    'まとまり強調': 'Group accents',
    'おまかせ': 'Surprise me',
    '作り直す': 'Make another',
    'SFZ を読み込む…': 'Import SFZ…',
    'SFZ を読み込む': 'Import SFZ',
    'SFZ ファイル': 'SFZ files',
    '%d 個のサンプルを読めません': '%d samples could not be read',
    '%d ファイル・強さ %d 段': '%d files, %d velocity layers',
    '・%d 通り': ', %d round robins',
    'サンプルを選択 (複数選ぶと、強さ別・ラウンドロビンになります)': 'Choose samples (pick several for velocity layers and round robins)',
    '%d 個のファイルを、強さ %d 段に分けて割り当てました': 'Assigned %d files as %d velocity layers',
    '鳴らせる音が見つかりませんでした。': 'No playable sounds were found.',
    'この SFZ のサンプルは WAV 以外 (FLAC など) です。今は WAV だけに対応しています。': 'The samples in this SFZ are not WAV (FLAC, for example). Only WAV is supported for now.',
    'SFZ「%s」を読み込みました: %d 個の音': 'Imported SFZ "%s": %d sounds',
    ' (WAV 以外の %d 個は飛ばしました)': ' (skipped %d non-WAV samples)',
    ' / 読めないサンプルのある音: %d': ' / sounds with unreadable samples: %d',
    'ここから DAW のトラックへドラッグすると、曲全体が MIDI で入ります (テンポと拍子の変化も)': 'Drag from here onto a track in your DAW to drop the whole song as MIDI (with tempo and meter changes)',
    'MIDIファイルを用意しました。表示されたファイルを DAW のトラックへドラッグしてください: ': 'MIDI file ready. Drag the file shown onto a track in your DAW: ',
    'DAW のトラックへドラッグしてください (クリックではなく、押したまま引っ張ります)': 'Drag onto a track in your DAW (press and hold, then drag)',
    'タップ拍子で確認音を鳴らす': 'Click sound while tapping a meter',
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
    'MIDI出力を開けませんでした (他のソフトが使用中かもしれません)': 'Could not open MIDI output (another app may be using it)',
    '内蔵ドラム音源': 'Built-in drum synth',
    '(音源なし)': '(no sound)',
    'GMキット: ': 'GM kit: ',
    '音源: %s   %s   ドラムマップ: %s': 'Source: %s   %s   Drum map: %s',
    '(Linux の MIDI出力には python-rtmidi が必要)': '(MIDI output on Linux needs python-rtmidi)',
    '(numpy と sounddevice が必要)': '(needs numpy and sounddevice)',
    '既定のデバイス': 'Default device',
    'そのデバイスを開けませんでした:\n%s': 'Could not open that device:\n%s',
    'キャンセル': 'Cancel',
    'すべて': 'All',
    '▶ 試聴': '▶ Listen',
    '■ 止める': '■ Stop',
    '音が出せません (オーディオが使えません)': 'Can\'t play sound (audio is not available)',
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
    'Tsucchi プロジェクト': 'Tsucchi project',
    'MIDIファイル': 'MIDI file',
    '開きました: ': 'Opened: ',
    '開けませんでした:\n%s': 'Could not open:\n%s',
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
    '%d〜%d小節をパート「%s」にしました。「曲 → 曲の組み立て」で曲順に並べられます': 'Bars %d–%d are now the section "%s". Put sections in order with Song → Song builder',
    '%d〜%d小節をパートにします。パートの名前': 'Make bars %d–%d a section. Section name',
    '%d〜%d小節をパートにする…': 'Make bars %d–%d a section…',
    '▶ ここから再生': '▶ Play from here',
    '「%s」の名前を変える…': 'Rename "%s"…',
    '「%s」の小節を選ぶ': 'Select the bars of "%s"',
    '「%s」を曲順の最後に足す': 'Add "%s" to the end of the song order',
    'パート %d': 'Section %d',
    'パート': 'Sections',
    'パート「%s」を外しました (小節とノートはそのまま残ります)': 'Removed the section "%s" (its bars and notes stay)',
    'パート「%s」を外す': 'Remove the section "%s"',
    'パートの名前': 'Section name',
    'パートを外す': 'Remove section',
    'ルーラーで小節を選んで「パートにする」。パートを曲順に並べると、曲を通して再生・書き出しできます': 'Select bars on the ruler and make them a section. Put sections in order to play and export the whole song',
    '並べ直す…': 'Lay out…',
    '再生中: %d. %s': 'Playing: %d. %s',
    '名前を変える…': 'Rename…',
    '回数 −': 'Times −',
    '回数 ＋': 'Times +',
    '回数': 'Times',
    '小節': 'Bars',
    '小節を選ぶ': 'Select bars',
    '新しいパート…': 'New section…',
    '曲': 'Song',
    '曲の組み立て': 'Song builder',
    '曲の組み立て…': 'Song builder…',
    '曲の長さ: %d 小節 (%d:%02d)': 'Song length: %d bars (%d:%02d)',
    '曲順': 'Song order',
    '曲順が空です。「曲 → 曲の組み立て」でパートを並べてください': 'The song order is empty. Put sections in order with Song → Song builder',
    '曲順が空です。先に「曲 → 曲の組み立て」でパートを並べてください': 'The song order is empty. First put sections in order with Song → Song builder',
    '曲順どおりに %d 小節を並べました': 'Laid out %d bars in song order',
    '曲順どおりに': '(Song order) ',
    '曲順どおりに再生・書き出し': 'Play and export in song order',
    '曲順どおりに小節を並べ直す…': 'Lay out the timeline in song order…',
    '曲順どおりの再生をオンにしました (「曲」メニューでオフにできます)': 'Playing in song order is now on (turn it off in the Song menu)',
    '曲順に足す →': 'Add to order →',
    '曲順はまだ空です。左のパートを選んで「曲順に足す →」': 'The song order is empty. Pick a section on the left and press Add to order →',
    '複製': 'Duplicate',
    '曲順から外す': 'Remove',
    'パート名': 'Section',
    '選択した小節をパートにする…': 'Make selected bars a section…',
    'タイムラインを、曲順どおりに並べた小節で置き換えます。\n(パートは並べたとおりに付け直します。%sZ で元に戻せます)': 'This replaces the timeline with the bars laid out in song order.\n(Sections are added again in that order. %sZ undoes it)',
    'イントロ': 'Intro',
    'Aメロ': 'Verse',
    'Bメロ': 'Pre-chorus',
    'サビ': 'Chorus',
    '間奏': 'Bridge',
    'アウトロ': 'Outro',
    '曲のパート (イントロ〜サビ)': 'Song sections (Intro to Chorus)',
    'キメ': 'hits',
    'クロススティック': 'cross-stick',
    'オープンハイハット': 'open hi-hat',
    'スネアロール': 'snare roll',
    'フットハイハット': 'foot hi-hat',
    'スネア刻み': 'snare 8ths',
    '2ビート': 'two-beat',
    '再生と試聴の音量 (内蔵ドラム音源)。ダブルクリックで100%に戻す。WAV 書き出しには影響しません': 'Playback and preview volume (built-in drums). Double-click to reset to 100%. Does not change WAV export',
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
SECTION_NAMES = ["イントロ", "Aメロ", "Bメロ", "サビ", "間奏", "アウトロ"]     # パートの名前の候補 (順に使う)
SECTION_COLORS = ["#4fa3e0", "#e0a14f", "#5cc28a", "#d9667a", "#a97fe0", "#3fc1c0", "#d4c24a", "#e07f4f"]


def section_color(sid):
    return SECTION_COLORS[(int(sid) - 1) % len(SECTION_COLORS)]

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
        self.outmap = {}         # 行 -> 実際に送るノート番号 (ドラムマップ)。無ければ行の番号そのまま
        self.names = {}          # 行 -> 表示名 (自分で付けた名前)
        self.map_name = tr("GM (標準)")
        # 曲の組み立て: パート (名前の付いた小節の範囲) と、それを並べた曲順
        self.sections = []       # [{"id": int, "name": str, "a": 始めの小節, "b": 終わりの小節 (含まない)}]
        self.order = []          # [{"id": パートの id, "rep": くり返し回数}]
        self.song_mode = False   # True … 再生と書き出しを曲順どおりにする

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
        for sec in self.sections:                # パートの範囲もずらす (途中に入れたらそのパートが伸びる)
            if sec["a"] >= at:
                sec["a"] += n
            if sec["b"] > at:
                sec["b"] += n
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
        f = lambda x: x if x <= a else a if x <= b else x - k
        for sec in self.sections:                # 消した小節の分だけパートを縮める (全部消えたパートは外す)
            sec["a"], sec["b"] = f(sec["a"]), f(sec["b"])
        self.sections = [x for x in self.sections if x["b"] > x["a"]]
        self.drop_missing_order()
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
                self.map_name, copy.deepcopy(self.meters), dict(self.tempos),
                copy.deepcopy(self.sections), copy.deepcopy(self.order), self.song_mode)

    def restore(self, s):
        self.notes = copy.deepcopy(s[0])
        self.measures = s[1]
        self.rows = list(s[2])
        self.outmap, self.names, self.map_name = dict(s[3]), dict(s[4]), s[5]
        self.meters, self.tempos = copy.deepcopy(s[6]), dict(s[7])
        if len(s) > 8:
            self.sections, self.order, self.song_mode = copy.deepcopy(s[8]), copy.deepcopy(s[9]), s[10]
        self.touch_meter()

    # ---- 曲の組み立て (パートと曲順)
    def section(self, sid):
        for sec in self.sections:
            if sec["id"] == sid:
                return sec
        return None

    def section_at(self, bar):
        for sec in self.sections:
            if sec["a"] <= bar < min(sec["b"], self._measures):
                return sec
        return None

    def add_section(self, a, b, name):
        """a〜b-1 小節をパートにする。重なる所にあったパートはその分だけ縮める (中に収まるものは外す)"""
        a, b = int(clamp(a, 0, self._measures)), int(clamp(b, 0, self._measures))
        if b <= a:
            return None
        keep = []
        for sec in self.sections:
            if sec["b"] <= a or sec["a"] >= b:
                keep.append(sec)
            elif sec["a"] < a:
                sec["b"] = a                      # 前にはみ出た分を残す
                keep.append(sec)
            elif sec["b"] > b:
                sec["a"] = b                      # 後ろにはみ出た分を残す
                keep.append(sec)
        sid = max([0] + [x["id"] for x in self.sections]) + 1
        sec = {"id": sid, "name": str(name), "a": a, "b": b}
        self.sections = sorted(keep + [sec], key=lambda x: x["a"])
        self.drop_missing_order()
        self.rev += 1
        return sec

    def remove_section(self, sid):
        self.sections = [x for x in self.sections if x["id"] != sid]
        self.drop_missing_order()
        self.rev += 1

    def drop_missing_order(self):
        ids = {x["id"] for x in self.sections}
        self.order = [o for o in self.order if o["id"] in ids]

    def order_bars(self):
        """曲順どおりに並べた元の小節番号のリストと、各小節が曲順のどの行から来たか"""
        bars, rows = [], []
        for i, o in enumerate(self.order):
            sec = self.section(o["id"])
            if not sec:
                continue
            a, b = sec["a"], min(sec["b"], self._measures)
            for _ in range(max(1, int(o.get("rep", 1)))):
                bars.extend(range(a, b))
                rows.extend([i] * max(0, b - a))
        return bars, rows

    def uses_order(self):
        return bool(self.song_mode and self.order_bars()[0])

    def arranged(self):
        """曲順どおりに小節を並べた新しい Song (再生・書き出し用) を作る。
        小節ごとの拍子・まとまり・テンポも持っていく。パートの名前は SMF のマーカーになる"""
        src_bars, rows = self.order_bars()
        s = Song()
        s.rows, s.kit, s.swing, s.swing_unit = list(self.rows), self.kit, self.swing, self.swing_unit
        s.mute, s.outmap, s.names, s.map_name = set(self.mute), dict(self.outmap), dict(self.names), self.map_name
        if not src_bars:
            s.measures = 1
            return s, []
        s.meters, s.tempos = {}, {}
        s.measures = len(src_bars)
        prev_m = prev_t = None
        for i, sb in enumerate(src_bars):
            num, den, g = self.meter_of(sb)
            if (num, den, g) != prev_m:
                s.meters[i] = {"seq": [(num, den)], "grouping": list(g)}
                prev_m = (num, den, g)
            bpm = self.tempo_at_bar(sb)
            if bpm != prev_t:
                s.tempos[i] = bpm
                prev_t = bpm
        s.touch_meter()
        src_starts, dst = self.bars(), s.bars()
        segs = []                                 # (並べた後の頭, 終わり, 元の頭) … 連続した小節はまとめる
        for i, sb in enumerate(src_bars):
            t0, d0 = src_starts[sb], dst[i]
            if segs and segs[-1][1] == d0 and segs[-1][2] + (segs[-1][1] - segs[-1][0]) == t0:
                segs[-1] = (segs[-1][0], dst[i + 1], segs[-1][2])
            else:
                segs.append((d0, dst[i + 1], t0))
        for _ in range(5):
            try:
                notes = {n: dict(d) for n, d in list(self.notes.items())}
                break
            except RuntimeError:                  # 編集中に辞書が変わった
                continue
        else:
            notes = {}
        for n, d in notes.items():
            ts = sorted(d)
            for d0, d1, t0 in segs:
                lo = bisect.bisect_left(ts, t0)
                hi = bisect.bisect_left(ts, t0 + (d1 - d0))
                for t in ts[lo:hi]:
                    s.notes.setdefault(n, {})[d0 + t - t0] = d[t]
        sid = 0
        for i, r in enumerate(rows):              # 曲順の行が変わるところにマーカー用のパートを置く
            if i == 0 or r != rows[i - 1] or src_bars[i] <= src_bars[i - 1]:
                sec = self.section(self.order[r]["id"])
                sid += 1
                s.sections.append({"id": sid, "name": sec["name"], "a": i, "b": i + 1})
            else:
                s.sections[-1]["b"] = i + 1
        return s, segs

    # ---- ドラムマップ
    def out_note(self, n):
        """MIDI出力に送るノート番号"""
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
        mapped=True … ドラムマップを通した番号 (MIDI出力用) / False … 内蔵音源用"""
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
        j["drummap"] = self.map_json()
        if self.sections:                         # 曲の組み立て (古い版は読み飛ばすだけ)
            j["sections"] = [[x["id"], x["name"], x["a"], x["b"]] for x in self.sections]
            j["order"] = [[o["id"], o.get("rep", 1)] for o in self.order]
            j["song_mode"] = bool(self.song_mode)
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
        dm = j.get("drummap")
        if dm:
            s.map_name = dm.get("name", s.map_name)
            s.outmap = {int(k): int(v) for k, v in dm.get("outmap", {}).items()}
            s.names = {int(k): str(v) for k, v in dm.get("names", {}).items()}
        for n, lst in j.get("notes", {}).items():
            for t, v in lst:
                s.put(int(n), int(t), int(v))
        s.sections = sorted(({"id": int(i), "name": str(nm), "a": int(a), "b": int(b)}
                             for i, nm, a, b in j.get("sections", []) if int(b) > int(a)), key=lambda x: x["a"])
        s.order = [{"id": int(i), "rep": max(1, int(r))} for i, r in j.get("order", [])]
        s.drop_missing_order()
        s.song_mode = bool(j.get("song_mode", False))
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
    for sec in song.sections:                                   # パートの名前をマーカーに
        if sec["a"] < song.measures:
            t0.append((bars[sec["a"]], _meta(0x06, sec["name"].encode("utf-8"))))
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


class ArrangedSong:
    """曲順どおりに並べた曲 (再生用)。元の曲が変わったら並べ直すので、再生中の編集も反映される。
    Sequencer / MidiPlayer からはふつうの Song と同じように見える"""

    _OWN = ("src", "flat", "segs", "_key", "_rev")

    def __init__(self, src):
        self.src, self._key, self._rev = src, None, 0
        self.flat, self.segs = src.arranged()
        self._key = src.rev

    def _fresh(self):
        if self.src.rev != self._key:
            try:
                self.flat, self.segs = self.src.arranged()
            except Exception:              # 編集の途中で読めなかったら前のまま
                return self.flat
            self._key = self.src.rev
            self._rev += 1
        return self.flat

    @property
    def rev(self):
        self._fresh()
        return self._rev

    def __getattr__(self, name):
        if name in ArrangedSong._OWN:
            raise AttributeError(name)
        return getattr(self._fresh(), name)

    def to_src(self, t):
        """並べた後の tick → タイムライン (元の曲) の tick"""
        for d0, d1, t0 in self.segs:
            if d0 <= t < d1:
                return t0 + (t - d0)
        return self.segs[-1][2] + (self.segs[-1][1] - self.segs[-1][0]) if self.segs else 0

    def from_src(self, t):
        """タイムラインの tick が曲順で最初に出てくる位置 (出てこなければ None)"""
        for d0, d1, t0 in self.segs:
            if t0 <= t < t0 + (d1 - d0):
                return d0 + (t - t0)
        return None


# ================================================================ オーディオ (内蔵音源)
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
                        if cut >= len(vc[0]):
                            continue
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


# ================================================================ 変拍子のパターン集とフィル
# (表記, 分子, 分母, まとまり)。まとまりは「小節の長さ ÷ まとまりの合計」を1単位として数える
PATTERN_METERS = (
    ("4/4 (3+3+2)", 4, 4, [3, 3, 2]),
    ("5/4 (3+2)", 5, 4, [3, 2]),
    ("5/4 (2+3)", 5, 4, [2, 3]),
    ("5/8 (3+2)", 5, 8, [3, 2]),
    ("5/8 (2+3)", 5, 8, [2, 3]),
    ("6/8 (3+3)", 6, 8, [3, 3]),
    ("7/4 (4+3)", 7, 4, [4, 3]),
    ("7/4 (2+2+3)", 7, 4, [2, 2, 3]),
    ("7/8 (2+2+3)", 7, 8, [2, 2, 3]),
    ("7/8 (3+2+2)", 7, 8, [3, 2, 2]),
    ("7/8 (2+3+2)", 7, 8, [2, 3, 2]),
    ("7/16 (2+2+3)", 7, 16, [2, 2, 3]),
    ("9/8 (2+2+2+3)", 9, 8, [2, 2, 2, 3]),
    ("9/8 (3+3+3)", 9, 8, [3, 3, 3]),
    ("9/16 (2+2+2+3)", 9, 16, [2, 2, 2, 3]),
    ("10/8 (3+3+2+2)", 10, 8, [3, 3, 2, 2]),
    ("10/8 (3+2+3+2)", 10, 8, [3, 2, 3, 2]),
    ("11/8 (3+3+3+2)", 11, 8, [3, 3, 3, 2]),
    ("11/8 (2+2+3+2+2)", 11, 8, [2, 2, 3, 2, 2]),
    ("11/16 (3+3+3+2)", 11, 16, [3, 3, 3, 2]),
    ("12/8 (3+3+3+3)", 12, 8, [3, 3, 3, 3]),
    ("13/8 (3+3+3+2+2)", 13, 8, [3, 3, 3, 2, 2]),
    ("13/8 (3+2+3+2+3)", 13, 8, [3, 2, 3, 2, 3]),
    ("15/8 (3+3+3+3+3)", 15, 8, [3, 3, 3, 3, 3]),
    ("15/8 (2+2+2+3+3+3)", 15, 8, [2, 2, 2, 3, 3, 3]),
    ("17/8 (3+3+3+3+3+2)", 17, 8, [3, 3, 3, 3, 3, 2]),
)
PATTERN_STYLES = ("rock", "half", "funk", "ride", "metal", "blast", "djent", "shuffle", "latin", "dance",
                  "reggae", "tom")
STYLE_LABELS = {"rock": "ロック", "half": "ハーフタイム", "funk": "ファンク (16分・ゴースト)", "ride": "ライド",
                "metal": "メタル (ツーバス)", "blast": "ブラスト", "djent": "ジェント (シンコペーション)",
                "shuffle": "シャッフル", "latin": "ラテン (ボサノバ風)", "dance": "ダンス (4つ打ち風)",
                "reggae": "レゲエ (ワンドロップ)", "tom": "タム (トライバル)"}
PATTERN_VARIANTS = ("基本", "キック多め", "シンコペーション")
# 形の続き: 曲のパート用 (形の番号 3〜6)。入れた小節数の中で、頭にクラッシュ、最後に次のパートへのフィル
PATTERN_PARTS = ("intro", "verse", "pre", "chorus")
PART_LABELS = {"intro": "イントロ", "verse": "Aメロ", "pre": "Bメロ", "chorus": "サビ"}
# パートごとに3つの形 (形の番号 3〜14 の順)
PART_FORMS = tuple((p_, f) for p_, fs in (
    ("intro", ("hat", "tom", "hits", "ride", "roll", "half")),
    ("verse", ("hat", "xstick", "sync", "ride", "half", "pedal")),
    ("pre", ("ride", "half", "tom", "snare8", "open", "hits")),
    ("chorus", ("ride", "open", "crash", "china", "twobeat", "half"))) for f in fs)
FORM_LABELS = {"hat": "ハイハット", "tom": "タム", "hits": "キメ", "xstick": "クロススティック",
               "sync": "シンコペーション", "ride": "ライド", "half": "ハーフタイム", "open": "オープンハイハット",
               "crash": "クラッシュ", "roll": "スネアロール", "pedal": "フットハイハット", "snare8": "スネア刻み",
               "china": "チャイナ", "twobeat": "2ビート"}
FILL_KINDS = ("toms", "snare", "accent", "random")
FILL_LABELS = {"toms": "タム回し", "snare": "スネア (だんだん強く)", "accent": "まとまり強調",
               "random": "おまかせ"}
FILL_LENGTHS = ("group", "half", "bar")
FILL_LEN_LABELS = {"group": "最後のまとまり", "half": "小節の後半", "bar": "1小節まるごと"}
TOMS_DOWN = (38, 50, 48, 47, 45, 43, 41)            # スネア → ハイタム → … → フロアタム


def pattern_catalog():
    """パターン集の一覧 [(拍子の番号, ジャンル, 形の番号)]。シャッフルは4分の拍子だけ。
    形の番号は 0〜2 が基本・キック多め・シンコペーション、3〜6 がイントロ・Aメロ・Bメロ・サビ"""
    out = []
    for mi, (_, num, den, g) in enumerate(PATTERN_METERS):
        for st in PATTERN_STYLES:
            if st == "shuffle" and den != 4:
                continue
            for vi in range(len(PATTERN_VARIANTS) + len(PART_FORMS)):
                out.append((mi, st, vi))
    return out


def variant_label(vi):
    if vi < len(PATTERN_VARIANTS):
        return tr(PATTERN_VARIANTS[vi])
    part, form = PART_FORMS[vi - len(PATTERN_VARIANTS)]
    return "%s (%s)" % (tr(PART_LABELS[part]), tr(FORM_LABELS[form]))


def variant_part(vi):
    """形の番号がどのパートか (パート用でなければ None)"""
    return PART_FORMS[vi - len(PATTERN_VARIANTS)][0] if vi >= len(PATTERN_VARIANTS) else None


def meter_sort_key(mi):
    _, num, den, g = PATTERN_METERS[mi]
    return (num / den, den, PATTERN_METERS[mi][0])


def group_heads(L, groups):
    """まとまりの頭 (小節の中の tick)"""
    if not groups or L % sum(groups):
        return [0]
    gu = L // sum(groups)
    out, acc = [], 0
    for g in groups:
        out.append(acc * gu)
        acc += g
    return out


def make_groove(num, den, groups, style, var=0, seed=0, variant=0):
    """1小節ぶんのグルーヴ [(tick, ノート, 強さ)]。var=1 は2小節目用の少し変えた形、
    variant は形 (0 基本 / 1 キック多め / 2 シンコペーション)"""
    rnd = random.Random(seed * 7919 + var * 31 + variant)
    L = PPQ * 4 * num // den
    heads = group_heads(L, groups)
    gu = L // max(1, sum(groups))
    e8, e16 = PPQ // 2, PPQ // 4
    st8 = e8 if gu % e8 == 0 or den <= 8 else e16      # 8分で刻む (16分の拍子は16分)
    ev = {}

    def put(t, n, v):
        if 0 <= t < L:
            ev[(t, n)] = int(clamp(v + rnd.randint(-4, 4), 1, 127))

    def has(t, n):
        return (t, n) in ev
    ends = heads[1:] + [L]
    even = [h for i, h in enumerate(heads) if i % 2 == 0]
    odd = [h for i, h in enumerate(heads) if i % 2 == 1]
    if len(heads) % 2 and len(heads) > 1 and ends[-1] - heads[-1] >= 3 * gu:
        odd = odd + [L - gu]                    # 奇数個のまとまり: 最後のまとまりの終わりにもスネア
    mid = next((h for h in heads if h >= L // 2), heads[-1])

    def hats(n=42, step=None, acc=100, off=74):
        for t in range(0, L, step or st8):
            put(t, n, acc if t in heads else off)
    if style in ("rock", "half", "ride"):
        hats(51 if style == "ride" else 42)
        if style == "ride":
            for h in heads:
                put(h, 44, 70)
            if var:
                put(0, 53, 104)
        if style == "half":
            put(0, 36, 118)
            if heads[1:] and heads[1] < mid:
                put(heads[1] + st8, 36, 96)
            put(mid, 38, 120)
            if var:
                put(mid - e16, 38, 34)
                put(L - st8, 36, 92)
        else:
            for h in even:
                put(h, 36, 116)
            for h in odd:
                put(h, 38, 118)
            if var:
                for h in odd:
                    if not has(h - st8, 36):
                        put(h - st8, 36, 94)
                if style == "rock":
                    ev.pop((L - st8, 42), None)
                    put(L - st8, 46, 92)
    elif style == "funk":
        hats(42, e16, 100, 60)
        for t in range(0, L, e8):
            if t not in heads:
                put(t, 42, 82)
        for h in even:
            put(h, 36, 116)
        if heads[1:]:
            put(heads[0] + 3 * e16, 36, 98)
        for h in odd:
            put(h, 38, 118)
            put(h - e16, 38, 32)
        free = [t for t in range(0, L, e16) if not has(t, 38) and not has(t, 36) and t not in heads]
        for t in rnd.sample(free, min(len(free), 2 + var)):
            put(t, 38, 30)
    elif style == "metal":
        step = e16 if variant != 1 else e8
        for t in range(0, L, step):
            put(t, 36, 104 if t in heads else 92)
        for h in (odd if variant != 1 else [mid]):
            put(h, 38, 122)
        for i, h in enumerate(heads):
            put(h, 49 if i == 0 else (52 if i % 2 else 57), 110)
        if variant == 2:
            for t in range(0, L, e8):
                if t not in heads:
                    put(t, 51, 84)
    elif style == "blast":
        for t in range(0, L, e8):
            put(t, 51, 96)
        for t in range(0, L, e16 if variant != 1 else e8):
            if (t // (e16 if variant != 1 else e8)) % 2 == 0:
                put(t, 36, 108)
            else:
                put(t, 38, 112)
        for h in heads:
            put(h, 49 if variant == 2 else 51, 112)
    elif style == "djent":
        for h in heads:
            put(h, 52 if h else 49, 104)
            put(h, 36, 118)
            if h + 3 * e16 < L and h + 3 * e16 not in heads:
                put(h + 3 * e16, 36, 104)
        for t in range(0, L, e8):
            if t not in heads:
                put(t, 51, 76)
        put(mid, 38, 122)
        if var:
            put(L - e16, 36, 100)
    elif style == "shuffle":
        for b in range(0, L, PPQ):
            put(b, 42, 100 if b in heads else 80)
            put(b + PPQ * 2 // 3, 42, 64)
            if var and rnd.random() < .4:
                put(b + PPQ * 2 // 3, 38, 30)
        for h in even:
            put(h, 36, 114)
        for h in odd:
            put(h, 38, 118)
        if heads[1:]:
            put(heads[0] + PPQ * 2 // 3 + PPQ, 36, 90)
    elif style == "latin":
        hats(42, e8, 88, 66)
        for gi, (a, b) in enumerate(zip(heads, ends)):
            put(a, 36, 108)
            if b - a >= 2 * gu and a + 3 * e16 < b:
                put(a + 3 * e16, 36, 84)
            if b - a >= 2 * gu:
                put(a + gu, 37, 96 if gi % 2 else 88)
            if b - a >= 3 * gu:
                put(b - gu // 2 if gu >= e8 else b - gu, 37, 82)
    elif style == "dance":
        for h in heads:
            put(h, 36, 118)
            put(h + e8 if h + e8 < ends[heads.index(h)] else h + e16, 46, 90)
        for t in range(0, L, e16):
            if not any(has(t, n) for n in (46,)):
                put(t, 42, 58 if t % e8 else 72)
        for h in odd:
            put(h, 39, 112)
            put(h, 38, 96)
    elif style == "reggae":
        for t in range(0, L, e8):
            put(t, 42, 92 if t % PPQ else 62)
        put(mid, 36, 116)
        put(mid, 37, 112)
        if var:
            put(heads[-1] + e16 * 3 if heads[-1] + e16 * 3 < L else L - e16, 37, 70)
    elif style == "tom":
        for h in heads:
            put(h, 44, 72)
        for t in range(0, L, st8):
            if t in heads:
                put(t, 43, 112)
            else:
                put(t, 45 if (t // st8) % 2 else 47, 78)
        for h in even:
            put(h, 36, 112)
        put(heads[-1], 38, 116)
        if var:
            for t in range(heads[-1], L, e16):
                put(t, 41 if (t // e16) % 2 else 43, 90)
    # 形: キック多め / シンコペーション (メタル・ブラストは上で別の形にしている)
    if style not in ("metal", "blast"):
        snare_t = {t for (t, n) in ev if n in (38, 37, 39)}
        if variant == 1:
            for a, b in zip(heads, ends):
                for t in (a + st8, a + 2 * st8) if b - a >= 3 * gu else (a + st8,):
                    if t < b and t not in snare_t and rnd.random() < 0.8:
                        put(t, 36, 92)
        elif variant == 2:
            for h in heads[1:]:
                if h - e16 not in snare_t:
                    put(h - e16, 36, 98)
                if h in even and has(h, 36) and rnd.random() < 0.5:
                    del ev[(h, 36)]
                    put(h + e16, 36, 96)
            put(L - e16, 38, 40)
    return sorted((t, n, v) for (t, n), v in ev.items())


def make_fill(L, heads, start, kind, seed=0):
    """小節の start〜終わりに入れるフィル [(tick, ノート, 強さ)]。まとまりの区切りで太鼓を変える"""
    rnd = random.Random(seed)
    e8, e16 = PPQ // 2, PPQ // 4
    bounds = sorted(set([h for h in heads if start <= h < L] + [start])) + [L]
    groups = list(zip(bounds[:-1], bounds[1:]))
    span = max(1, L - start)
    ev = []

    def vel(t, base=72, top=120):
        return int(base + (top - base) * (t - start) / span)
    if kind == "random":
        kind = rnd.choice(("toms", "snare", "accent", "mix"))
    k = len(groups)
    if kind == "toms":
        idx = [round(i * (len(TOMS_DOWN) - 1) / max(1, k - 1)) for i in range(k)] if k > 1 else [3]
        for gi, (a, b) in enumerate(groups):
            d = TOMS_DOWN[idx[gi]]
            for t in range(a, b, e16):
                ev.append((t, d, vel(t) + (8 if t == a else 0)))
            ev.append((a, 36, 100))
    elif kind == "snare":
        for t in range(start, L, e16):
            ev.append((t, 38, vel(t, 46, 122)))
        for a, _ in groups:
            ev.append((a, 36, 96))
    elif kind == "accent":
        for gi, (a, b) in enumerate(groups):
            ev += [(a, 36, 120), (a, 43 if gi % 2 else 38, 122), (a, 49 if gi == k - 1 and k > 1 else 46, 100)]
            for t in range(a + e16, b, e16):
                ev.append((t, 38, 34 if t % e8 else 46))
    else:                                   # mix: 落ちていくタムに休みや 8分を混ぜる
        for gi, (a, b) in enumerate(groups):
            step = e8 if rnd.random() < 0.35 else e16
            for t in range(a, b, step):
                if t != a and rnd.random() < 0.15:
                    continue
                pos = min(len(TOMS_DOWN) - 1, int((t - start) / span * len(TOMS_DOWN)))
                d = TOMS_DOWN[max(0, min(len(TOMS_DOWN) - 1, pos + rnd.choice((-1, 0, 0, 1))))]
                ev.append((t, d, vel(t)))
            ev.append((a, 36, 104))
    return sorted(set(ev))


def tom_fill(L, heads, start, seed=0, base=78, top=122):
    """start〜小節の終わりの、16分のタム回し (スネア → ハイタム → … → フロアタム)。
    まとまりの頭と4つずつで区切って太鼓を変え、だんだん強くする。区切りの頭にキック"""
    rnd = random.Random(seed)
    e16 = PPQ // 4
    cuts = sorted({start} | {h for h in heads if start < h < L})
    size = 4 * e16 if L - start > 8 * e16 else 2 * e16    # 短いフィルは2つずつで細かく落とす
    segs = []
    for a, b in zip(cuts, cuts[1:] + [L]):
        while b - a > size:
            k = size if b - a - size >= 2 * e16 else 2 * e16
            segs.append((a, a + k))
            a += k
        segs.append((a, b))
    k = len(segs)
    ladder = {1: (38,), 2: (48, 43), 3: (50, 47, 43), 4: (38, 50, 47, 43), 5: (38, 50, 48, 45, 43)}
    voices = ladder.get(k) or tuple((38, 50, 48, 47, 45, 43, 41)[round(j * 6 / (k - 1))] for j in range(k))
    span = max(1, L - start)
    ev = []
    for j, (a, b) in enumerate(segs):
        d = voices[j]
        shape = "xxxx" if j == k - 1 else rnd.choice(("xxxx", "xxxx", "x.xx", "xx.x"))
        for q, t in enumerate(range(a, b, e16)):
            if shape[q % 4] == ".":
                continue
            v = base + (top - base) * (t - start) / span + (10 if t == a else 0)
            ev.append((t, d, int(clamp(v + rnd.randint(-3, 3), 1, 127))))
        ev.append((a, 36, 92))
    return sorted(set(ev))


def part_bar(part, num, den, groups, style, i, n, seed=0, fill=True, form=None):
    """曲のパート用のグルーヴ: part ("intro" / "verse" / "pre" / "chorus") の i 小節目 (全部で n 小節)。
    form はパートの中の形 (PART_FORMS)。パターン集のグルーヴをもとに、刻み・強さ・シンバル・フィルを変える
      イントロ … ハイハット: 前半は刻みとキックだけで後半から本編 / タム: フロアタムで刻む /
                  キメ: まとまりの頭にクラッシュとキックをそろえる。最後は後半をスネアで盛り上げる
      Aメロ   … ハイハット: クローズで控えめにゴーストを少し / クロススティック: スネアの代わりにリム /
                  シンコペーション: 裏にキックを入れる。最後は1拍の軽いフィル
      Bメロ   … ライド: ライドでだんだん強く / ハーフタイム: スネアは小節の真ん中だけ /
                  タム: フロアタムで刻んで盛り上げる。最後は後半をスネアで盛り上げる
      サビ     … ライド: 2小節ごとにクラッシュ / オープンハイハット: 毎小節クラッシュ /
                  クラッシュ: まとまりの頭ごとにクラッシュ。最後は後半のタム回し
    どのパートも頭の小節にクラッシュ (前のパートのフィルを受ける)"""
    form = form or next(f for p_, f in PART_FORMS if p_ == part)
    rnd = random.Random(seed * 101 + i)
    L = PPQ * 4 * num // den
    heads = group_heads(L, groups)
    e8, e16 = PPQ // 2, PPQ // 4
    last = i == n - 1
    mid = next((h for h in heads if h >= L // 2), heads[-1])
    heavy = style in ("metal", "blast")                    # メタル系は「キック多め」が 8分 (軽い) 形
    light_v, full_v = (1, 0) if heavy else (0, 1)
    v2 = dict(var=i % 2, seed=seed + i // 2)
    HATS, CYM = (42, 44, 46, 51, 53), (49, 57, 55, 52)
    step = e8 if (L // max(1, sum(groups))) % e8 == 0 or den <= 8 else e16   # 刻みの細かさ (16分の拍子は16分)
    ev = []
    fill_ev = None

    def no_hats(g):
        return [(t, nn, v) for t, nn, v in g if nn not in HATS and nn not in CYM]

    def ostinato(note, acc=96, off=70):
        return [(t, note, acc if t in heads else off) for t in range(0, L, step)]
    if part == "intro":
        g = make_groove(num, den, groups, style, variant=light_v, **v2)
        early = n >= 2 and i < n // 2
        if form == "tom":                                  # フロアタムで刻み、後半からスネアも
            ev = ostinato(43, 100, 72) + [(t, nn, v - 6) for t, nn, v in no_hats(g)
                                          if nn != 38 or not early]
        elif form == "hits":                               # キメ: 頭そろえのクラッシュとキック、間はハイハット
            ev = [(h, 36, 116) for h in heads] + [(h, 49 if k % 2 == 0 else 57, 108) for k, h in enumerate(heads)]
            ev += [(t, 42, 64) for t in range(0, L, step) if t not in heads]
            if not early:
                ev += [(t, nn, v) for t, nn, v in g if nn == 38]
        elif form == "ride":                               # ライド: ベルで頭を刻み、後半から本編
            ev = [(h, 53, 100) for h in heads] + [(t, 51, 70) for t in range(0, L, e8) if t not in heads]
            ev += [(h, 36, 104 if h == 0 else 86) for h in heads]
            if not early:
                ev += [(t, nn, v - 6) for t, nn, v in g if nn in (36, 38)]
        elif form == "roll":                               # スネアロール: 8分のスネアがだんだん強く
            p0 = i / max(1, n)
            ev = [(t, 38, 46 + 70 * (p0 + t / L / max(1, n))) for t in range(0, L, e8)]
            ev += [(h, 36, 96) for h in heads]
        elif form == "half":                               # ハーフタイムで控えめに
            ev = [(t, 42 if nn in (46, 51, 53) else nn, v - 8) for t, nn, v in
                  make_groove(num, den, groups, "half", **v2) if nn not in CYM]
        elif early:                                        # ハイハット: 前半は刻みとキックだけ
            ev = [(t, 42 if nn in (46, 51, 53) else nn, v - 12) for t, nn, v in g if nn in HATS and t % e8 == 0]
            ev += [(h, 36, 100 if h == 0 else 84) for h in heads]
        else:
            ev = [(t, nn, v - 6) for t, nn, v in g if nn not in CYM]
        if i == 0:
            ev.append((0, 49, 104))
        if last:
            fill_ev = make_fill(L, heads, fill_start(L, heads, "half"), "snare", seed)
    elif part == "verse":
        g = make_groove(num, den, groups, "half" if form == "half" else style,
                        variant=2 if form == "sync" else light_v, **v2)
        ev = [(t, 42 if nn in (46, 51, 53) else nn, v - 10) for t, nn, v in g if nn not in CYM]
        if form == "ride":                                 # ハイハットの代わりにライドを軽く
            ev = [(t, 51, (90 if t in heads else 66)) if nn in (42, 44) else (t, nn, v) for t, nn, v in ev
                  if not (nn in (42, 44) and t % e8)]
        elif form == "pedal":                              # フットハイハットだけで刻む、すき間の多い形
            ev = [(t, nn, v) for t, nn, v in ev if nn not in (42, 44, 46)] + [(h, 44, 84) for h in heads]
        if form == "xstick":                               # スネアの代わりにクロススティック (リム)
            ev = [(t, 37 if nn == 38 else nn, (v + 6) if nn == 38 else v) for t, nn, v in ev
                  if not (nn == 38 and v < 50)]
        elif style in ("rock", "half", "ride", "reggae", "latin"):     # スネアの前にゴーストを少し
            snares = [t for t, nn, v in ev if nn == 38 and v > 60]
            for t in snares:
                if t - e16 > 0 and rnd.random() < 0.5:
                    ev.append((t - e16, 38, 30 + rnd.randint(0, 8)))
        if form == "sync":                                 # 裏のキックを足して、ハイハットはまとまりの頭を強く
            for h in heads[1:]:
                if rnd.random() < 0.6:
                    ev.append((h - e8 if h - e8 > 0 else h + e16, 36, 92))
        if i == 0:
            ev.append((0, 49, 96))
        if last and n >= 2:
            st = min(heads[-1], L - 4 * e16)                    # 最後のまとまりか、短ければ1拍
            fill_ev = tom_fill(L, heads, st, seed, 70, 108)
    elif part == "pre":
        ramp = 0.80 + 0.28 * (i / max(1, n - 1))
        if form == "half":                                 # ハーフタイム: スネアは真ん中だけ、頭はオープンハイハット
            g = make_groove(num, den, groups, "half", **v2)
            ev = [(t, (46 if t in heads else 42) if nn in (42, 44, 51) else nn, v * ramp) for t, nn, v in g
                  if nn not in CYM and not (nn in (42, 44) and t % e8)]
        else:
            g = make_groove(num, den, groups, style, variant=1, **v2)
            if form == "tom":                              # フロアタムの刻みで盛り上げる
                ev = ostinato(43, 104, 76) + no_hats(g)
                ev = [(t, nn, v * ramp) for t, nn, v in ev]
            elif form == "snare8":                         # スネアの8分刻みで、パート全体を盛り上げる
                p0 = i / max(1, n)
                ev = [(t, 38, 50 + 66 * (p0 + t / L / max(1, n))) for t in range(0, L, e8)]
                ev += [(h, 36, 104) for h in heads] + [(t, 42, 70) for t in range(0, L, e8) if t not in heads]
            elif form == "open":                           # オープンハイハットを頭に、キック多めで
                ev = [(t, (46 if t in heads else 42) if nn in (42, 44, 51) else nn, v * ramp) for t, nn, v in g
                      if nn not in CYM and not (nn in (42, 44) and t % e8)]
            elif form == "hits":                           # キメ: まとまりの頭でクラッシュ・キック・スネアをそろえる
                ev = [(h, 36, 112) for h in heads] + [(h, 38, 104) for h in heads]
                ev += [(h, 49 if k % 2 == 0 else 57, 106 * ramp) for k, h in enumerate(heads)]
                ev += [(t, 42, 60) for t in range(0, L, e8) if t not in heads]
            else:
                ev = [(t, 51 if nn in (42, 44) else nn, v * ramp) for t, nn, v in g
                      if nn not in CYM and not (nn in (42, 44) and t % e8)]
        if i == 0:
            ev.append((0, 57, 100))
        if last:
            fill_ev = make_fill(L, heads, mid, "snare", seed)
    elif part == "chorus":
        g = make_groove(num, den, groups, "half" if form == "half" else style, variant=full_v, **v2)
        if form == "twobeat":                              # 2ビート: 頭にキック、その裏にスネア
            g = [(t, nn, v) for t, nn, v in g if nn not in (36, 38)]
            for a, b in zip(heads, heads[1:] + [L]):
                for t in range(a, b, 2 * step):
                    g.append((t, 36, 112 if t == a else 96))
                    if t + step < b:
                        g.append((t + step, 38, 112))
        ev = []
        for t, nn, v in g:
            if nn in (42, 44, 46) and form in ("half", "twobeat"):
                if t % e8:
                    continue
                nn, v = 46 if form == "half" else 51, (106 if t in heads else 86)
            elif nn in (42, 44):
                if t % e8:                                 # 刻みは 8分まで (16分の刻みは落とす)
                    continue
                if form == "open":
                    nn, v = 46, (104 if t in heads else 84)
                elif form == "crash":
                    continue
                else:
                    nn, v = 51, (112 if t in heads else 88)
            ev.append((t, nn, v + 8))
        if form == "crash":                                # まとまりの頭ごとにクラッシュ、間はライド
            ev += [(h, 49 if k % 2 == 0 else 57, 112) for k, h in enumerate(heads)]
            ev += [(t, 51, 80) for t in range(0, L, e8) if t not in heads]
            ev += [(h, 36, 112) for h in heads]
        elif form == "china":                              # チャイナをまとまりの頭に、間はライド
            ev = [(t, nn, v) for t, nn, v in ev if nn not in (46,)]
            ev += [(h, 52, 108) for h in heads]
            if i % 2 == 0:
                ev.append((0, 49, 118))
        elif form in ("open", "half", "twobeat"):
            ev.append((0, 49 if i % 2 == 0 else 57, 118))
        elif i % 2 == 0:
            ev.append((0, 49 if (i // 2) % 2 == 0 else 57, 118))
        if last:                                          # 後半か、2拍は回す
            st = mid if L - mid >= 6 * e16 or L < 12 * e16 else L - 8 * e16
            fill_ev = tom_fill(L, heads, st, seed)
    else:
        return []
    if fill_ev is not None and fill:
        st = min(t for t, _, _ in fill_ev)
        ev = [e for e in ev if e[0] < st] + fill_ev
    out = {}
    for t, nn, v in ev:
        if 0 <= t < L and v > 0:
            out[(int(t), nn)] = int(clamp(round(v), 1, 127))
    return sorted((t, nn, v) for (t, nn), v in out.items())


def pattern_bar(num, den, groups, style, vi, i, n, seed=0, fill=True):
    """パターン集の i 小節目 (全部で n 小節)。形 0〜2 はいつものグルーヴ、3〜6 は曲のパート"""
    L = PPQ * 4 * num // den
    heads = group_heads(L, groups)
    if vi >= len(PATTERN_VARIANTS):
        part, form = PART_FORMS[vi - len(PATTERN_VARIANTS)]
        return part_bar(part, num, den, groups, style, i, n, seed, fill, form)
    ev = make_groove(num, den, groups, style, var=i % 2, seed=seed + i // 2, variant=vi)
    if fill and n >= 2 and i == n - 1:
        st = fill_start(L, heads, "group")
        ev = [e for e in ev if e[0] < st] + make_fill(L, heads, st, "toms", seed)
    if i == 0:
        ev.append((0, 49, 112))
    return ev


def fill_start(L, heads, length):
    if length == "bar":
        return 0
    if length == "half":
        return next((h for h in heads if h >= L // 2), heads[-1] if heads else L // 2)
    return heads[-1] if heads else L - PPQ


# ================================================================ 内蔵ドラム (録音された音: MuseScore General の Standard キット)
def builtin_kit_dir():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "assets", "kits", "standard")


class BuiltinBank:
    """同梱のドラムキット (WAV) を読んで、ノート番号ごとの zone にしておく (サンプルレートごとに1つ)"""
    _banks = {}

    def __init__(self, sr, folder=None):
        self.sr = sr
        self.notes = {}
        self.seq = {}
        self.error = None
        folder = folder or builtin_kit_dir()
        try:
            with open(os.path.join(folder, "kit.json"), encoding="utf-8") as fp:
                kit = json.load(fp)
            cache = {}
            for k, sl in kit.get("slots", {}).items():
                zs = []
                for z in sl.get("zones") or []:
                    f = os.path.join(folder, z["file"])
                    if f not in cache:
                        x, fsr = read_wav(f)
                        x = resample(x, fsr / float(sr))
                        cache[f] = np.ascontiguousarray(x.mean(1) if x.ndim == 2 else x, dtype=np.float32)
                    zs.append((z, cache[f]))
                if zs:
                    self.notes[int(k)] = zs
                    if sl.get("seq_len"):
                        self.seq[int(k)] = int(sl["seq_len"])
        except Exception as e:
            self.error = str(e)

    @classmethod
    def get(cls, sr):
        b = cls._banks.get(sr)
        if b is None:
            b = cls._banks[sr] = cls(sr)
        return b

    def zones(self, n):
        return self.notes.get(n)


_UI_CLICK = {}


def ui_click(sr, kind):
    """タップ拍子の確認音。head = まとまりの頭 (高い音)、sub = それ以外、done = 決定"""
    key = (sr, kind)
    if key not in _UI_CLICK:
        def click(f, amp, dec, seed):
            n = int(0.25 * sr)
            t = np.arange(n) / sr
            nz = np.random.default_rng(seed).uniform(-1, 1, n)
            return ((np.sin(2 * np.pi * f * t) * 0.7 + nz * np.exp(-t / 0.004) * 0.5) * np.exp(-t / dec) * amp)
        if kind == "head":
            x = click(1500, 0.5, 0.03, 1)
        elif kind == "sub":
            x = click(900, 0.32, 0.02, 2)
        else:
            gap = int(0.09 * sr)
            x = np.zeros(gap + int(0.25 * sr))
            x[:int(0.25 * sr)] += click(880, 0.28, 0.25, 3)
            x[gap:] += click(1320, 0.28, 0.25, 4)
        _UI_CLICK[key] = x.astype(np.float32)
    return _UI_CLICK[key]


class AudioEngine:
    """sounddevice の出力ストリームを常時開き、試聴と再生を合成する"""
    volume = 1.0               # 再生・試聴の音量 (倍率)。ツールバーの「音量」で変える (WAV 書き出しには効かない)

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
        self.ui = deque()          # 操作の確認音 (MIDI出力中でもここから鳴らす)
        self.ui_voices = []
        self.ui_loop = None        # 試聴のくり返し (N, 2)
        self.ui_loop_pos = 0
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
                self._mix_ui(outdata, frames)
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
            np.clip(a * (self.gain * self.volume), -1, 1, out=outdata)
            self._mix_ui(outdata, frames)
        except Exception as ex:
            self.error = ex
            outdata.fill(0)

    def _mix_ui(self, out, frames):
        while self.ui:
            self.ui_voices.append([self.ui.popleft(), 0])
        keep = []
        vol = self.volume
        for vc in self.ui_voices:
            seg = vc[0][vc[1]:vc[1] + frames] * vol
            out[:len(seg)] += seg if seg.ndim == 2 else seg[:, None]
            vc[1] += frames
            if vc[1] < len(vc[0]):
                keep.append(vc)
        self.ui_voices = keep
        lp = getattr(self, "ui_loop", None)
        if lp is not None and len(lp):              # 試聴: 終わりまで行ったら頭に戻ってくり返す
            i, done = self.ui_loop_pos % len(lp), 0
            while done < frames:
                k = min(frames - done, len(lp) - i)
                out[done:done + k] += lp[i:i + k] * vol
                done += k
                i = (i + k) % len(lp)
            self.ui_loop_pos = i
        np.clip(out, -1, 1, out=out)

    def play_loop(self, arr):
        """試聴のくり返しを始める (鳴っていれば頭から差し替え)"""
        self.ui_loop_pos = 0
        self.ui_loop = arr

    def stop_loop(self):
        self.ui_loop = None

    def preview(self, n, v):
        self.q.append((n, v))

    def ui_sound(self, kind):
        self.ui.append(ui_click(self.sr, kind))

    def close(self):
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass


# ================================================================ ドラムサンプラー (WAV を部位に割り当てる)
# 部位 (絵の上の場所) と、その叩き方 (GM のノート番号)
KIT_PIECES = [
    ("china", "チャイナ", [(52, "チャイナ")]),
    ("crash1", "クラッシュ1", [(49, "クラッシュ")]),
    ("splash", "スプラッシュ", [(55, "スプラッシュ")]),
    ("crash2", "クラッシュ2", [(57, "クラッシュ")]),
    ("ride", "ライド", [(51, "ボウ"), (53, "ベル"), (59, "エッジ")]),
    ("hihat", "ハイハット", [(42, "クローズ"), (44, "ペダル"), (46, "オープン")]),
    ("tom1", "タム1", [(50, "ハイタム")]),
    ("tom2", "タム2", [(48, "ミッドタム高")]),
    ("tom3", "タム3", [(47, "ミッドタム低")]),
    ("floor1", "フロアタム1", [(45, "ロータム")]),
    ("floor2", "フロアタム2", [(43, "フロアタム高"), (41, "フロアタム低")]),
    ("snare", "スネア", [(38, "ヘッド"), (40, "リムショット"), (37, "サイドスティック")]),
    ("kick", "キック", [(36, "キック"), (35, "キック2")]),
    ("perc", "パーカッション", [(39, "クラップ"), (54, "タンバリン"), (56, "カウベル")]),
]
KIT_EXT = ".tkit"


def new_kit(name=None):
    return {"name": name or tr("マイキット"), "slots": {}, "extra": {}}


def kit_piece_slots(kit, pid):
    """部位の叩き方の一覧 [(note, 名前, 追加したものか)]"""
    base = dict((p[0], p[2]) for p in KIT_PIECES).get(pid, [])
    out = [(n, tr(lab), False) for n, lab in base]
    for n, lab in kit.get("extra", {}).get(pid, []):
        out.append((int(n), lab, True))
    return out


def kit_piece_of(kit, note):
    for pid, _, arts in KIT_PIECES:
        if any(n == note for n, _ in arts):
            return pid
    for pid, lst in kit.get("extra", {}).items():
        if any(int(n) == note for n, _ in lst):
            return pid
    return None


def read_wav(path, max_sec=20.0):
    """WAV を (float32 の (N, 2) 配列, サンプルレート) で読む。PCM 8/16/24/32bit と 32/64bit 浮動小数に対応"""
    import struct
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(tr("WAV ファイルではありません"))
    pos, fmt, raw = 12, None, None
    while pos + 8 <= len(data):
        cid, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            tag, ch, sr, _, _, bits = struct.unpack("<HHIIHH", body[:16])
            if tag == 0xFFFE and len(body) >= 26:          # WAVE_FORMAT_EXTENSIBLE
                tag = struct.unpack("<H", body[24:26])[0]
            fmt = (tag, ch, sr, bits)
        elif cid == b"data":
            raw = body
        pos += 8 + size + (size & 1)
    if not fmt or raw is None:
        raise ValueError(tr("WAV ファイルではありません"))
    tag, ch, sr, bits = fmt
    w = bits // 8
    n = len(raw) // (w * ch)
    n = min(n, int(sr * max_sec))
    raw = raw[:n * w * ch]
    if tag == 3 and bits in (32, 64):
        x = np.frombuffer(raw, "<f%d" % w).astype(np.float32)
    elif tag == 1 and bits == 8:
        x = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    elif tag == 1 and bits == 16:
        x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768
    elif tag == 1 and bits == 24:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        v = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        v = np.where(v >= 1 << 23, v - (1 << 24), v)
        x = v.astype(np.float32) / (1 << 23)
    elif tag == 1 and bits == 32:
        x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(tr("この形式の WAV には対応していません (%d bit)") % bits)
    x = x.reshape(-1, ch)
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    elif ch > 2:
        x = x[:, :2]
    return np.ascontiguousarray(x, np.float32), sr


def resample(x, ratio):
    """x を ratio 倍の速さで読み直す (音程が上がる)。線形補間"""
    if abs(ratio - 1) < 1e-6:
        return x
    n = int(len(x) / ratio)
    if n < 2:
        return x[:2]
    idx = np.arange(n) * ratio
    src = np.arange(len(x))
    if x.ndim == 1:
        return np.interp(idx, src, x).astype(np.float32)
    return np.stack([np.interp(idx, src, x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)


MAX_VOICES = 96          # 同時に鳴らす数の上限 (超えたら古い音から止める)


def fade_voice(vc, off, n=64):
    """鳴っている音 vc を、このブロックの off の位置から短く消す (チョーク・ボイス制限)"""
    cut = max(0, vc[1] + off)
    if cut >= len(vc[0]):
        return
    a = vc[0][:cut + n].copy()
    ramp = np.linspace(1, 0, len(a) - cut)
    a[cut:] *= ramp[:, None] if a.ndim == 2 else ramp
    vc[0] = a


def zone_gain(v, veltrack):
    """SFZ の amp_veltrack と同じ考え方: 100 なら (v/127)^2、0 なら強さで音量は変わらない"""
    vt = max(0.0, min(100.0, float(veltrack))) / 100.0
    return 1.0 - vt * (1.0 - (v / 127.0) ** 2)


class SampleKit(SynthKit):
    """割り当てた WAV を鳴らす。割り当てのない音は内蔵音源。音量・パン・音程は内蔵音源の音にも効く。
    1つの叩き方に複数のサンプル (zones) を持てる: 強さで切り替え (lo〜hi)、順番に切り替え (seq = ラウンドロビン)、
    同時に鳴らす (マイク違いなど)。SFZ から読んだキットもこの形にする"""

    def __init__(self, sr, kit=None, base=None, model=False):
        super().__init__(sr)
        self.model = BuiltinBank.get(sr) if model else None   # 同梱のドラムキット (録音された音)
        if self.model is not None and not self.model.notes:
            self.model = None                                     # 読めなければシンプルな音
        self.mz = {}                    # note -> 音程を変えた同梱キットの zone
        self.kit = kit or new_kit()
        self.base = base or ""          # キットファイルのある場所 (相対パスの基準)
        self.smp = {}                   # note -> (N, 2) float32 (音程を反映済み)
        self.zsmp = {}                  # note -> [(zone, (N, 2) float32)]
        self.errors = {}
        self.rr = {}                    # note -> 何回目か (ラウンドロビン)
        self.rng = np.random.default_rng()
        self._wav = {}                  # (path, ratio) -> 配列 (同じファイルを何度も読まない)
        for k in list(self.kit.get("slots", {})):
            self.load_slot(int(k))

    def path_of(self, f):
        if f and not os.path.isabs(f) and self.base:
            return os.path.join(self.base, f)
        return f

    def _load(self, f, tune):
        x, fsr = read_wav(f)
        ratio = fsr / float(self.sr) * 2 ** (tune / 12.0)
        key = (f, round(ratio, 6))
        if key not in self._wav:
            x = resample(x, ratio)
            fade = min(len(x), int(self.sr * 0.003))
            if fade:
                x[-fade:] *= np.linspace(1, 0, fade)[:, None]
            self._wav[key] = x
        return self._wav[key]

    def load_slot(self, n):
        """設定を読み直す (UI で変えたとき)。辞書の入れ替えだけなので再生中でも安全"""
        sl = self.kit.get("slots", {}).get(str(n))
        self.errors.pop(n, None)
        self.zsmp.pop(n, None)
        if not sl:
            self.smp.pop(n, None)
            return
        tune = float(sl.get("tune", 0))
        zones = sl.get("zones")
        if zones:
            out, bad = [], []
            for z in zones:
                try:
                    out.append((z, self._load(self.path_of(z["file"]), tune + float(z.get("tune", 0)))))
                except Exception as e:
                    bad.append("%s: %s" % (os.path.basename(str(z.get("file"))), e))
            self.smp.pop(n, None)
            if out:
                self.zsmp[n] = out
            if bad:
                self.errors[n] = (tr("%d 個のサンプルを読めません") % len(bad)) + " (" + bad[0] + ")"
            return
        f = self.path_of(sl.get("file"))
        self.mz.pop(n, None)
        if not f and tune and self.model is not None and self.model.zones(n):
            self.mz[n] = [(z, resample(a[:, None], 2 ** (tune / 12.0))[:, 0].astype(np.float32))
                          for z, a in self.model.zones(n)]
        try:
            if f:
                x = self._load(f, tune)
            else:
                m = SynthKit.sample(n, self.sr)
                x = resample(np.stack([m, m], 1), 2 ** (tune / 12.0))
                fade = min(len(x), int(self.sr * 0.003))
                if fade:
                    x[-fade:] *= np.linspace(1, 0, fade)[:, None]
            self.smp[n] = x
        except Exception as e:
            self.errors[n] = str(e)
            self.smp.pop(n, None)

    def has_file(self, n):
        sl = self.kit.get("slots", {}).get(str(n))
        return bool(sl and (sl.get("file") or sl.get("zones")))

    def pick_zones(self, n, v, sl, zs=None):
        """強さ・順番・乱数に合う zone を全部選ぶ (同時に鳴らすものは複数)"""
        zs = self.zsmp.get(n) if zs is None else zs
        if not zs:
            return []
        seq_len = int(sl.get("seq_len") or max([int(z.get("seq", 0)) for z, _ in zs] + [1]))
        k = self.rr.get(n, 0)
        self.rr[n] = k + 1
        pos = k % max(1, seq_len) + 1
        r = self.rng.random()
        out = []
        for z, arr in zs:
            if not (int(z.get("lo", 1)) <= v <= int(z.get("hi", 127))):
                continue
            q = int(z.get("seq", 0))
            if q and q != pos:
                continue
            rl, rh = z.get("rand", (0.0, 1.0))
            if not (rl <= r < rh or (rh >= 1.0 and r >= rl)):
                continue
            out.append((z, arr))
        return out

    def render(self, events, frames):
        out = np.zeros((frames, 2), np.float32)
        slots = self.kit.get("slots", {})
        for off, msg in events:
            if msg[0] & 0xF0 != 0x90 or msg[2] == 0:
                continue
            n, v = msg[1], msg[2]
            sl = slots.get(str(n))
            if n in (42, 44):           # クローズ・ペダルでオープンHHを止める
                for vc in self.voices:
                    if vc[4] == 46:
                        fade_voice(vc, off)
            if sl is not None and sl.get("zones") and n in self.zsmp:
                g0 = 10 ** (float(sl.get("vol", 0)) / 20.0)
                p0 = float(sl.get("pan", 0))
                picked = self.pick_zones(n, v, sl)
                for z, _ in picked:          # この音が属するグループを止める音 (off_by) を先に止める
                    grp = z.get("group")
                    if grp is not None:
                        for vc in self.voices:
                            if vc[5] is not None and vc[5] == grp and vc[4] != n:
                                fade_voice(vc, off, 256)
                for z, arr in picked:
                    g = g0 * zone_gain(v, z.get("veltrack", 100)) * 10 ** (float(z.get("vol", 0)) / 20.0)
                    p = max(-1.0, min(1.0, (p0 + float(z.get("pan", 0))) / 100.0))
                    self.voices.append([arr, -off, g * min(1.0, 1 - p), g * min(1.0, 1 + p), n, z.get("off_by")])
                continue
            if self.model is not None and not (sl and sl.get("file")):
                tune = float(sl.get("tune", 0)) if sl else 0.0
                zs = self.mz.get(n) if tune else self.model.zones(n)
                if zs:
                    g0 = 10 ** (float(sl.get("vol", 0)) / 20.0) if sl else 1.0
                    p = max(-1.0, min(1.0, float(sl.get("pan", 0)) / 100.0)) if sl else 0.0
                    picked = self.pick_zones(n, v, {"seq_len": self.model.seq.get(n, 0)}, zs)
                    for z, _ in picked:              # ハイハットなど: 同じグループの音を止める
                        grp = z.get("group")
                        if grp is not None:
                            for vc in self.voices:
                                if vc[5] is not None and vc[5] == grp:
                                    fade_voice(vc, off, 256)
                    for z, arr in picked:
                        g = g0 * zone_gain(v, z.get("veltrack", 100)) * 10 ** (float(z.get("vol", 0)) / 20.0)
                        pp = max(-1.0, min(1.0, p + float(z.get("pan", 0)) / 100.0))
                        self.voices.append([arr, -off, g * min(1.0, 1 - pp), g * min(1.0, 1 + pp), n,
                                            z.get("off_by")])
                    continue
            g = (v / 127.0) ** 1.6
            arr = self.smp.get(n)
            if arr is not None and sl is not None:
                g *= 10 ** (float(sl.get("vol", 0)) / 20.0)
                p = max(-1.0, min(1.0, float(sl.get("pan", 0)) / 100.0))
                if not sl.get("file"):
                    g *= 0.9
                self.voices.append([arr, -off, g * min(1.0, 1 - p), g * min(1.0, 1 + p), n, None])
            else:
                p = self.PAN.get(n, 0.0)
                self.voices.append([self.sample(n, self.sr), -off, g * (1 - p) ** .5 * .9,
                                    g * (1 + p) ** .5 * .9, n, None])
        if len(self.voices) > MAX_VOICES:      # 多すぎたら古い音から消す
            for vc in self.voices[:len(self.voices) - MAX_VOICES]:
                fade_voice(vc, 0, 128)
        keep = []
        for vc in self.voices:
            arr, pos = vc[0], vc[1]
            s0 = max(0, -pos)
            seg = arr[max(0, pos): max(0, pos + frames)]
            if len(seg):
                if seg.ndim == 2:
                    out[s0:s0 + len(seg), 0] += seg[:, 0] * vc[2]
                    out[s0:s0 + len(seg), 1] += seg[:, 1] * vc[3]
                else:
                    out[s0:s0 + len(seg), 0] += seg * vc[2]
                    out[s0:s0 + len(seg), 1] += seg * vc[3]
            vc[1] = pos + frames
            if vc[1] < len(arr):
                keep.append(vc)
        self.voices = keep
        return out


# ---------------------------------------------------------------- SFZ の読み込み
NOTE_NAMES = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def sfz_note(v):
    """'36' や 'c#4' をノート番号に (SFZ の c4 = 60)"""
    v = v.strip().lower()
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    m = re.fullmatch(r"([a-g])([#b♯♭]?)(-?\d+)", v)
    if not m:
        raise ValueError(v)
    n = NOTE_NAMES[m.group(1)] + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(m.group(2), 0)
    return n + (int(m.group(3)) + 1) * 12


def _sfz_text(path, defines, depth=0):
    """#include と #define を展開した本文"""
    if depth > 8:
        return ""
    with open(path, encoding="utf-8", errors="replace") as fp:
        t = fp.read()
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    t = re.sub(r"//[^\n]*", " ", t)
    root = os.path.dirname(path)
    out = []
    for line in t.splitlines():
        m = re.match(r"\s*#define\s+(\$\w+)\s+(.*?)\s*$", line)
        if m:
            defines[m.group(1)] = m.group(2)
            continue
        m = re.match(r'\s*#include\s+"([^"]+)"', line)
        if m:
            inc = os.path.join(root, m.group(1).replace("\\", "/"))
            if os.path.exists(inc):
                out.append(_sfz_text(inc, defines, depth + 1))
            continue
        for k in sorted(defines, key=len, reverse=True):
            line = line.replace(k, defines[k])
        out.append(line)
    return "\n".join(out)


def _sfz_opcodes(text):
    ops = {}
    ms = list(re.finditer(r"([A-Za-z0-9_]+)=", text))
    for i, m in enumerate(ms):
        v = text[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(text)].strip()
        if m.group(1) != "sample":
            v = v.split()[0] if v.split() else ""
        ops[m.group(1)] = v
    return ops


def read_sfz(path):
    """SFZ を読んで {ノート番号: [zone, ...]} と、使えなかったサンプルの数を返す。
    対応: sample, key/lokey/hikey, lovel/hivel, seq_length/seq_position, lorand/hirand, volume, pan,
    tune/transpose, pitch_keycenter/pitch_keytrack, amp_veltrack, group/off_by, default_path, #define, #include"""
    root = os.path.dirname(os.path.abspath(path))
    text = _sfz_text(path, {})
    parts = re.split(r"<(\w+)>", text)
    levels = {"control": {}, "global": {}, "master": {}, "group": {}}
    order = ("global", "master", "group")
    notes, seq, skipped = {}, {}, 0

    def num(o, k, d, f=float):
        try:
            return f(o[k]) if k in o else d
        except ValueError:
            return d
    for i in range(1, len(parts), 2):
        head, body = parts[i].lower(), _sfz_opcodes(parts[i + 1])
        if head in ("control", "global", "master", "group"):
            if head == "global":
                levels.update(master={}, group={})
                levels["global"] = body
            elif head == "master":
                levels["master"], levels["group"] = body, {}
            elif head == "group":
                levels["group"] = body
            else:
                levels["control"] = body
            continue
        if head != "region":
            continue
        o = {}
        for lv in order:
            o.update(levels[lv])
        o.update(body)
        smp = o.get("sample", "")
        if not smp or smp.startswith("*") or o.get("trigger", "attack") in ("release", "release_key"):
            continue
        smp = (levels["control"].get("default_path", "") + smp).replace("\\", "/")
        f = os.path.normpath(os.path.join(root, smp))
        if not f.lower().endswith(".wav"):
            skipped += 1
            continue
        try:
            if "key" in o:
                lo = hi = sfz_note(o["key"])
            elif "lokey" in o or "hikey" in o:
                lo, hi = sfz_note(o.get("lokey", "0")), sfz_note(o.get("hikey", "127"))
            else:
                continue
            center = sfz_note(o["pitch_keycenter"]) if "pitch_keycenter" in o else lo
        except ValueError:
            continue
        seq_len = num(o, "seq_length", 1, int)
        rl, rh = num(o, "lorand", 0.0), num(o, "hirand", 1.0)
        z0 = {"file": f, "lo": num(o, "lovel", 1, int), "hi": num(o, "hivel", 127, int),
              "seq": num(o, "seq_position", 1, int) if seq_len > 1 else 0,
              "vol": num(o, "volume", 0.0), "pan": num(o, "pan", 0.0),
              "veltrack": num(o, "amp_veltrack", 100.0)}
        if (rl, rh) != (0.0, 1.0):
            z0["rand"] = [rl, rh]
        if "group" in o and o["group"] not in ("0", ""):
            z0["group"] = num(o, "group", 0, int)
        if "off_by" in o and o["off_by"] not in ("0", ""):
            z0["off_by"] = num(o, "off_by", 0, int)
        base_tune = num(o, "tune", 0.0) / 100.0 + num(o, "transpose", 0.0)
        kt = num(o, "pitch_keytrack", 100.0) / 100.0
        for n in range(max(0, lo), min(127, hi) + 1):
            z = dict(z0)
            t = base_tune + (n - center) * kt
            if abs(t) > 1e-6:
                z["tune"] = round(t, 4)
            notes.setdefault(n, []).append(z)
            if seq_len > 1:
                seq[n] = max(seq.get(n, 0), seq_len)
    return notes, seq, skipped


RR_RE = re.compile(r"(?:[ _\-.]|^)(?:rr|r|round[ _\-]?robin|var|alt)[ _\-]?0*(\d+)(?=[ _\-.]|$)", re.I)


def auto_zones(paths):
    """何個かの WAV を、1つの叩き方の強さ別・ラウンドロビン用に並べる。
    ファイル名の「rr2」「_r3」などで同じ強さの仲間を見分け、仲間の組を音の大きさの順に低い強さから割り当てる"""
    groups = {}
    for p in paths:
        stem = os.path.splitext(os.path.basename(p))[0]
        m = RR_RE.search(stem)
        key = (stem[:m.start()] + stem[m.end():]) if m else stem
        groups.setdefault(key, []).append(p)
    # rr の印がないファイルは、それぞれが別の強さとみなす
    def loud(p):
        x, sr = read_wav(p, max_sec=0.3)
        return float(np.sqrt(np.mean(x[: int(sr * 0.1)] ** 2)) + 1e-9)
    layers = sorted(groups.values(), key=lambda g: np.mean([loud(p) for p in g]))
    zones, nl = [], len(layers)
    seq_len = max(len(g) for g in layers)
    for i, g in enumerate(layers):
        lo = 1 + (127 * i) // nl
        hi = (127 * (i + 1)) // nl
        for j, p in enumerate(sorted(g)):
            zones.append({"file": p, "lo": lo, "hi": hi, "seq": (j + 1) if len(g) > 1 else 0,
                          "veltrack": 60 if nl > 1 else 100})
    return zones, (seq_len if seq_len > 1 else 0), nl


def zones_summary(sl):
    zs = sl.get("zones") or []
    layers = len({(z.get("lo", 1), z.get("hi", 127)) for z in zs})
    seq = int(sl.get("seq_len") or max([int(z.get("seq", 0)) for z in zs] + [0]))
    t = tr("%d ファイル・強さ %d 段") % (len(zs), layers)
    if seq > 1:
        t += tr("・%d 通り") % seq
    return t


class KitPainter:
    """ドラムキットの絵を numpy で描く。3倍の細かさで描いてから縮めて縁をなめらかにする。
    座標は横600×縦400の設計図の単位。光は左上から"""
    DW, DH = 600.0, 400.0

    def __init__(self, width, bg, ss=3):
        self.k = width / self.DW
        self.ss = ss
        self.W, self.H = int(round(width)), int(round(self.DH * self.k))
        self.Ws, self.Hs = self.W * ss, self.H * ss
        self.bg = self.c(bg)
        self.light = self.bg.mean() > 0.5
        self.img = np.ones((self.Hs, self.Ws, 3), np.float32) * self.bg
        self.rng = np.random.default_rng(11)

    @staticmethod
    def c(h):
        return np.array([int(h[i:i + 2], 16) / 255.0 for i in (1, 3, 5)], np.float32)

    def grid(self, x0, y0, x1, y1):
        f = self.k * self.ss
        px0, py0 = max(0, int(x0 * f) - 1), max(0, int(y0 * f) - 1)
        px1, py1 = min(self.Ws, int(x1 * f) + 2), min(self.Hs, int(y1 * f) + 2)
        if px1 <= px0 or py1 <= py0:
            return None, None, None
        xs = (np.arange(px0, px1) + 0.5) / f
        ys = (np.arange(py0, py1) + 0.5) / f
        X, Y = np.meshgrid(xs, ys)
        return (slice(py0, py1), slice(px0, px1)), X, Y

    def put(self, sl, mask, col, alpha=1.0):
        if sl is None:
            return
        m = mask.astype(np.float32) * alpha
        if not m.any():
            return
        col = np.asarray(col, np.float32)
        if col.ndim == 1:
            col = col[None, None, :]
        reg = self.img[sl]
        self.img[sl] = reg * (1 - m[..., None]) + np.clip(col, 0, 1.2) * m[..., None]

    def darken(self, cx, cy, rx, ry, a, soft=1.0):
        """やわらかい影"""
        sl, X, Y = self.grid(cx - rx, cy - ry, cx + rx, cy + ry)
        if sl is None:
            return
        r = np.sqrt(((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2)
        m = np.clip(1 - r, 0, 1) ** soft
        self.img[sl] *= (1 - a * m)[..., None]

    # ---- 金属 (クローム) は、まわりの景色が映り込んだ明暗の帯で見せる
    def env(self, t):
        """t: 面の向き (-1 左 … 0 正面 … 1 右)。左上の窓、暗い床、右の照り返し"""
        sky = 0.95 * np.exp(-((t + 0.55) / 0.18) ** 2)
        band = -0.35 * np.exp(-((t + 0.05) / 0.12) ** 2)
        rim = 0.45 * np.exp(-((t - 0.78) / 0.10) ** 2)
        base = 0.52 + 0.18 * (1 - np.abs(t))
        return np.clip(base + sky + band + rim, 0.05, 1.25)

    def chrome(self, v):
        g = np.asarray(v)[..., None]
        return g * np.array([0.93, 0.95, 1.0], np.float32)

    def segment(self, x0, y0, x1, y1, w, col=None, chrome=True):
        pad = w + 2
        sl, X, Y = self.grid(min(x0, x1) - pad, min(y0, y1) - pad, max(x0, x1) + pad, max(y0, y1) + pad)
        if sl is None:
            return
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy or 1e-9
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
        px, py = x0 + t * dx, y0 + t * dy
        d = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
        mask = d <= w / 2.0
        if chrome:
            nx, ny = -dy, dx
            nl = np.sqrt(nx * nx + ny * ny) or 1
            side = ((X - px) * nx + (Y - py) * ny) / nl / (w / 2.0 + 1e-9)
            if ny < 0:
                side = -side
            colr = self.chrome(self.env(np.clip(side, -1, 1)) * (0.85 if self.light else 1.0))
        else:
            colr = np.asarray(col, np.float32)
        self.put(sl, mask, colr)

    def ell(self, X, Y, cx, cy, rx, ry, rot=0.0):
        if rot:
            ca, sa = np.cos(rot), np.sin(rot)
            u, v = (X - cx) * ca + (Y - cy) * sa, -(X - cx) * sa + (Y - cy) * ca
        else:
            u, v = X - cx, Y - cy
        return u / rx, v / ry

    # ---- 胴
    def shell(self, cx, y0, y1, rx, ry, base, finish="lacquer"):
        sl, X, Y = self.grid(cx - rx, y0 - ry, cx + rx, y1 + ry)
        if sl is None:
            return
        body = (np.abs(X - cx) <= rx) & (Y >= y0) & (Y <= y1)
        bu, bv = self.ell(X, Y, cx, y1, rx, ry)
        mask = body | ((bu * bu + bv * bv <= 1) & (Y >= y1))
        t = np.clip((X - cx) / rx, -1, 1)
        nz = np.sqrt(np.clip(1 - t * t, 0, 1))
        h = np.clip((Y - y0) / max(1.0, y1 - y0), 0, 1)
        if finish == "chrome":
            v = self.env(t) * (0.9 + 0.1 * np.sin(h * 3.1))
            col = self.chrome(v)
        else:
            b = np.asarray(base, np.float32)
            diffuse = 0.18 + 0.82 * np.clip(0.55 * nz + 0.45 * (-t * 0.6 + 0.6), 0, 1)
            col = b[None, None, :] * diffuse[..., None]
            spec = 0.75 * np.exp(-((t + 0.42) / 0.07) ** 2) + 0.25 * np.exp(-((t + 0.42) / 0.25) ** 2)
            fres = 0.22 * np.clip(np.abs(t) - 0.75, 0, 1) / 0.25
            refl = 0.12 * np.exp(-((t - 0.6) / 0.08) ** 2)
            col = col + (spec + fres + refl)[..., None] * np.array([1.0, 0.97, 0.95])
            sp = self.rng.random(X.shape)
            spark = ((sp > 0.992) * (0.5 + 0.5 * nz))[..., None] * np.array([1.0, 0.8, 0.8]) * 0.55
            col = col + spark
        occl = 1 - 0.35 * np.exp(-h / 0.08) - 0.25 * np.exp(-(1 - h) / 0.10)      # 縁の近くは少し暗い
        col = col * occl[..., None]
        self.put(sl, mask, col)

    def hoop(self, cx, y, rx, ry, h=4.0):
        """金属のフープ (上か下)"""
        self.shell(cx, y, y + h, rx + 0.8, ry, None, finish="chrome")

    def lugs(self, cx, y0, y1, rx, n=6, frac=0.42):
        hh = (y1 - y0) * frac
        ym = (y0 + y1) / 2.0
        for i in range(n):
            th = -1.25 + 2.5 * i / (n - 1)
            x = cx + rx * np.sin(th)
            w = 3.6 * np.cos(th) + 1.0
            if np.cos(th) < 0.25:
                continue
            self.darken(x + 1.2, ym + 1.0, w * 0.9, hh * 0.55, 0.35)
            self.shell(x, ym - hh / 2, ym + hh / 2, w / 2, 1.2, None, finish="chrome")

    def head(self, cx, cy, rx, ry, coated=True, dot=False):
        sl, X, Y = self.grid(cx - rx - 1, cy - ry - 1, cx + rx + 1, cy + ry + 1)
        if sl is None:
            return
        u, v = self.ell(X, Y, cx, cy, rx, ry)
        r2 = u * u + v * v
        m = r2 <= 1
        base = np.array([0.93, 0.91, 0.86]) if coated else np.array([0.85, 0.86, 0.88])
        light = 0.80 + 0.18 * np.clip(-u * 0.5 - v * 0.6 + 0.5, 0, 1)
        collar = 1 - 0.22 * np.clip((r2 - 0.82) / 0.18, 0, 1)
        tex = 1 + (self.rng.random(X.shape) - 0.5) * 0.06
        col = base[None, None, :] * (light * collar * tex)[..., None]
        glare = 0.18 * np.exp(-(((u + 0.35) / 0.35) ** 2 + ((v + 0.45) / 0.25) ** 2))
        col = col + glare[..., None]
        self.put(sl, m, col)
        if dot:
            self.put(sl, (u / 0.16) ** 2 + (v / 0.16) ** 2 <= 1, base * 0.78)
        # フープの内側の縁
        ri = ((X - cx) / (rx - 3.0)) ** 2 + ((Y - cy) / max(1.0, ry - 1.4)) ** 2 > 1
        ring = m & ri
        ang = np.arctan2(v, u)
        rv = self.env(np.clip(np.cos(ang + 0.4) * 0.9, -1, 1))
        self.put(sl, ring, self.chrome(rv))

    def drum(self, cx, top, rx, body, ry, shellc, metal=False, dot=False):
        bot = top + body
        self.hoop(cx, bot - 4, rx, ry, 4)
        if metal:
            self.shell(cx, top + 3, bot - 4, rx, ry, None, finish="chrome")
        else:
            self.shell(cx, top + 3, bot - 4, rx, ry, self.c(shellc))
        self.lugs(cx, top + 3, bot - 4, rx * 0.97)
        self.hoop(cx, top - 1, rx, ry, 4)
        self.head(cx, top - 1, rx + 0.8, ry, dot=dot)

    # ---- シンバル
    def cymbal(self, cx, cy, rx, ry=None, rot=0.0, col="#c9a24f", china=False):
        ry = ry or rx * 0.26
        rr = max(rx, ry) + 3
        sl, X, Y = self.grid(cx - rr, cy - rr, cx + rr, cy + rr)
        if sl is None:
            return
        u0, v0 = self.ell(X, Y, cx, cy + 1.6, rx, ry, rot)
        self.put(sl, u0 * u0 + v0 * v0 <= 1, self.c(col) * 0.30)          # 縁の厚み
        u, v = self.ell(X, Y, cx, cy, rx, ry, rot)
        r = np.sqrt(u * u + v * v)
        m = r <= 1
        phi = np.arctan2(v, u)
        base = self.c(col)
        lathe = 0.5 + 0.5 * np.sin(r * 160.0 + 0.6 * np.sin(phi * 7))
        hammer = (self.rng.random(X.shape) - 0.5) * 0.10
        dome = 0.70 + 0.22 * np.clip(-v * 0.8 + 0.3, 0, 1)
        streak = (np.exp(-(np.sin(phi + 0.75) ** 2) / 0.020) * 0.95 +
                  np.exp(-(np.sin(phi - 0.9) ** 2) / 0.05) * 0.25) * np.clip(r * (1.08 - r) * 4.0, 0, 1)
        edge = 1 - 0.35 * np.clip((r - 0.86) / 0.14, 0, 1)
        lv = (dome + 0.12 * lathe + hammer) * edge
        colr = base[None, None, :] * lv[..., None] + streak[..., None] * np.array([1.0, 0.93, 0.75])
        if china:
            colr = colr * (1 - 0.45 * np.clip((r - 0.8) / 0.2, 0, 1))[..., None]
        self.put(sl, m, colr)
        bell = r <= 0.22
        bl = 0.85 + 0.45 * np.exp(-(((u + 0.05) / 0.07) ** 2 + ((v + 0.1) / 0.07) ** 2)) - 0.25 * np.clip(r / 0.22, 0, 1)
        self.put(sl, bell, base[None, None, :] * bl[..., None] * 1.05)
        self.put(sl, (r > 0.205) & (r <= 0.235), base * 0.5, 0.8)
        self.put(sl, (u / 0.03) ** 2 + (v / 0.05) ** 2 <= 1, np.array([0.1, 0.1, 0.12]))
        # フェルトとナット
        self.segment(cx, cy - 1, cx, cy - 8, 2.6)
        self.put(*self._disc(cx, cy - 2.2, 4.2, 1.6), np.array([0.55, 0.12, 0.12]))

    def _disc(self, cx, cy, rx, ry):
        sl, X, Y = self.grid(cx - rx, cy - ry, cx + rx, cy + ry)
        return sl, ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 <= 1

    # ---- スタンド
    def stand(self, x, ytop, floor, spread=26):
        base = floor - 30
        self.darken(x, floor + 1, spread * 1.3, 6, 0.45)
        self.segment(x, ytop, x, base, 3.0)
        mid = ytop + (base - ytop) * 0.55
        self.segment(x, mid - 1, x, mid + 6, 5.0)
        self.put(*self._disc(x - 3.5, mid + 2, 2.6, 1.6), np.array([0.25, 0.26, 0.28]))      # ネジ
        for dx, dy in ((-spread, 0), (spread, 0), (spread * 0.3, -10)):
            self.segment(x, base, x + dx, floor + dy, 2.6)
            self.segment(x, base + 12, x + dx * 0.55, floor + dy - (floor - base) * 0.1, 1.6)   # 補強
            self.put(*self._disc(x + dx, floor + dy, 2.8, 1.4), np.array([0.08, 0.08, 0.09]))   # ゴム足

    # ---- キック (正面)
    def kick(self, cx, cy, R, shellc, depth=26):
        sh = self.c(shellc)
        # 奥に伸びる胴の上側 (少し見下ろしているので、正面の円の上に三日月形に見える)
        d = depth * 0.42
        sl, X, Y = self.grid(cx - R, cy - R - d, cx + R, cy)
        back = (X - cx) ** 2 + (Y - (cy - d)) ** 2 <= R * R
        front = (X - cx) ** 2 + (Y - cy) ** 2 <= R * R
        band = back & ~front & (Y < cy)
        t = np.clip((X - cx) / R, -1, 1)
        nz = np.sqrt(np.clip(1 - t * t, 0, 1))
        col = sh[None, None, :] * (0.25 + 0.65 * nz)[..., None]
        col = col + (0.55 * np.exp(-((t + 0.4) / 0.08) ** 2))[..., None]
        self.put(sl, band, col)
        sl, X, Y = self.grid(cx - R, cy - R, cx + R, cy + R)
        r = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        ang = np.arctan2(Y - cy, X - cx)
        hoop = r <= R
        hs = 0.42 + 0.45 * np.clip(-np.cos(ang + 0.7) * 0.5 + 0.5, 0, 1)
        grain = 1 + 0.05 * np.sin(ang * 40 + r * 0.3)
        col = sh[None, None, :] * (hs * grain)[..., None]
        spec = 0.5 * np.exp(-((ang + 2.35) / 0.25) ** 2) * np.exp(-((r - (R - 5)) / 3.5) ** 2)
        self.put(sl, hoop, col + spec[..., None])
        self.put(sl, (r <= R - 9) & (r > R - 12), self.chrome(self.env(np.clip(np.cos(ang + 0.6), -1, 1))))
        face = r <= R - 12
        g = 0.055 + 0.07 * np.exp(-(((X - cx) + R * 0.32) ** 2 + ((Y - cy) + R * 0.38) ** 2) / (R * R * 0.16))
        tex = 1 + (self.rng.random(X.shape) - 0.5) * 0.15
        self.put(sl, face, np.stack([g, g, g * 1.08], -1) * tex[..., None])
        # 内側のミュートの影とポート穴
        px, py, pr = cx + R * 0.38, cy + R * 0.36, R * 0.13
        pm = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
        self.put(sl, pm <= pr, np.array([0.015, 0.015, 0.02]))
        self.put(sl, (pm <= pr) & (pm > pr - 1.8), self.chrome(self.env(np.clip(np.cos(np.arctan2(Y - py, X - px) + 0.6), -1, 1))))
        for i in range(10):
            a = i / 10.0 * 2 * np.pi + 0.31
            x0, y0 = cx + (R - 3) * np.cos(a), cy + (R - 3) * np.sin(a)
            x1, y1 = cx + (R - 16) * np.cos(a), cy + (R - 16) * np.sin(a)
            self.segment(x0, y0, x1, y1, 3.6)
            self.put(*self._disc(x1, y1, 2.2, 2.2), np.array([0.35, 0.36, 0.38]))

    def rug(self, cx, cy, rx, ry):
        sl, X, Y = self.grid(cx - rx, cy - ry, cx + rx, cy + ry)
        u, v = (X - cx) / rx, (Y - cy) / ry
        r = u * u + v * v
        m = r <= 1
        base = np.array([0.20, 0.17, 0.16]) if not self.light else np.array([0.55, 0.50, 0.47])
        tex = 1 + (self.rng.random(X.shape) - 0.5) * 0.25
        shade = 0.75 + 0.25 * (1 - r)
        self.put(sl, m, base[None, None, :] * (tex * shade)[..., None])
        self.put(sl, m & (r > 0.93), base * 0.6)

    def vignette(self):
        h, w = self.Hs, self.Ws
        yy, xx = np.mgrid[0:h, 0:w]
        d = ((xx / w - 0.5) ** 2 * 1.2 + (yy / h - 0.45) ** 2)
        self.img *= (1 - 0.25 * np.clip(d * 2.2, 0, 1))[..., None]

    def finish(self):
        ss = self.ss
        a = self.img.reshape(self.H, ss, self.W, ss, 3).mean(axis=(1, 3))
        a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
        rgba = np.concatenate([a, np.full((self.H, self.W, 1), 255, np.uint8)], 2)
        return [rgba[y].tobytes() for y in range(self.H)]


def kit_layout():
    """部位の位置 (設計図の単位)。描く順 (奥から手前)"""
    return [
        ("china", "cym", dict(cx=60, cy=58, rx=46, rot=0.10)),
        ("crash1", "cym", dict(cx=170, cy=64, rx=66, rot=0.12)),
        ("crash2", "cym", dict(cx=432, cy=60, rx=66, rot=-0.12)),
        ("splash", "cym", dict(cx=300, cy=92, rx=34, rot=0.0)),
        ("ride", "cym", dict(cx=530, cy=134, rx=62, rot=-0.08)),
        ("tom1", "drum", dict(cx=224, top=150, rx=34, body=34, ry=12)),
        ("tom2", "drum", dict(cx=300, top=140, rx=38, body=38, ry=13)),
        ("tom3", "drum", dict(cx=378, top=150, rx=40, body=40, ry=13)),
        ("floor2", "drum", dict(cx=546, top=246, rx=46, body=80, ry=15)),
        ("floor1", "drum", dict(cx=462, top=228, rx=50, body=86, ry=16)),
        ("kick", "kick", dict(cx=300, cy=294, R=86)),
        ("snare", "drum", dict(cx=150, top=238, rx=48, body=28, ry=16)),
        ("hihat", "hh", dict(cx=62, cy=162, rx=50)),
    ]


FLOOR_Y = 392


_KIT_IMG = {}


def render_kit(width, bg, realistic=False, extras=()):
    """キットの絵 (base64 の PNG) と、部位ごとのクリック範囲 (設計図の単位) を返す。
    ふだんはアイコン風。一度描いたものは覚えておき、画面を開き直すときはすぐ出す"""
    key = (width, bg, realistic, tuple((e["id"], e["type"], round(float(e["x"])), round(float(e["y"])))
                                       for e in extras))
    if key not in _KIT_IMG:
        if realistic:
            _KIT_IMG[key] = _render_kit(width, bg, "#7a1222")
        else:
            st = dict(KIT_STYLE)
            if KitPainter.c(bg).mean() > 0.5:       # 明るい背景では床の線を薄く
                st["floor"] = "#c5cad3"
            _KIT_IMG[key] = _render_kit_flat(width, bg, st, extras)
        if len(_KIT_IMG) > 12:              # 動かした分の古い絵は捨てる
            _KIT_IMG.pop(next(iter(_KIT_IMG)))
    return _KIT_IMG[key]


def _render_kit(width, bg, shell):
    import base64
    P = KitPainter(width, bg, ss=3 if width <= 700 else 2)      # 大きな画面では少し粗く (速さ優先)
    P.vignette()
    P.rug(300, FLOOR_Y - 4, 300, 26)
    lay = kit_layout()
    for pid, kind, g in lay:
        if kind == "cym" and pid not in ("ride", "china"):
            P.stand(g["cx"], g["cy"] + 3, FLOOR_Y - 4, 24)
    P.stand(22, 104, FLOOR_Y - 6, 16)            # チャイナはブームで横から
    P.segment(22, 106, 58, 62, 2.6)
    P.stand(530, 137, FLOOR_Y, 26)
    regions = {}
    for pid, kind, g in lay:
        if kind == "cym":
            P.cymbal(g["cx"], g["cy"], g["rx"], rot=g.get("rot", 0.0), china=(pid == "china"),
                     col="#b48238" if pid == "china" else "#caa24e")
            regions[pid] = ("ell", g["cx"], g["cy"], g["rx"], max(g["rx"] * 0.26 * 1.5, 14))
        elif kind == "drum":
            cx, top, rx, body, ry = g["cx"], g["top"], g["rx"], g["body"], g["ry"]
            if pid.startswith("tom"):       # キックに付けるホルダー
                P.segment(cx + (300 - cx) * 0.2, top + body + 2, 300 + (cx - 300) * 0.22, 218, 4.2)
            if pid.startswith("floor"):     # 3本脚と床の影
                P.darken(cx, FLOOR_Y - 2, rx * 1.2, 7, 0.5)
                for dx in (-rx * 0.9, rx * 0.9, rx * 0.3):
                    P.segment(cx + dx, top + body * 0.5, cx + dx * 1.15, FLOOR_Y - (6 if dx == rx * 0.3 else 0), 2.6)
            if pid == "snare":
                P.stand(cx, top + body + 6, FLOOR_Y, 24)
            P.drum(cx, top, rx, body, ry, shell, metal=(pid == "snare"), dot=(pid == "snare"))
            regions[pid] = ("rect", cx - rx, top - ry, cx + rx, top + body + ry)
        elif kind == "kick":
            cx, cy, R = g["cx"], g["cy"], g["R"]
            P.darken(cx, FLOOR_Y - 1, R * 1.1, 9, 0.55)
            for dx in (-R * 0.8, R * 0.8):
                P.segment(cx + dx, cy + R * 0.4, cx + dx * 1.28, FLOOR_Y, 2.8)
            P.kick(cx, cy, R, shell)
            P.segment(cx - 9, cy + R + 1, cx - 24, FLOOR_Y, 3.2)
            P.segment(cx + 9, cy + R + 1, cx + 24, FLOOR_Y, 3.2)
            regions[pid] = ("ell", cx, cy, R, R)
        elif kind == "hh":
            cx, cy, rx = g["cx"], g["cy"], g["rx"]
            P.stand(cx, cy - 12, FLOOR_Y, 26)
            P.cymbal(cx, cy + 7, rx, rx * 0.24)
            P.segment(cx, cy - 18, cx, cy + 4, 2.2)
            P.cymbal(cx, cy, rx, rx * 0.24)
            regions[pid] = ("ell", cx, cy + 3, rx, 16)
    rows = P.finish()
    png = _png_rgba(P.W, P.H, rows)
    return base64.b64encode(png).decode(), regions, P.k


class FlatKitPainter(KitPainter):
    """アイコン風: 平らな色面と、片側だけの陰。テクスチャや映り込みは描かない"""

    def __init__(self, width, bg, style, ss=3):
        super().__init__(width, bg, ss)
        self.st = style

    def col(self, key):
        return self.c(self.st[key])

    def seg(self, x0, y0, x1, y1, w, key="stand"):
        pad = w + 2
        sl, X, Y = self.grid(min(x0, x1) - pad, min(y0, y1) - pad, max(x0, x1) + pad, max(y0, y1) + pad)
        if sl is None:
            return
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy or 1e-9
        t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0, 1)
        d = np.sqrt((X - (x0 + t * dx)) ** 2 + (Y - (y0 + t * dy)) ** 2)
        self.put(sl, d <= w / 2.0, self.col(key))

    def two_tone(self, X, cx, rx, key):
        """左は明るく、右 1/3 は一段暗い (アイコンでよくある陰)"""
        base = self.col(key)
        dark = base * 0.78
        t = (X - cx) / rx
        return np.where((t > 0.38)[..., None], dark[None, None, :], base[None, None, :])

    def fdrum(self, cx, top, rx, body, ry, key="shell"):
        bot = top + body
        sl, X, Y = self.grid(cx - rx - 1, top - ry - 1, cx + rx + 1, bot + ry + 1)
        if sl is None:
            return
        inx = np.abs(X - cx) <= rx
        bottom = ((X - cx) / rx) ** 2 + ((Y - bot) / ry) ** 2 <= 1
        body_m = (inx & (Y >= top) & (Y <= bot)) | (bottom & (Y >= bot))
        self.put(sl, body_m, self.two_tone(X, cx, rx, key))
        hw = max(2.2, body * 0.09)
        curve = ry * np.sqrt(np.clip(1 - ((X - cx) / rx) ** 2, 0, 1))     # 手前に回り込む縁の丸み
        top_band = Y <= top + curve + hw
        bot_band = Y >= bot + curve - hw
        for band in (top_band, bot_band):
            self.put(sl, band & body_m, self.two_tone(X, cx, rx, "hoop"))
        # ラグ (縦の短い線)
        for th in (-0.9, -0.3, 0.3, 0.9):
            x = cx + rx * np.sin(th)
            self.seg(x, top + body * 0.32, x, top + body * 0.68, max(2.0, rx * 0.07), "lug")
        # ヘッド
        hm = ((X - cx) / rx) ** 2 + ((Y - top) / ry) ** 2 <= 1
        self.put(sl, hm, self.col("hoop"))
        hi = ((X - cx) / (rx - 2.6)) ** 2 + ((Y - top) / max(1.0, ry - 1.6)) ** 2 <= 1
        self.put(sl, hi, self.col("head"))

    def fcym(self, cx, cy, rx, ry=None, rot=0.0, key="cym"):
        ry = ry or rx * 0.24
        rr = max(rx, ry) + 2
        sl, X, Y = self.grid(cx - rr, cy - rr, cx + rr, cy + rr)
        if sl is None:
            return
        u, v = self.ell(X, Y, cx, cy + 1.6, rx, ry, rot)
        self.put(sl, u * u + v * v <= 1, self.col(key) * 0.62)            # 厚み
        u, v = self.ell(X, Y, cx, cy, rx, ry, rot)
        r = np.sqrt(u * u + v * v)
        self.put(sl, r <= 1, self.col(key))
        self.put(sl, (r <= 0.72) & (r > 0.66), self.col(key) * 0.86)      # 溝の線
        self.put(sl, (r <= 0.45) & (r > 0.40), self.col(key) * 0.86)
        self.put(sl, (v < -0.15) & (r <= 0.95) & (np.abs(u) < 0.55) & (r > 0.5), self.col(key) * 1.12)   # ツヤ
        self.put(sl, r <= 0.2, self.col(key) * 1.1)
        self.put(sl, r <= 0.05, self.col("stand"))

    def fstand(self, x, ytop, floor, spread=24):
        base = floor - 28
        self.seg(x, ytop, x, base, 3.0)
        for dx, dy in ((-spread, 0), (spread, 0)):
            self.seg(x, base, x + dx, floor + dy, 3.0)

    def fkick(self, cx, cy, R):
        sl, X, Y = self.grid(cx - R, cy - R, cx + R, cy + R)
        r = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2)
        self.put(sl, r <= R, self.two_tone(X, cx, R, "kickshell"))
        self.put(sl, r <= R - 8, self.col("kickhoop"))
        self.put(sl, r <= R - 11, self.col("kickhead"))
        self.put(sl, r <= R * 0.30, self.col("logo"))           # 中央のロゴ円 (無地)
        self.put(sl, r <= R * 0.30 - 3, self.col("kickhead"))
        for i in range(8):
            a = i / 8.0 * 2 * np.pi + np.pi / 8
            self.seg(cx + (R - 2) * np.cos(a), cy + (R - 2) * np.sin(a),
                     cx + (R - 13) * np.cos(a), cy + (R - 13) * np.sin(a), 3.2, "lug")


def _render_kit_flat(width, bg, style, extras=()):
    import base64
    P = FlatKitPainter(width, bg, style, ss=3 if width <= 700 else 2)
    lay = kit_layout()
    P.seg(30, FLOOR_Y, 570, FLOOR_Y, 2.0, "floor")
    for pid, kind, g in lay:
        if kind == "cym" and pid not in ("ride", "china"):
            P.fstand(g["cx"], g["cy"], FLOOR_Y, 22)
    P.fstand(22, 104, FLOOR_Y, 16)
    P.seg(22, 106, 58, 62, 3.0)
    P.fstand(530, 137, FLOOR_Y, 24)
    regions = {}
    for pid, kind, g in lay:
        if kind == "cym":
            P.fcym(g["cx"], g["cy"], g["rx"], rot=g.get("rot", 0.0))
            regions[pid] = ("ell", g["cx"], g["cy"], g["rx"], max(g["rx"] * 0.26 * 1.5, 14))
        elif kind == "drum":
            cx, top, rx, body, ry = g["cx"], g["top"], g["rx"], g["body"], g["ry"]
            if pid.startswith("tom"):
                P.seg(cx + (300 - cx) * 0.2, top + body + 2, 300 + (cx - 300) * 0.22, 218, 4.0)
            if pid.startswith("floor"):
                for dx in (-rx * 0.88, rx * 0.88):
                    P.seg(cx + dx, top + body * 0.5, cx + dx * 1.1, FLOOR_Y, 3.0)
            if pid == "snare":
                P.fstand(cx, top + body + 6, FLOOR_Y, 22)
            P.fdrum(cx, top, rx, body, ry, "snare" if pid == "snare" else "shell")
            regions[pid] = ("rect", cx - rx, top - ry, cx + rx, top + body + ry)
        elif kind == "kick":
            cx, cy, R = g["cx"], g["cy"], g["R"]
            for dx in (-R * 0.78, R * 0.78):
                P.seg(cx + dx, cy + R * 0.4, cx + dx * 1.25, FLOOR_Y, 3.0)
            P.fkick(cx, cy, R)
            regions[pid] = ("ell", cx, cy, R, R)
        elif kind == "hh":
            cx, cy, rx = g["cx"], g["cy"], g["rx"]
            P.fstand(cx, cy, FLOOR_Y, 24)
            P.fcym(cx, cy + 7, rx, rx * 0.22)
            P.fcym(cx, cy, rx, rx * 0.22)
            regions[pid] = ("ell", cx, cy + 3, rx, 16)
    for ex in extras:                   # 自分で足した部位 (手前に描く)
        regions[ex["id"]] = draw_extra_piece(P, ex)
    rows = P.finish()
    return base64.b64encode(_png_rgba(P.W, P.H, rows)).decode(), regions, P.k


EXTRA_TYPES = [("hihat", "ハイハット"), ("snare", "スネア"), ("kick", "キック"), ("tom", "タム"),
               ("cymbal", "シンバル"), ("perc", "パーカッション")]


def draw_extra_piece(P, ex):
    """足した部位を (x, y) を中心に描き、クリック範囲を返す"""
    t, x, y = ex["type"], float(ex["x"]), float(ex["y"])
    if t == "cymbal":
        rx = 58
        P.fstand(x, y, FLOOR_Y, 22)
        P.fcym(x, y, rx, rot=-0.06)
        return ("ell", x, y, rx, max(rx * 0.26 * 1.5, 14))
    if t == "hihat":
        rx = 46
        P.fstand(x, y, FLOOR_Y, 22)
        P.fcym(x, y + 7, rx, rx * 0.22)
        P.fcym(x, y, rx, rx * 0.22)
        return ("ell", x, y + 3, rx, 16)
    if t == "kick":
        R = 62
        cy = min(y, FLOOR_Y - R - 4)
        for dx in (-R * 0.78, R * 0.78):
            P.seg(x + dx, cy + R * 0.4, x + dx * 1.25, FLOOR_Y, 3.0)
        P.fkick(x, cy, R)
        return ("ell", x, cy, R, R)
    if t == "snare":
        rx, body, ry = 44, 26, 15
        top = y - body / 2
        P.fstand(x, top + body + 6, FLOOR_Y, 22)
        P.fdrum(x, top, rx, body, ry, "snare")
        return ("rect", x - rx, top - ry, x + rx, top + body + ry)
    if t == "tom":
        floor = y > 230             # 低い所に置いたらフロアタム (脚つき)
        rx, body, ry = (46, 80, 15) if floor else (36, 36, 12)
        top = y - body / 2
        if floor:
            for dx in (-rx * 0.88, rx * 0.88):
                P.seg(x + dx, top + body * 0.5, x + dx * 1.1, FLOOR_Y, 3.0)
        else:
            P.fstand(x, top + body + 4, FLOOR_Y, 20)
        P.fdrum(x, top, rx, body, ry, "shell")
        return ("rect", x - rx, top - ry, x + rx, top + body + ry)
    # パーカッション: カウベル風
    sl, X, Y = P.grid(x - 26, y - 22, x + 26, y + 22)
    if sl is not None:
        w = 12 + (Y - (y - 18)) / 36.0 * 10
        m = (np.abs(X - x) <= w) & (Y >= y - 18) & (Y <= y + 18)
        P.put(sl, m, P.two_tone(X, x, 22, "lug"))
        P.put(sl, m & (Y >= y + 13), P.col("hoop"))
    P.seg(x, y - 18, x, y - 26, 3.0)
    return ("rect", x - 24, y - 22, x + 24, y + 20)


KIT_STYLE = dict(shell="#3b404b", snare="#c9ced6", hoop="#ff8a3d", head="#f2efe8", lug="#9aa1ad",
                 cym="#e2b44a", stand="#8a919c", kickshell="#ff8a3d", kickhoop="#e8ebef",
                 kickhead="#2a2d34", logo="#ff8a3d", floor="#3a3f49")


def kit_hit(regions, x, y):
    """設計図の座標 (x, y) にある部位。手前 (あとで描いたもの) ほど優先"""
    for pid, sh in reversed(list(regions.items())):
        if sh[0] == "ell":
            _, cx, cy, rx, ry = sh
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                return pid
        else:
            _, x0, y0, x1, y1 = sh
            if x0 <= x <= x1 and y0 <= y <= y1:
                return pid
    return None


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

■ 曲の組み立て (曲メニュー)
  ルーラーで小節を選んで {m}G (または右クリック) →「パートにする」。イントロ、Aメロ、サビのように名前を付けます。
  「パターン → 変拍子パターン集」の形には、イントロ・Aメロ・Bメロ・サビ用がそれぞれ6つずつあります。
  「曲 → 曲の組み立て…」でパートを曲順に並べ、回数を決めると、曲を通して再生できます。
  「曲順どおりに再生・書き出し」がオンのあいだは、再生・MIDI書き出し・WAV書き出し・DAW へドラッグが曲順になります
  (パートの名前は MIDI のマーカーになります)。パートの小節を直すと、曲の中の同じパートが全部変わります。
  「並べ直す…」で、タイムラインを曲順どおりの小節に置き換えられます (元に戻せます)。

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
  内蔵ドラム音源 / MIDI出力 を切り替え。
  「キット…」(再生 → ドラムキット) で、キットの絵の部位ごとに自分の WAV を割り当てられます。
  叩き方ごと (スネアのヘッド・リム、ハイハットのクローズ・オープンなど) に音量・パン・音程も調整でき、
  絵を右クリック →「ここに部位を追加」で、タムやシンバルなどを絵に足して好きなノート番号で鳴らせます
  (足した部位はドラッグで動かせます)。「＋ 叩き方を追加」でその部位の音を増やせます。割り当てのない音は内蔵音源。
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
    # 表 (パターン集・曲の組み立て): clam は行の地が白なので、テーマの色にそろえる
    st.configure("Treeview", background=C_FIELD, fieldbackground=C_FIELD, foreground=C_TEXT)
    st.map("Treeview", background=[("selected", C_SELBG)], foreground=[("selected", C_TEXT)])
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
    st.configure("Box.TFrame", background=C_BAR, borderwidth=1, relief="solid", bordercolor=C_BORDER,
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


class KitWindow:
    """ドラムサンプラーの画面: キットの絵の部位をクリックし、叩き方ごとに WAV を割り当てる"""

    def __init__(self, app):
        self.app = app
        S = app.S
        self.top = top = tk.Toplevel(app.root, bg=C_BAR)
        top.title(tr("ドラムキット (サンプラー)"))
        top.transient(app.root)             # メイン画面の裏に隠れないようにする
        top.protocol("WM_DELETE_WINDOW", self.close)
        self.drag = None
        self.sel = None
        self.hover = None
        self.cards = []
        # 上の段: キット名と保存
        bar = ttk.Frame(top, padding=(int(10 * S), int(8 * S)))
        bar.pack(fill="x")
        ttk.Label(bar, text=tr("キット"), style="Dim.TLabel").pack(side="left", padx=(0, 6))
        self.name_var = tk.StringVar(value=app.kit.get("name", ""))
        ne = ttk.Entry(bar, textvariable=self.name_var, width=22, font=FONT)
        ne.pack(side="left")
        ne.bind("<KeyRelease>", lambda e: self.rename())
        for txt, cmd in ((tr("新規"), self.new), (tr("開く…"), self.open), (tr("保存"), self.save),
                         (tr("名前を付けて保存…"), self.save_as), (tr("SFZ を読み込む…"), self.import_sfz)):
            ttk.Button(bar, text=txt, command=cmd, takefocus=0).pack(side="left", padx=(6, 0))
        self.out_note = ttk.Frame(bar)
        self.out_note.pack(side="right")
        tk.Frame(top, bg=C_SEP, height=1).pack(fill="x")
        body = ttk.Frame(top)
        body.pack(fill="both", expand=True)
        # 左: キットの絵
        left = ttk.Frame(body, padding=(int(8 * S), int(8 * S)))
        left.pack(side="left", fill="y")
        self.imgw = int(560 * S)
        b64, self.regions, self.k = render_kit(self.imgw, C_PANEL, extras=app.kit.get("pieces", []))
        self.img = tk.PhotoImage(master=top, data=b64)
        self.cv = tk.Canvas(left, width=self.img.width(), height=self.img.height(), bg=C_PANEL,
                            highlightthickness=0, bd=0)
        self.cv.pack()
        self.img_item = self.cv.create_image(0, 0, anchor="nw", image=self.img)
        self.cv.bind("<Motion>", self.on_motion)
        self.cv.bind("<Leave>", lambda e: self.set_hover(None))
        self.cv.bind("<ButtonPress-1>", self.on_click)
        self.cv.bind("<B1-Motion>", self.on_drag)
        self.cv.bind("<ButtonRelease-1>", self.on_release)
        for b in ((2, 3) if IS_MAC else (3,)):
            self.cv.bind("<ButtonPress-%d>" % b, self.on_menu)
        lb = ttk.Frame(left)
        lb.pack(fill="x", pady=(int(6 * S), 0))
        ttk.Button(lb, text=tr("パーカッション・その他…"), takefocus=0,
                   command=lambda: self.select("perc")).pack(side="left")
        ttk.Label(lb, text=tr("クリックで選択・試聴 / 右クリックで部位を追加"), style="Dim.TLabel").pack(side="right")
        tk.Frame(body, bg=C_SEP, width=1).pack(side="left", fill="y")
        # 右: 選んだ部位の割り当て
        right = ttk.Frame(body, padding=(int(10 * S), int(8 * S)))
        right.pack(side="left", fill="both", expand=True)
        self.title_lbl = tk.Label(right, text="", bg=C_BAR, fg=C_TEXT, font=FONTL, anchor="w")
        self.title_lbl.pack(fill="x")
        holder = ttk.Frame(right)
        holder.pack(fill="both", expand=True, pady=(int(6 * S), 0))
        self.lc = tk.Canvas(holder, bg=C_BAR, highlightthickness=0, bd=0, width=int(330 * S),
                            height=self.img.height() - int(40 * S), yscrollincrement=int(24 * S))
        sb = ttk.Scrollbar(holder, orient="vertical", command=self.lc.yview)
        self.lc.configure(yscrollcommand=sb.set)
        self.lc.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.inner = ttk.Frame(self.lc)
        self.inner_id = self.lc.create_window(0, 0, anchor="nw", window=self.inner)
        self.inner.bind("<Configure>", lambda e: self.lc.configure(scrollregion=self.lc.bbox("all")))
        self.lc.bind("<Configure>", lambda e: self.lc.itemconfigure(self.inner_id, width=e.width))   # カードを横いっぱいに
        ttk.Button(right, text=tr("＋ 叩き方を追加…"), takefocus=0, command=self.add_slot).pack(
            anchor="w", pady=(int(6 * S), 0))
        # このウィンドウの中のホイールは、右の一覧を上下にスクロールする
        for ev in ("<MouseWheel>", "<Shift-MouseWheel>"):
            top.bind(ev, self.on_wheel)
        top.bind("<Button-4>", lambda e: self.scroll(-1))
        top.bind("<Button-5>", lambda e: self.scroll(1))
        self.update_out_note()
        self.select("snare")

    # ---- スクロール
    def scroll(self, d):
        self.lc.yview_scroll(d, "units")
        return "break"

    def on_wheel(self, e):
        d = e.delta
        if not d:
            return "break"
        if IS_WIN:
            d = d / 120.0
        return self.scroll(-1 if d > 0 else 1)

    # ---- 部位の追加・移動・削除 (右クリック)
    def extras(self):
        return self.app.kit.setdefault("pieces", [])

    def extra(self, pid):
        return next((p for p in self.extras() if p["id"] == pid), None)

    def redraw_image(self):
        b64, self.regions, self.k = render_kit(self.imgw, C_PANEL, extras=self.extras())
        self.img = tk.PhotoImage(master=self.top, data=b64)
        self.cv.itemconfigure(self.img_item, image=self.img)
        self.draw_marks()

    def on_menu(self, e):
        x, y = self.to_design(e)
        pid = kit_hit(self.regions, x, y)
        m = tk.Menu(self.top, tearoff=0)
        add = tk.Menu(m, tearoff=0)
        for t, lab in EXTRA_TYPES:
            add.add_command(label=tr(lab), command=lambda t=t: self.add_piece(t, x, y))
        m.add_cascade(label=tr("ここに部位を追加"), menu=add)
        if pid:
            m.add_separator()
            m.add_command(label=tr("「%s」に叩き方を追加…") % self.piece_name(pid),
                          command=lambda: (self.select(pid), self.add_slot()))
            if self.extra(pid):
                m.add_command(label=tr("「%s」を削除") % self.piece_name(pid), command=lambda: self.remove_piece(pid))
        m.tk_popup(e.x_root, e.y_root)

    def free_note(self):
        used = set()
        for _, _, arts in KIT_PIECES:
            used.update(n for n, _ in arts)
        for lst in self.app.kit.get("extra", {}).values():
            used.update(int(n) for n, _ in lst)
        for n in list(range(27, 35)) + list(range(57, 128)) + list(range(0, 27)):
            if n not in used:
                return n
        return 0

    def add_piece(self, t, x, y):
        kit = self.app.kit
        lab0 = tr(dict(EXTRA_TYPES)[t])
        k = 2 + sum(1 for p in self.extras() if p["type"] == t)
        name = simpledialog.askstring(APP, tr("部位の名前"), initialvalue="%s %d" % (lab0, k), parent=self.top)
        if not name:
            return
        n = simpledialog.askinteger(APP, tr("この部位で鳴らすノート番号 (0〜127)\nメイン画面にこの番号の行が加わります"),
                                    initialvalue=self.free_note(), minvalue=0, maxvalue=127, parent=self.top)
        if n is None:
            return
        owner = kit_piece_of(kit, n)
        if owner:
            messagebox.showinfo(APP, tr("ノート %d はもう「%s」で使っています") % (n, self.piece_name(owner)),
                                parent=self.top)
            return
        pid = "x%d" % (max([int(p["id"][1:]) for p in self.extras()] + [0]) + 1)
        self.extras().append({"id": pid, "type": t, "x": round(x), "y": round(y), "label": name.strip()})
        kit.setdefault("extra", {})[pid] = [[n, name.strip()]]
        self.app.kit_new_row(n, name.strip())
        self.app.kit_changed(n, reload=False)
        self.redraw_image()
        self.select(pid)

    def remove_piece(self, pid):
        if not messagebox.askyesno(APP, tr("「%s」を削除しますか?\n(割り当てた音の設定も消えます。打ち込んだノートは残ります)")
                                   % self.piece_name(pid), parent=self.top):
            return
        kit = self.app.kit
        kit["pieces"] = [p for p in self.extras() if p["id"] != pid]
        for n, _ in kit.get("extra", {}).pop(pid, []):
            kit.get("slots", {}).pop(str(n), None)
            self.app.kit_changed(int(n), reload=True)
        if self.sel == pid:
            self.sel = "snare"
        self.redraw_image()
        self.select(self.sel)

    def on_drag(self, e):
        d = self.drag
        if not d:
            return
        x, y = self.to_design(e)
        if not d["moved"] and abs(x - d["x"]) + abs(y - d["y"]) < 4:
            return
        d["moved"] = True
        ex = self.extra(d["pid"])
        sc = self.shape_coords(d["pid"])
        if ex is None or not sc:
            return
        dx, dy = (x - d["x"]) * self.k, (y - d["y"]) * self.k
        self.cv.delete("drag")
        c = sc[1]
        mk = self.cv.create_oval if sc[0] == "oval" else self.cv.create_rectangle
        mk(c[0] + dx, c[1] + dy, c[2] + dx, c[3] + dy, outline=C_ACC, width=2, dash=(4, 3), tags="drag")
        self.cv.config(cursor="fleur")

    def on_release(self, e):
        d, self.drag = self.drag, None
        self.cv.delete("drag")
        if not d or not d["moved"]:
            return
        self.cv.config(cursor="")
        ex = self.extra(d["pid"])
        if ex is None:
            return
        x, y = self.to_design(e)
        ex["x"] = round(min(590, max(10, ex["x"] + x - d["x"])))
        ex["y"] = round(min(FLOOR_Y - 10, max(20, ex["y"] + y - d["y"])))
        self.app.kit_changed(None, reload=False)
        self.redraw_image()

    # ---- 出力が内蔵音源でないときの案内
    def update_out_note(self):
        for w in self.out_note.winfo_children():
            w.destroy()
        if self.app.out[0] != "synth":
            ttk.Label(self.out_note, text=tr("今は MIDI 出力です"), style="Dim.TLabel").pack(side="left", padx=(0, 6))
            ttk.Button(self.out_note, text=tr("内蔵ドラム音源に切り替える"), takefocus=0,
                       command=self.use_synth).pack(side="left")

    def use_synth(self):
        self.app.set_output(("synth",))
        self.update_out_note()

    # ---- 絵の操作
    def to_design(self, e):
        return e.x / self.k, e.y / self.k

    def shape_coords(self, pid):
        sh = self.regions.get(pid)
        if not sh:
            return None
        k = self.k
        if sh[0] == "ell":
            _, cx, cy, rx, ry = sh
            return "oval", ((cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k)
        _, x0, y0, x1, y1 = sh
        return "rect", (x0 * k, y0 * k, x1 * k, y1 * k)

    def draw_marks(self):
        cv = self.cv
        cv.delete("mark")
        for pid, col, w, tag in ((self.hover, C_TEXT, 1, "mark"), (self.sel, C_ACC, 2, "mark")):
            sc = self.shape_coords(pid) if pid else None
            if not sc:
                continue
            kind, c = sc
            if kind == "oval":
                cv.create_oval(*c, outline=col, width=w, tags=tag)
            else:
                cv.create_rectangle(*c, outline=col, width=w, tags=tag)
        if self.hover and self.hover != self.sel:
            sc = self.shape_coords(self.hover)
            if sc:
                x = (sc[1][0] + sc[1][2]) / 2
                y = max(10, sc[1][1] - 9)
                cv.create_text(x, y, text=self.piece_name(self.hover), fill=C_TEXT, font=FONTB, tags="mark")

    def set_hover(self, pid):
        if pid != self.hover:
            self.hover = pid
            self.cv.config(cursor="hand2" if pid else "")
            self.draw_marks()

    def on_motion(self, e):
        self.set_hover(kit_hit(self.regions, *self.to_design(e)))

    def on_click(self, e):
        x, y = self.to_design(e)
        pid = kit_hit(self.regions, x, y)
        self.drag = {"pid": pid, "x": x, "y": y, "moved": False} if pid and self.extra(pid) else None
        if pid:
            self.select(pid)
            slots = kit_piece_slots(self.app.kit, pid)
            if slots:
                self.app.kit_audition(slots[0][0])

    def flash(self, note):
        """音が鳴った部位を一瞬光らせる"""
        pid = kit_piece_of(self.app.kit, note)
        sc = self.shape_coords(pid) if pid else None
        if not sc:
            return
        kind, c = sc
        mk = self.cv.create_oval if kind == "oval" else self.cv.create_rectangle
        i = mk(*c, outline=C_CURSOR, width=3)
        self.cv.after(140, lambda: self.cv.delete(i))

    def piece_name(self, pid):
        ex = self.extra(pid)
        if ex:
            return ex.get("label") or pid
        return tr(dict((p[0], p[1]) for p in KIT_PIECES).get(pid, pid))

    # ---- 右側のカード
    def select(self, pid):
        self.sel = pid
        self.title_lbl.config(text=self.piece_name(pid))
        self.draw_marks()
        self.build_cards()

    def build_cards(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.cards = []
        S = self.app.S
        for n, lab, extra in kit_piece_slots(self.app.kit, self.sel):
            self.cards.append(self.card(self.inner, n, lab, extra))
        self.lc.yview_moveto(0)

    def slot(self, n, create=False):
        sl = self.app.kit.setdefault("slots", {}).get(str(n))
        if sl is None and create:
            sl = self.app.kit["slots"][str(n)] = {"vol": 0, "pan": 0, "tune": 0}
        return sl

    def card(self, parent, n, lab, extra):
        S = self.app.S
        f = ttk.Frame(parent, style="Box.TFrame", padding=(int(8 * S), int(6 * S)))
        f.pack(fill="x", pady=(0, int(6 * S)))
        sl = self.slot(n) or {}
        r1 = ttk.Frame(f)
        r1.pack(fill="x")
        tk.Label(r1, text=lab, bg=C_BAR, fg=C_TEXT, font=FONTB).pack(side="left")
        tk.Label(r1, text="  %d" % n, bg=C_BAR, fg=C_DIM, font=FONT).pack(side="left")
        if extra:
            ttk.Button(r1, text="×", width=2, takefocus=0,
                       command=lambda: self.remove_slot(n)).pack(side="right", padx=(4, 0))
        ttk.Button(r1, text="▶", width=2, takefocus=0,
                   command=lambda: self.app.kit_audition(n)).pack(side="right")
        r2 = ttk.Frame(f)
        r2.pack(fill="x", pady=(int(3 * S), 0))
        fn = sl.get("file") or bool(sl.get("zones"))
        err = self.app.kit_error(n)
        if sl.get("zones"):
            txt = zones_summary(sl)
        else:
            txt = os.path.basename(sl["file"]) if sl.get("file") else tr("内蔵音源")
        if err:
            txt = tr("読み込めません: ") + (err if sl.get("zones") else txt)
        lbl = tk.Label(r2, text=txt, bg=C_BAR, fg=("#d9534f" if err else (C_ACC if fn else C_DIM)), font=FONT,
                       anchor="w")
        lbl.pack(side="left", fill="x", expand=True)
        if sl.get("zones"):
            Tooltip(lbl, "\n".join(os.path.basename(z["file"]) for z in sl["zones"][:12]) +
                    ("\n…" if len(sl["zones"]) > 12 else ""))
        if fn:
            ttk.Button(r2, text=tr("外す"), takefocus=0,
                       command=lambda: self.set_file(n, None)).pack(side="right", padx=(4, 0))
        ttk.Button(r2, text=tr("読み込み…"), takefocus=0,
                   command=lambda: self.pick_file(n)).pack(side="right")

        def row(label, lo, hi, key, fmt):
            r = ttk.Frame(f)
            r.pack(fill="x", pady=(int(3 * S), 0))
            tk.Label(r, text=label, bg=C_BAR, fg=C_DIM, font=FONT, width=4, anchor="w").pack(side="left")
            var = tk.DoubleVar(value=float(sl.get(key, 0)))
            val = tk.Label(r, text=fmt(var.get()), bg=C_BAR, fg=C_TEXT, font=FONT, width=5, anchor="e")

            def changed(v=None):
                x = round(float(var.get()))
                val.config(text=fmt(x))
                self.set_param(n, key, x)
            sc = ttk.Scale(r, from_=lo, to=hi, variable=var, command=changed, takefocus=0)
            sc.pack(side="left", fill="x", expand=True, padx=(4, 4))
            val.pack(side="left")
            sc.bind("<Double-Button-1>", lambda e: (var.set(0), changed()))     # ダブルクリックで 0 に戻す
        row(tr("音量"), -24, 12, "vol", lambda x: "%+d dB" % x if x else "0 dB")
        row(tr("パン"), -100, 100, "pan", lambda x: ("L%d" % -x) if x < 0 else ("R%d" % x if x > 0 else "C"))
        row(tr("音程"), -12, 12, "tune", lambda x: "%+d" % x if x else "0")
        return f

    # ---- 値の変更
    def set_param(self, n, key, x):
        sl = self.slot(n, create=True)
        if sl.get(key) == x:
            return
        sl[key] = x
        self.app.kit_changed(n, reload=(key == "tune"))

    def pick_file(self, n):
        ps = filedialog.askopenfilenames(parent=self.top, title=tr("サンプルを選択 (複数選ぶと、強さ別・ラウンドロビンになります)"),
                                         filetypes=[(tr("WAV ファイル"), "*.wav *.WAV"), (tr("すべて"), "*.*")])
        ps = list(ps or [])
        if not ps:
            return
        try:
            for p in ps:
                read_wav(p, max_sec=0.1)
        except Exception as e:
            messagebox.showerror(APP, tr("読み込めませんでした:\n%s") % e, parent=self.top)
            return
        if len(ps) == 1:
            self.set_file(n, ps[0])
        else:
            zones, seq_len, nl = auto_zones(ps)
            sl = self.slot(n, create=True)
            sl.pop("file", None)
            sl["zones"] = zones
            if seq_len:
                sl["seq_len"] = seq_len
            else:
                sl.pop("seq_len", None)
            self.app.kit_changed(n, reload=True)
            self.build_cards()
            self.app.status(tr("%d 個のファイルを、強さ %d 段に分けて割り当てました") % (len(ps), nl))
        self.app.kit_audition(n)

    def set_file(self, n, p):
        sl = self.slot(n, create=True)
        sl.pop("zones", None)
        sl.pop("seq_len", None)
        if p:
            sl["file"] = p
        else:
            sl.pop("file", None)
        self.app.kit_changed(n, reload=True)
        self.build_cards()

    def import_sfz(self):
        p = filedialog.askopenfilename(parent=self.top, title=tr("SFZ を読み込む"),
                                       filetypes=[(tr("SFZ ファイル"), "*.sfz *.SFZ"), (tr("すべて"), "*.*")])
        if p:
            self.app.import_sfz(p)

    def add_slot(self):
        kit = self.app.kit
        n = simpledialog.askinteger(APP, tr("追加する音のノート番号 (0〜127)\n例: 2つ目のスネアなら 40、カウベルなら 56"),
                                    parent=self.top, minvalue=0, maxvalue=127)
        if n is None:
            return
        owner = kit_piece_of(kit, n)
        if owner:
            messagebox.showinfo(APP, tr("ノート %d はもう「%s」で使っています") % (n, self.piece_name(owner)),
                                parent=self.top)
            return
        lab = simpledialog.askstring(APP, tr("名前"), initialvalue=nname(n), parent=self.top)
        if lab is None:
            return
        kit.setdefault("extra", {}).setdefault(self.sel, []).append([n, lab.strip() or nname(n)])
        self.app.kit_changed(n, reload=False)
        self.build_cards()

    def remove_slot(self, n):
        if not messagebox.askyesno(APP, tr("この割り当てを消しますか?"), parent=self.top):
            return
        kit = self.app.kit
        lst = kit.get("extra", {}).get(self.sel, [])
        kit["extra"][self.sel] = [x for x in lst if int(x[0]) != n]
        kit.get("slots", {}).pop(str(n), None)
        self.app.kit_changed(n, reload=True)
        self.build_cards()

    def rename(self):
        self.app.kit["name"] = self.name_var.get().strip() or tr("マイキット")
        self.app.kit_changed(None, reload=False)

    # ---- キットのファイル
    def new(self):
        if not messagebox.askyesno(APP, tr("今のキットの割り当てを消して、新しいキットにしますか?"), parent=self.top):
            return
        self.app.set_kit(new_kit(), None)

    def open(self):
        p = filedialog.askopenfilename(parent=self.top, title=tr("キットを開く"),
                                       filetypes=[(tr("Tsucchi キット"), "*" + KIT_EXT), (tr("すべて"), "*.*")])
        if p:
            self.app.open_kit(p)

    def save(self):
        if self.app.kit_path:
            self.app.save_kit(self.app.kit_path)
        else:
            self.save_as()

    def save_as(self):
        p = filedialog.asksaveasfilename(parent=self.top, defaultextension=KIT_EXT,
                                         initialfile=self.app.kit.get("name", "kit") + KIT_EXT,
                                         filetypes=[(tr("Tsucchi キット"), "*" + KIT_EXT)])
        if p:
            self.app.save_kit(p)

    def refresh(self):
        self.name_var.set(self.app.kit.get("name", ""))
        self.update_out_note()
        self.redraw_image()
        if self.sel and self.sel.startswith("x") and not self.extra(self.sel):
            self.sel = "snare"
        self.select(self.sel or "snare")

    def close(self):
        self.app.kit_win = None
        self.top.destroy()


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
        self.kit = self.cfg.get("kit") or new_kit()          # ドラムサンプラーのキット
        if self.kit.get("name") in ("マイキット", "My Kit"):      # 既定の名前は今の言語で
            self.kit["name"] = tr("マイキット")
        self.kit.setdefault("slots", {})
        self.kit.setdefault("extra", {})
        self.kit_path = self.cfg.get("kit_path")
        self.kit_win = None
        self._kit_save_after = None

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
        self.song_pos = 0           # 曲順で再生するときの開始位置 (曲順に並べた後の tick)
        self._flat_tick = 0.0       # 曲順で再生中の、並べた後の再生位置
        self.play_view = None       # 曲順で再生中の ArrangedSong
        self.arr_win = None         # 曲の組み立てウィンドウ
        self._vol_save = None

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
        self.out = ("none",)        # ("synth",) / ("midi", key) / ("none",)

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
        g_vol = G()
        vl = ttk.Label(g_vol, text=tr("音量"), style="Dim.TLabel")
        vl.pack(side="left", padx=(0, 6))
        self.vol_var = tk.DoubleVar(value=self.cfg.get("volume", 100))
        sc = ttk.Scale(g_vol, from_=0, to=120, length=int(90 * self.S), variable=self.vol_var,
                       command=lambda v: self.on_volume(), takefocus=0)
        sc.pack(side="left")
        self.vol_lbl = ttk.Label(g_vol, width=5)
        self.vol_lbl.pack(side="left", padx=(6, 0))
        for w in (vl, sc, self.vol_lbl):
            Tooltip(w, tr("再生と試聴の音量 (内蔵ドラム音源)。ダブルクリックで100%に戻す。WAV 書き出しには影響しません"))
            w.bind("<Double-Button-1>", lambda e: (self.vol_var.set(100), self.on_volume()))
        self.on_volume(save=False)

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
        b = ttk.Button(g_out, text=tr("キット…"), takefocus=0, command=self.open_kit_window)
        b.pack(side="left", padx=(6, 0))
        Tooltip(b, tr("ドラムキット (サンプラー): 部位ごとに WAV を割り当てる"))
        g_kit = g_out
        lbl(g_kit, tr("GMキット"))
        self.kit_var = tk.StringVar()
        combo(g_kit, self.kit_var, ["%s (%d)" % k for k in KITS], 12, self.on_kit)
        tk.Frame(vb, width=1, height=int(18 * self.S), bg=C_BORDER).pack(side="right", padx=int(10 * self.S))
        self.dnd_btn = ttk.Button(vb, text="⇲ " + tr("DAW へドラッグ"), takefocus=0, command=self.dnd_click)
        self.dnd_btn.pack(side="right")
        Tooltip(self.dnd_btn, tr("ここから DAW のトラックへドラッグすると、曲全体が MIDI で入ります (テンポと拍子の変化も)"))
        self.dnd_ok = self.setup_dnd(self.dnd_btn)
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
                "o": self.open_file, "n": self.new, "e": self.export_mid, "f": self.fill_dialog,
                "g": self.make_section}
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
        pm = tk.Menu(m, tearoff=0)
        pm.add_command(label=tr("変拍子パターン集…"), command=self.pattern_dialog)
        pm.add_command(label=tr("フィルを作る…"), accelerator=MODL + "F", command=self.fill_dialog)
        m.add_cascade(label=tr("パターン"), menu=pm)
        sm = tk.Menu(m, tearoff=0)
        self.song_mode_var = tk.BooleanVar(value=False)
        sm.add_command(label=tr("曲の組み立て…"), command=self.arrange_window)
        sm.add_command(label=tr("選択した小節をパートにする…"), accelerator=MODL + "G", command=self.make_section)
        sm.add_checkbutton(label=tr("曲順どおりに再生・書き出し"), variable=self.song_mode_var,
                           command=self.on_song_mode)
        sm.add_separator()
        sm.add_command(label=tr("曲順どおりに小節を並べ直す…"), command=self.bake_order)
        m.add_cascade(label=tr("曲"), menu=sm)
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
        p.add_command(label=tr("ドラムキット (サンプラー)…"), command=self.open_kit_window)
        self.min_menu = tk.Menu(p, tearoff=0, postcommand=self.fill_min_menu)
        p.add_cascade(label=tr("MIDI入力"), menu=self.min_menu)
        self.adev_menu = tk.Menu(p, tearoff=0, postcommand=self.fill_adev_menu)
        p.add_cascade(label=tr("オーディオ出力デバイス"), menu=self.adev_menu)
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
        self._tapsnd_var = tk.BooleanVar(value=self.cfg.get("tap_sound", True))
        v.add_checkbutton(label=tr("タップ拍子で確認音を鳴らす"), variable=self._tapsnd_var,
                          command=self.save_tap_sound)
        v.add_separator()
        self._lang_var = tk.StringVar(value=LANG)
        v.add_radiobutton(label=tr("日本語"), value="ja", variable=self._lang_var,
                          command=lambda: self.set_pref("lang", self._lang_var.get()))
        v.add_radiobutton(label="English", value="en", variable=self._lang_var,
                          command=lambda: self.set_pref("lang", self._lang_var.get()))
        m.add_cascade(label=tr("設定"), menu=v)
        w = tk.Menu(m, tearoff=0, name="window") if IS_MAC else tk.Menu(m, tearoff=0)
        w.add_command(label=tr("メイン画面"), command=self.show_main)
        w.add_command(label=tr("ドラムキット (サンプラー)"), command=self.open_kit_window)
        m.add_cascade(label=tr("ウィンドウ"), menu=w)
        h = tk.Menu(m, tearoff=0)
        h.add_command(label=tr("操作方法"), command=self.show_help)
        h.add_command(label=tr("音源の準備 (インストール状況)"), command=self.show_deps)
        h.add_separator()
        h.add_command(label=tr("ライセンス情報"), command=self.show_licenses)
        h.add_command(label=tr("%s について") % APP, command=lambda: messagebox.showinfo(
            APP, tr("%s — %s\n\nドラムトラック専用の MIDI シーケンサー\nhttps://github.com/mackie1985/Drumseq") % (APP, APP_SUB)
            + "\n\nVersion %s\nCopyright (c) 2026 Studio Doreddo" % APP_VERSION))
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
        if hasattr(self, "song_mode_var"):
            self.song_mode_var.set(bool(self.song.song_mode))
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
        if out[0] == "synth":
            if not self.ensure_engine():
                if not quiet:
                    messagebox.showwarning(APP, tr("内蔵音源には numpy と sounddevice が必要です。\n\npip install numpy sounddevice"))
                return False
            if self.midi.is_open():
                self.midi.close()
            self.engine.instr = self.make_instr(self.engine.sr)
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
        if self.kit_win:
            self.kit_win.update_out_note()
        self.cfg["output"] = out[0]
        save_config(self.cfg)
        self.update_out_label()
        return True

    # ------------------------------------------------ ドラムサンプラー
    def make_instr(self, sr):
        # 同梱キットで鳴らす (読めないときだけ、計算で作る簡単な音)。テストでは real_drums=False で速くする
        return SampleKit(sr, self.kit, model=self.cfg.get("real_drums", True))

    def sample_kit(self):
        e = self.engine
        return e.instr if e is not None and isinstance(e.instr, SampleKit) else None

    def kit_error(self, n):
        sk = self.sample_kit()
        return sk.errors.get(n) if sk else None

    def kit_changed(self, n, reload=True):
        sk = self.sample_kit()
        if sk is not None:
            sk.kit = self.kit
            if n is not None and reload:
                sk.load_slot(n)
        self.update_out_label()
        if self._kit_save_after:                 # 少し待ってから設定に保存
            self.root.after_cancel(self._kit_save_after)
        self._kit_save_after = self.root.after(600, self._kit_save_cfg)

    def _kit_save_cfg(self):
        self._kit_save_after = None
        self.cfg["kit"] = self.kit
        self.cfg["kit_path"] = self.kit_path
        save_config(self.cfg)

    def kit_audition(self, n, v=100):
        if self.out[0] == "synth" and self.engine:
            self.engine.preview(n, v)
        else:
            self.status(tr("キットの音は「内蔵ドラム音源」を選んでいるときに鳴ります"))
        if self.kit_win:
            self.kit_win.flash(n)

    def set_kit(self, kit, path):
        kit.setdefault("slots", {})
        kit.setdefault("extra", {})
        self.kit, self.kit_path = kit, path
        if self.engine is not None and self.out[0] == "synth":
            self.engine.instr = self.make_instr(self.engine.sr)
        self._kit_save_cfg()
        self.update_out_label()
        if self.kit_win:
            self.kit_win.refresh()

    def open_kit_window(self):
        if self.kit_win:
            self.kit_win.top.deiconify()
            self.kit_win.top.lift()
            self.kit_win.top.focus_force()
            return
        self.kit_win = KitWindow(self)

    def kit_new_row(self, n, name):
        """足した部位のノートを、メイン画面の行に加える"""
        s = self.song
        if n not in s.rows:
            self.push_undo()
            s.rows.append(n)
        if not (n in JP or n in GM) or s.row_name(n) != name:
            s.names[n] = name
        self.set_dirty()
        self.redraw_all()

    def show_main(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def import_sfz(self, path):
        """SFZ のドラム音源を、今のキットとして読み込む"""
        self.root.config(cursor="watch")
        self.root.update_idletasks()
        try:
            notes, seq, skipped = read_sfz(path)
        except Exception as ex:
            self.root.config(cursor="")
            messagebox.showerror(APP, tr("読み込めませんでした:\n%s") % ex)
            return
        if not notes:
            self.root.config(cursor="")
            msg = tr("鳴らせる音が見つかりませんでした。")
            if skipped:
                msg += "\n" + tr("この SFZ のサンプルは WAV 以外 (FLAC など) です。今は WAV だけに対応しています。")
            messagebox.showwarning(APP, msg)
            return
        kit = new_kit(os.path.splitext(os.path.basename(path))[0])
        base_notes = set(n for _, _, arts in KIT_PIECES for n, _ in arts)
        for n, zs in sorted(notes.items()):
            sl = {"vol": 0, "pan": 0, "tune": 0, "zones": zs}
            if seq.get(n):
                sl["seq_len"] = seq[n]
            kit["slots"][str(n)] = sl
            if n not in base_notes:                 # 絵の部位にない番号は「パーカッション」に並べる
                kit["extra"].setdefault("perc", []).append([n, nname(n)])
        self.set_kit(kit, None)
        self.root.config(cursor="")
        bad = [n for n in notes if self.kit_error(n)]
        msg = tr("SFZ「%s」を読み込みました: %d 個の音") % (kit["name"], len(notes))
        if skipped:
            msg += tr(" (WAV 以外の %d 個は飛ばしました)") % skipped
        if bad:
            msg += tr(" / 読めないサンプルのある音: %d") % len(bad)
        self.status(msg)

    def save_kit(self, path):
        """サンプルがキットと同じフォルダ (の下) にあれば相対パスで保存する"""
        base = os.path.dirname(os.path.abspath(path))
        out = json.loads(json.dumps(self.kit))

        def rel(f):
            try:
                r = os.path.relpath(f, base)
                return r.replace(os.sep, "/") if not r.startswith("..") else f
            except ValueError:              # Windows でドライブが違うとき
                return f
        for sl in out.get("slots", {}).values():
            if sl.get("file"):
                sl["file"] = rel(sl["file"])
            for z in sl.get("zones") or []:
                z["file"] = rel(z["file"])
        out["app"] = "Tsucchi kit"
        try:
            with open(path, "w", encoding="utf-8") as fp:
                json.dump(out, fp, ensure_ascii=False, indent=1)
        except Exception as ex:
            messagebox.showerror(APP, tr("保存できませんでした:\n%s") % ex)
            return False
        self.kit_path = path
        self._kit_save_cfg()
        self.status(tr("キットを保存しました: ") + path)
        return True

    def open_kit(self, path):
        try:
            with open(path, encoding="utf-8") as fp:
                kit = json.load(fp)
            if not isinstance(kit.get("slots", {}), dict):
                raise ValueError("bad kit")
        except Exception as ex:
            messagebox.showerror(APP, tr("読み込めませんでした:\n%s") % ex)
            return
        base = os.path.dirname(os.path.abspath(path))
        for sl in kit.get("slots", {}).values():
            f = sl.get("file")
            if f and not os.path.isabs(f):
                sl["file"] = os.path.normpath(os.path.join(base, f))
            for z in sl.get("zones") or []:
                if not os.path.isabs(z["file"]):
                    z["file"] = os.path.normpath(os.path.join(base, z["file"]))
        kit.pop("app", None)
        self.set_kit(kit, path)
        missing = [sl["file"] for sl in kit["slots"].values() if sl.get("file") and not os.path.exists(sl["file"])]
        missing += [z["file"] for sl in kit["slots"].values() for z in (sl.get("zones") or [])
                    if not os.path.exists(z["file"])]
        if missing:
            messagebox.showwarning(APP, tr("見つからないサンプルがあります (内蔵音源で鳴らします):\n") +
                                   "\n".join(missing[:8]))
        self.status(tr("キット「%s」を読み込みました") % kit.get("name", ""))

    def out_label(self):
        k = self.out[0]
        if k == "synth":
            return tr("内蔵ドラム音源")
        if k == "midi":
            return "MIDI: " + self.midi.name
        return tr("(音源なし)")

    def update_out_label(self):
        self.out_var.set(self.out_label())
        if self.out[0] == "midi":
            kit = tr("GMキット: ") + self.kit_var.get().split(" (")[0]
        else:
            kit = tr("キット: ") + self.kit.get("name", "") if self.out[0] == "synth" else ""
        self.out_status.set(tr("音源: %s   %s   ドラムマップ: %s") % (self.out_label(), kit, self.song.map_name))

    def out_choices(self):
        ch = []
        if self.audio_ok():
            ch.append((tr("内蔵ドラム音源"), ("synth",)))
        for key, nm in self.midi.devices():
            ch.append(("MIDI: " + nm, ("midi", key)))
        return ch

    def fill_out_combo(self):
        self._choices = self.out_choices()
        self.out_combo["values"] = [c[0] for c in self._choices]

    def on_out_combo(self):
        lab = self.out_var.get()
        for nm, out in getattr(self, "_choices", []):
            if nm == lab:
                if not self.set_output(out):
                    self.update_out_label()
                return

    def fill_src_menu(self):
        mm = self.src_menu
        mm.delete(0, "end")
        self._src_var = tk.StringVar(value=self.out_label())
        for nm, out in self.out_choices():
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
            new.instr = self.make_instr(new.sr)
        else:
            new.paused = True
        self.update_out_label()

    def preview(self, n, v=100):
        if self.is_playing():
            return
        if self.out[0] == "synth" and self.engine:
            self.engine.preview(self.song.synth_note(n), v)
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
            self.tap_sound("head" if head or len(self.step_taps) == 1 else "sub")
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
        self.tap_sound("done")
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
        if self.kit_win:
            self.kit_win.flash(self.song.synth_note(n))
        if self.out[0] == "synth" and self.engine:
            self.engine.preview(self.song.synth_note(n), v)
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
            if self.loop.get() and self.sel and self.play_view is None:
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
        if self.out[0] == "synth" and self.engine:
            self.engine.preview(nn, v)
        elif self.out[0] == "midi":
            self.midi.send(0x90 | CH, nn, v)
            self.root.after(200, lambda: self.midi.send(0x80 | CH, nn, 0))

    def show_deps(self):
        def yn(b):
            return "OK" if b else tr("未インストール")
        txt = (tr("内蔵ドラム音源 (numpy, sounddevice): %s\n"
               "MIDI出力: %s\n\n"
               "入れ方:  pip install numpy sounddevice python-rtmidi\n"
               "(Linux で sounddevice が動かないときは  sudo apt install libportaudio2)")) % (
            yn(self.audio_ok()),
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
        self.sync_vars()
        self.redraw_all()
        self.arr_refresh()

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
        self.arr_refresh()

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
        for sec in s.sections:                   # パート: 色の帯と名前
            a, b = sec["a"], min(sec["b"], s.measures)
            if b <= a:
                continue
            col = section_color(sec["id"])
            x0, x1 = bars[a] * ppx, bars[b] * ppx
            r.create_rectangle(x0, 0, x1, self.RUL, fill=blend(C_PANEL, col, 0.22), width=0)
            r.create_rectangle(x0, 0, x1, max(3, int(3 * self.S)), fill=col, width=0)
        if self.sel:
            a, b = self.sel_ticks()
            r.create_rectangle(a * ppx, 0, b * ppx, self.RUL, fill=C_SELRUL, width=0)
        last_x = -1e9
        head_boxes = {}                          # 小節の頭に書いた文字の範囲 (パートの名前を重ねないため)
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
                it = r.create_text(x + 5, self.RUL / 2, anchor="w", text=str(mi + 1),
                                   fill=C_RULSEL_TEXT if insel else C_TEXT, font=FONTB)
                head_boxes.setdefault(mi, []).append(r.bbox(it))
                last_x = x
            if marks:
                it = r.create_text(x + 5 + (len(str(mi + 1)) * 8 + 6) * self.S, self.RUL / 2, anchor="w",
                                   text="  ".join(marks), fill=C_ACC, font=FONT)
                head_boxes.setdefault(mi, []).append(r.bbox(it))
            for bt in s.beat_ticks(mi)[1:]:
                bx = x + bt * ppx
                r.create_line(bx, self.RUL * 0.6, bx, self.RUL, fill=C_BEAT)
        for sec in s.sections:                   # パートの名前: 頭の小節の番号・拍子の右に (帯に入りきるときだけ)
            a, b = sec["a"], min(sec["b"], s.measures)
            if b <= a:
                continue
            x0, x1 = bars[a] * ppx, bars[b] * ppx
            left = max([x0 + 6 * self.S] + [bb[2] + 12 * self.S for bb in head_boxes.get(a, []) if bb])
            it = r.create_text(left, self.RUL / 2, anchor="w", text=sec["name"],
                               fill=section_color(sec["id"]), font=FONTB)
            bb = r.bbox(it)
            if bb and bb[2] > x1 - 4 * self.S:
                r.delete(it)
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
        sec = s.section_at(bar)
        if self.sel:
            m.add_command(label=tr("%d〜%d小節をパートにする…") % (self.sel[0] + 1, self.sel[1]),
                          command=self.make_section)
        if sec:
            m.add_command(label=tr("「%s」を曲順の最後に足す") % sec["name"],
                          command=lambda: self.order_add(sec["id"]))
            m.add_command(label=tr("「%s」の名前を変える…") % sec["name"], command=lambda: self.rename_section(sec["id"]))
            m.add_command(label=tr("「%s」の小節を選ぶ") % sec["name"], command=lambda: self.select_section(sec["id"]))
            m.add_command(label=tr("パート「%s」を外す") % sec["name"], command=lambda: self.remove_section(sec["id"]))
        m.add_command(label=tr("曲の組み立て…"), command=self.arrange_window)
        m.add_separator()
        m.add_command(label=tr("ここから再生"), command=lambda: self.start_at_bar(bar))
        m.tk_popup(e.x_root, e.y_root)

    def start_at_bar(self, bar):
        self.start_tick = self.song.bar_start(bar)
        self.song_pos_from_cursor()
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
            self.song_pos_from_cursor()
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

    # ------------------------------------------------ 変拍子のパターン集とフィル
    def apply_pattern(self, meter, style, n, mode="insert", fill=True, seed=0, variant=0):
        """パターン集のグルーヴを入れる。mode="insert" はカーソル位置に n 小節足す、"over" は選んだ小節に上書き"""
        s = self.song
        label, num, den, groups = meter
        if mode == "over" and self.sel:
            at, n = self.sel[0], self.sel[1] - self.sel[0]
        else:
            at = s.bar_at(self.start_tick) if s.measures else 0
        b = at + n

        def effective(bar):
            k = s.meter_key(bar)
            e = s.meters[k]
            ph = (bar - k) % len(e["seq"])
            return e["seq"][ph:] + e["seq"][:ph], list(e.get("grouping") or [])
        self.push_undo()
        if mode == "insert":
            orig = effective(at)
            s.insert_bars(at, n)
        else:
            orig = effective(b) if b < s.measures else None
            if b > s.measures:
                s.measures = b
            for k in [k for k in s.meters if at < k < b]:
                del s.meters[k]
        s.set_meter_at(at, [(num, den)], groups)
        if orig is not None and b < s.measures and b not in s.meters:
            s.set_meter_at(b, orig[0], orig[1])
        ta, tb = s.bar_start(at), s.bar_start(b)
        s.clear_range(ta, tb)
        for i in range(n):
            t0 = s.bar_start(at + i)
            for t, nn, v in pattern_bar(num, den, groups, style, variant, i, n, seed, fill):
                s.put(nn, t0 + t, v)
                self.ensure_row(nn)
        if fill and b < s.measures:
            s.put(49, tb, 116)
            s.put(36, tb, 116)
        s.rev += 1
        self.meas_var.set(str(s.measures))
        self.sel = (at, b)
        self.redraw_all()
        self.focus_changed()
        self.status(tr("「%s」%s を %d小節目から %d小節 入れました") %
                    (label, tr(STYLE_LABELS[style]) + " / " + variant_label(variant), at + 1, n))

    def pattern_dialog(self):
        """パターン集: 拍子・ジャンル・形の表。見出しで並べ替え、上の欄で絞り込み"""
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("変拍子パターン集"))
        top.transient(self.root)
        fr = ttk.Frame(top, padding=14)
        fr.pack(fill="both", expand=True)
        cfg = self.cfg.get("pattern", {})
        ALL = tr("すべて")
        mlabels = [PATTERN_METERS[i][0] for i in sorted(range(len(PATTERN_METERS)), key=meter_sort_key)]
        slabels = [tr(STYLE_LABELS[s_]) for s_ in PATTERN_STYLES]
        flt = ttk.Frame(fr)
        flt.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(flt, text=tr("拍子")).pack(side="left")
        mf = tk.StringVar(value=cfg.get("f_meter", ALL))
        ttk.Combobox(flt, textvariable=mf, values=[ALL] + mlabels, width=18, state="readonly").pack(
            side="left", padx=(6, 16))
        ttk.Label(flt, text=tr("ジャンル")).pack(side="left")
        sf = tk.StringVar(value=cfg.get("f_style", ALL))
        ttk.Combobox(flt, textvariable=sf, values=[ALL] + slabels, width=22, state="readonly").pack(
            side="left", padx=(6, 16))
        vlabels = [variant_label(v) for v in range(len(PATTERN_VARIANTS) + len(PART_FORMS))]
        PARTS_ALL = tr("曲のパート (イントロ〜サビ)")
        plabels = {tr(PART_LABELS[p_]): p_ for p_ in PATTERN_PARTS}
        ttk.Label(flt, text=tr("形")).pack(side="left")
        vf = tk.StringVar(value=cfg.get("f_variant", ALL))
        ttk.Combobox(flt, textvariable=vf, values=[ALL] + [tr(x) for x in PATTERN_VARIANTS] + [PARTS_ALL] + list(plabels),
                     width=20, state="readonly").pack(side="left", padx=(6, 16))

        def vmatch(vi):
            f = vf.get()
            if f in ("", ALL):
                return True
            if f == PARTS_ALL:
                return vi >= len(PATTERN_VARIANTS)
            if f in plabels:
                return variant_part(vi) == plabels[f]
            return vi < len(PATTERN_VARIANTS) and vlabels[vi] == f
        cnt = ttk.Label(flt, style="Dim.TLabel")
        cnt.pack(side="left")
        cols = ("meter", "style", "variant")
        tv = ttk.Treeview(fr, columns=cols, show="headings", height=14, selectmode="browse")
        heads_txt = {"meter": tr("拍子"), "style": tr("ジャンル"), "variant": tr("形")}
        for c, w in zip(cols, (150, 220, 130)):
            tv.column(c, width=int(w * self.S), anchor="w")
        sb = ttk.Scrollbar(fr, orient="vertical", command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        tv.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        sb.grid(row=1, column=1, sticky="ns", pady=(8, 0))
        fr.columnconfigure(0, weight=1)
        fr.rowconfigure(1, weight=1)
        catalog = pattern_catalog()
        state = {"sort": cfg.get("sort", "meter"), "rev": bool(cfg.get("rev", False)), "seed": 0}
        sorders = {s_: i for i, s_ in enumerate(PATTERN_STYLES)}

        def key(e):
            mi, st, vi = e
            if state["sort"] == "style":
                return (sorders[st], meter_sort_key(mi), vi)
            if state["sort"] == "variant":
                return (vi, meter_sort_key(mi), sorders[st])
            return (meter_sort_key(mi), sorders[st], vi)

        def fill_table(*_):
            for c in cols:
                arrow = (" ▼" if state["rev"] else " ▲") if c == state["sort"] else ""
                tv.heading(c, text=heads_txt[c] + arrow, command=lambda c=c: sort_by(c))
            keep = tv.selection()
            tv.delete(*tv.get_children())
            rows = [e for e in catalog
                    if (mf.get() in ("", ALL) or PATTERN_METERS[e[0]][0] == mf.get())
                    and (sf.get() in ("", ALL) or tr(STYLE_LABELS[e[1]]) == sf.get())
                    and vmatch(e[2])]
            rows.sort(key=key, reverse=state["rev"])
            for mi, st, vi in rows:
                tv.insert("", "end", iid="%d|%s|%d" % (mi, st, vi),
                          values=(PATTERN_METERS[mi][0], tr(STYLE_LABELS[st]), vlabels[vi]))
            cnt.config(text=tr("%d 個") % len(rows))
            want = keep[0] if keep else cfg.get("last")
            ids = tv.get_children()
            if ids:
                pick = want if want in ids else ids[0]
                tv.selection_set(pick)
                tv.see(pick)
            redraw()

        def sort_by(c):
            state["rev"] = (not state["rev"]) if state["sort"] == c else False
            state["sort"] = c
            fill_table()
        for var in (mf, sf, vf):                     # 絞り込みを変えたら表を作り直す
            if hasattr(var, "trace_add"):
                var.trace_add("write", fill_table)
        side = ttk.Frame(fr)
        side.grid(row=2, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(side, text=tr("小節数")).pack(side="left")
        nv = tk.StringVar(value=str(cfg.get("bars", 4)))
        ttk.Spinbox(side, from_=1, to=16, width=4, textvariable=nv).pack(side="left", padx=(6, 16))
        fv = tk.BooleanVar(value=cfg.get("fill", True))
        ttk.Checkbutton(side, text=tr("最後の小節にフィル"), variable=fv,
                        command=lambda: (redraw(), audition_update())).pack(side="left")
        W, H = int(560 * self.S), int(150 * self.S)
        cv = tk.Canvas(fr, width=W, height=H, bg=C_LANE, highlightthickness=0)
        cv.grid(row=3, column=0, columnspan=2, sticky="we", pady=(10, 0))

        def cur():
            sel = tv.selection()
            if not sel:
                return None
            mi, st, vi = sel[0].split("|")
            return int(mi), st, int(vi)

        def redraw(*_):
            cv.delete("all")
            c = cur()
            if c is None:
                return
            mi, st, vi = c
            _, num, den, groups = PATTERN_METERS[mi]
            L = PPQ * 4 * num // den
            bars = 2
            hd = group_heads(L, groups)
            ev = []
            for i in range(bars):
                e = pattern_bar(num, den, groups, st, vi, i, bars, state["seed"], fv.get())
                ev += [(t + i * L, n, v) for t, n, v in e]
            notes = [n for n in DEFAULT_ROWS if any(x[1] == n for x in ev)]
            notes += sorted({x[1] for x in ev} - set(notes))
            if not notes:
                return
            lw = int(96 * self.S)
            rh = (H - 4) / len(notes)
            cw = (W - lw) / (bars * L)
            edges = hd + [L]
            for i in range(bars):
                for gi in range(len(hd)):
                    x0, x1 = lw + (i * L + edges[gi]) * cw, lw + (i * L + edges[gi + 1]) * cw
                    cv.create_rectangle(x0, 0, x1, H, fill=C_BEAT_A if gi % 2 == 0 else C_BEAT_B, width=0)
                cv.create_line(lw + i * L * cw, 0, lw + i * L * cw, H, fill=C_MEAS, width=2)
            sm = (FONT[0], max(7, FONT[1] - 2))
            for r, n in enumerate(notes):
                y = 2 + r * rh
                cv.create_text(6, y + rh / 2, text=nname(n), anchor="w", fill=C_TEXT, font=sm)
                for t, nn, v in ev:
                    if nn == n:
                        x = lw + t * cw
                        cv.create_rectangle(x + 1, y + 1, x + max(3, cw * PPQ / 4 - 1), y + rh - 1,
                                            fill=blend(C_LANE, ncolor(n), 0.3 + 0.7 * v / 127), width=0)
        tv.bind("<<TreeviewSelect>>", lambda e: (redraw(), audition_update()))
        aud = {"on": False}

        def preview_events():
            c = cur()
            if c is None:
                return None
            mi, st, vi = c
            _, num, den, groups = PATTERN_METERS[mi]
            L = PPQ * 4 * num // den
            bpm = self.song.tempo_at_bar(self.song.bar_at(self.start_tick))
            sec = 60.0 / bpm / PPQ
            ev = []
            for i in range(2):
                e = pattern_bar(num, den, groups, st, vi, i, 2, state["seed"], fv.get())
                ev += [((t + i * L) * sec, n, v) for t, n, v in e]
            return ev, 2 * L * sec

        def audition_update():
            if not aud["on"]:
                return
            eng = self.ui_engine()
            pe = preview_events()
            if eng is None or pe is None:
                return
            ev, length = pe
            eng.play_loop(self.render_events(ev, length, eng.sr))

        def audition():
            eng = self.ui_engine()
            if aud["on"]:
                aud["on"] = False
                if eng is not None:
                    eng.stop_loop()
                abtn.config(text=tr("▶ 試聴"))
                return
            if eng is None:
                self.status(tr("音が出せません (オーディオが使えません)"))
                return
            if self.is_playing():
                self.stop_here()
            aud["on"] = True
            abtn.config(text=tr("■ 止める"))
            audition_update()

        def save_cfg():
            try:
                nb = int(nv.get())
            except ValueError:
                nb = 4
            sel = tv.selection()
            self.cfg["pattern"] = {"bars": nb, "fill": fv.get(), "f_meter": mf.get(), "f_style": sf.get(),
                                   "f_variant": vf.get(),
                                   "sort": state["sort"], "rev": state["rev"], "last": sel[0] if sel else None}
            save_config(self.cfg)
            return max(1, min(64, nb))

        def go(mode):
            c = cur()
            if c is None:
                return
            if aud["on"]:
                audition()
            nb = save_cfg()
            mi, st, vi = c
            self.apply_pattern(PATTERN_METERS[mi], st, nb, mode, fv.get(), state["seed"], vi)

        def other():
            state["seed"] += 1
            redraw()
            audition_update()

        def close():
            if aud["on"]:
                audition()
            save_cfg()
            top.destroy()
        bt = ttk.Frame(fr)
        bt.grid(row=4, column=0, columnspan=2, sticky="e", pady=(12, 0))
        abtn = ttk.Button(bt, text=tr("▶ 試聴"), command=audition)
        abtn.pack(side="left", padx=(0, 16))
        ttk.Button(bt, text=tr("別の形にする"), command=other).pack(side="left")
        ttk.Button(bt, text=tr("カーソルの位置に挿入"), command=lambda: go("insert")).pack(side="left", padx=(8, 0))
        ttk.Button(bt, text=tr("選んだ小節に上書き"), command=lambda: go("over")).pack(side="left", padx=(8, 0))
        ttk.Button(bt, text=tr("閉じる"), command=close).pack(side="left", padx=(8, 0))
        top.protocol("WM_DELETE_WINDOW", close)
        top.bind("<space>", lambda e: (audition(), "break")[1])     # スペースで試聴 / 停止 (曲は鳴らさない)
        fill_table()
        self._pattern_top = top
        self._pattern_ui = {"tv": tv, "mf": mf, "sf": sf, "vf": vf, "fill": fill_table, "sort": sort_by, "go": go,
                            "audition": audition, "events": preview_events, "aud": aud}
        return top

    def render_events(self, events, length_sec, sr):
        """[(秒, ノート, 強さ)] を、今のキット (内蔵キット + 割り当てた WAV) で音にする。くり返し用に、
        はみ出した余韻は頭に重ねて返す"""
        sk = SampleKit(sr, self.kit, model=self.cfg.get("real_drums", True))
        n = int(length_sec * sr)
        tail = int(sr * 1.5)
        out = np.zeros((n + tail, 2), np.float32)
        ev = sorted((int(t * sr), bytes([0x99, nn, int(clamp(v, 1, 127))])) for t, nn, v in events)
        j = 0
        for b0 in range(0, n + tail, 512):
            fr = min(512, n + tail - b0)
            blk = []
            while j < len(ev) and ev[j][0] < b0 + fr:
                blk.append((max(0, ev[j][0] - b0), ev[j][1]))
                j += 1
            out[b0:b0 + fr] = sk.render(blk, fr)
        loop = out[:n].copy()
        k = min(tail, n)
        loop[:k] += out[n:n + k]
        return loop * 0.9

    def make_fill_at(self, bar, kind, length, seed=0):
        """bar 小節目にフィルを入れ、次の小節の頭にクラッシュとキックを置く"""
        s = self.song
        L = s.bar_len(bar)
        heads = s.beat_ticks(bar)
        st = fill_start(L, heads, length)
        t0 = s.bar_start(bar)
        s.clear_range(t0 + st, t0 + L)
        for t, n, v in make_fill(L, heads, st, kind, seed):
            s.put(n, t0 + t, v)
            self.ensure_row(n)
        if bar + 1 < s.measures:
            tb = s.bar_start(bar + 1)
            s.put(49, tb, 116)
            s.put(36, tb, 116)
            self.ensure_row(49)
        s.rev += 1

    def fill_dialog(self):
        s = self.song
        bar = (self.sel[1] - 1) if self.sel else s.bar_at(self.start_tick)
        self.push_undo()
        orig = s.snapshot()
        cfg = self.cfg.get("fill", {})
        kv = tk.StringVar(value=cfg.get("kind", "toms"))
        lv = tk.StringVar(value=cfg.get("length", "group"))
        seed = [random.randrange(1 << 30)]
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("フィルを作る"))
        top.transient(self.root)
        fr = ttk.Frame(top, padding=14)
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text=tr("%d小節目 (%s) にフィルを入れます。次の小節の頭にはクラッシュが入ります") %
                  (bar + 1, s.meter_label(s.meter_key(bar))), font=FONTB).grid(row=0, column=0, columnspan=2,
                                                                              sticky="w", pady=(0, 10))
        ttk.Label(fr, text=tr("長さ"), style="Dim.TLabel").grid(row=1, column=0, sticky="w")
        ttk.Label(fr, text=tr("種類"), style="Dim.TLabel").grid(row=1, column=1, sticky="w", padx=(20, 0))

        def apply_now(*_):
            s.restore(orig)
            self.make_fill_at(bar, kv.get(), lv.get(), seed[0])
            self.cfg["fill"] = {"kind": kv.get(), "length": lv.get()}
            self.redraw_all()
        for i, k in enumerate(FILL_LENGTHS):
            ttk.Radiobutton(fr, text=tr(FILL_LEN_LABELS[k]), variable=lv, value=k,
                            command=apply_now).grid(row=2 + i, column=0, sticky="w")
        for i, k in enumerate(FILL_KINDS):
            ttk.Radiobutton(fr, text=tr(FILL_LABELS[k]), variable=kv, value=k,
                            command=apply_now).grid(row=2 + i, column=1, sticky="w", padx=(20, 0))

        def again():
            seed[0] = random.randrange(1 << 30)
            apply_now()

        def cancel():
            s.restore(orig)
            if self.undo_stack:
                self.undo_stack.pop()
            self.redraw_all()
            top.destroy()

        def done():
            save_config(self.cfg)
            top.destroy()
        bt = ttk.Frame(fr)
        bt.grid(row=7, column=0, columnspan=2, sticky="e", pady=(14, 0))
        ttk.Button(bt, text=tr("作り直す"), command=again).pack(side="left")
        ttk.Button(bt, text=tr("キャンセル"), command=cancel).pack(side="left", padx=(8, 0))
        ttk.Button(bt, text=tr("OK"), command=done).pack(side="left", padx=(8, 0))
        top.protocol("WM_DELETE_WINDOW", done)
        apply_now()
        self._fill_top = top
        return top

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

    def on_volume(self, save=True):
        """再生・試聴の音量。聞こえ方に合わせて2乗のカーブ (50% ≒ -12dB)"""
        v = int(round(clamp(self.vol_var.get(), 0, 120)))
        self.vol_lbl.config(text="%d%%" % v)
        AudioEngine.volume = (v / 100.0) ** 2
        if save and self.cfg.get("volume") != v:
            self.cfg["volume"] = v
            if self._vol_save:
                self.root.after_cancel(self._vol_save)
            self._vol_save = self.root.after(600, lambda: save_config(self.cfg))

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
        if self.play_view is not None:           # 曲順で再生していたら、曲順の中の止めた位置を覚える
            v, ft = self.play_view, self._flat_tick
            fs = v.bar_start(v.bar_at(int(ft)))
            self.song_pos = int(clamp(fs + int((ft - fs) // st) * st, 0, max(0, v.total() - 1)))
            t = v.to_src(self.song_pos)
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
        self.play_view = None
        if s.uses_order():                       # 曲順どおりに再生 (ループは曲全体)
            s = self.play_view = ArrangedSong(s)
            a, b = 0, s.total()
            start = self.song_pos if 0 <= self.song_pos < b else 0
        else:
            if self.loop.get() and self.sel:
                a, b = self.sel_ticks()
            else:
                a, b = 0, s.total()
            start = self.start_tick if a <= self.start_tick < b else a
        if self.out[0] == "synth":
            self.engine.seq = Sequencer(s, self.engine.sr, start, a, b, self.loop.get())
            self.playing_audio = True
        else:
            self.player = MidiPlayer(s, self.midi, start, a, b, self.loop.get())
            self.player.start()
        self.play_start = start
        self._flat_tick = float(start)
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
        self.playing_audio = False

    def current_tick(self):
        """再生位置 (タイムラインの tick)。曲順で再生中は、いま鳴っている小節の元の位置"""
        t = self._play_tick()
        if t is None or self.play_view is None:
            return t
        self._flat_tick = t
        return float(self.play_view.to_src(t))

    def _play_tick(self):
        if self.player:
            return self.player.current_tick()
        seq = self.engine.seq if self.engine else None
        if seq is None:
            return None
        s = seq.song
        lat = self.engine.latency()
        t = seq.cur - lat * s.tempo_at(int(seq.cur)) * PPQ / 60.0
        if seq.abs / float(self.engine.sr) <= lat * 2 + 0.05:
            return max(t, float(self.play_start))
        if t < seq.a and seq.loop:
            t += min(seq.b, s.total()) - seq.a
        return max(0.0, t)

    def poll(self):
        if self.engine and self.engine.error:
            self.status(tr("オーディオエラー: %s") % self.engine.error)
            self.engine.error = None
        if self.is_playing():
            t = self.current_tick()
            if t is not None:
                self.draw_playhead(t)
                if self.play_view is not None:
                    self.arr_show_playing()
            self._poll_id = self.root.after(25, self.poll)
        else:
            self._poll_id = None
            self.end_rec()
            self.player = None
            self.playing_audio = False
            self.set_play_icon(False)
            for c in (self.grid, self.ruler, self.lane):
                c.delete("ph")
            if self.play_view is not None:
                self.play_view = None
                self.arr_show_playing()

    def to_start(self):
        was = self.is_playing()
        self.stop()
        self.song_pos = 0
        self.start_tick = self.song.bar_start(self.sel[0]) if self.sel else 0
        self.focus_changed()
        self.draw_overlays()
        self.draw_ruler()
        self.xview("moveto", self.start_tick * self.ppx / self.dims()[0])
        if was:
            self.play()

    # ------------------------------------------------ 曲の組み立て (パートと曲順)
    def export_song(self):
        """書き出す曲。曲順どおりにする設定なら並べ直した曲"""
        return self.song.arranged()[0] if self.song.uses_order() else self.song

    def song_pos_from_cursor(self):
        """タイムラインのカーソルを、曲順の中で最初に出てくる位置に合わせる (なければ曲の頭)"""
        if self.song.uses_order():
            v = ArrangedSong(self.song)
            f = v.from_src(self.start_tick)
            self.song_pos = 0 if f is None else int(f)

    def next_section_name(self):
        used = {x["name"] for x in self.song.sections}
        for nm in SECTION_NAMES:
            if tr(nm) not in used:
                return tr(nm)
        i = len(self.song.sections) + 1
        while tr("パート %d") % i in used:
            i += 1
        return tr("パート %d") % i

    def make_section(self, a=None, b=None, name=None):
        """選んだ小節 (選んでいなければカーソルの小節) をパートにする"""
        s = self.song
        if a is None:
            a, b = self.sel if self.sel else (s.bar_at(self.start_tick), s.bar_at(self.start_tick) + 1)
        if name is None:
            name = simpledialog.askstring(APP, tr("%d〜%d小節をパートにします。パートの名前") % (a + 1, b),
                                          initialvalue=self.next_section_name(), parent=self.root)
            if name is None:
                return None
        name = name.strip() or self.next_section_name()
        self.push_undo()
        sec = s.add_section(a, b, name)
        self.draw_ruler()
        self.arr_refresh()
        self.status(tr("%d〜%d小節をパート「%s」にしました。「曲 → 曲の組み立て」で曲順に並べられます") % (a + 1, b, name))
        return sec

    def rename_section(self, sid, name=None):
        sec = self.song.section(sid)
        if not sec:
            return
        if name is None:
            name = simpledialog.askstring(APP, tr("パートの名前"), initialvalue=sec["name"], parent=self.root)
        if not name or not name.strip():
            return
        self.push_undo()
        sec["name"] = name.strip()
        self.song.rev += 1
        self.draw_ruler()
        self.arr_refresh()

    def remove_section(self, sid):
        sec = self.song.section(sid)
        if not sec:
            return
        self.push_undo()
        self.song.remove_section(sid)
        self.draw_ruler()
        self.arr_refresh()
        self.status(tr("パート「%s」を外しました (小節とノートはそのまま残ります)") % sec["name"])

    def select_section(self, sid):
        sec = self.song.section(sid)
        if sec:
            self.sel = (sec["a"], min(sec["b"], self.song.measures))
            self.start_tick = self.song.bar_start(sec["a"])
            self.focus_changed()
            self.draw_ruler()
            self.draw_overlays()
            self.xview("moveto", self.start_tick * self.ppx / self.dims()[0])

    def order_add(self, sid, at=None):
        s = self.song
        if not s.section(sid):
            return
        self.push_undo()
        first = not s.order
        o = {"id": sid, "rep": 1}
        if at is None:
            s.order.append(o)
        else:
            s.order.insert(at, o)
        if first:                               # 最初に並べたら、曲順どおりの再生を自動でオンにする
            s.song_mode = True
            self.sync_vars()
            self.status(tr("曲順どおりの再生をオンにしました (「曲」メニューでオフにできます)"))
        s.rev += 1
        self.song_pos = 0
        self.arr_refresh()

    def order_edit(self, i, op):
        """曲順の i 行目: "up" / "down" / "del" / "dup" / "more" / "less"""
        s = self.song
        if not 0 <= i < len(s.order):
            return i
        self.push_undo()
        o = s.order
        if op == "up" and i > 0:
            o[i - 1], o[i] = o[i], o[i - 1]
            i -= 1
        elif op == "down" and i < len(o) - 1:
            o[i + 1], o[i] = o[i], o[i + 1]
            i += 1
        elif op == "del":
            del o[i]
            i = min(i, len(o) - 1)
        elif op == "dup":
            o.insert(i + 1, dict(o[i]))
            i += 1
        elif op == "more":
            o[i]["rep"] = min(99, o[i].get("rep", 1) + 1)
        elif op == "less":
            o[i]["rep"] = max(1, o[i].get("rep", 1) - 1)
        s.rev += 1
        self.song_pos = 0
        self.arr_refresh(sel=i)
        return i

    def on_song_mode(self):
        s = self.song
        was = self.is_playing()
        self.stop()
        s.song_mode = bool(self.song_mode_var.get())
        self.set_dirty()
        if s.song_mode and not s.order_bars()[0]:
            self.status(tr("曲順が空です。「曲 → 曲の組み立て」でパートを並べてください"))
        self.song_pos = 0
        self.arr_refresh()
        if was:
            self.play()

    def play_order_row(self, i):
        """曲順の i 行目から再生"""
        s = self.song
        if not s.order_bars()[0]:
            return
        if not s.song_mode:
            s.song_mode = True
            self.sync_vars()
        bars, rows = s.order_bars()
        v = ArrangedSong(s)
        k = rows.index(i) if i in rows else 0
        self.stop()
        self.song_pos = v.bar_start(k)
        self.play()

    def order_summary(self):
        """(小節数, 秒数)"""
        v, _ = self.song.arranged()
        if not self.song.order_bars()[0]:
            return 0, 0.0
        sec = 0.0
        for b in range(v.measures):
            sec += v.bar_len(b) / PPQ * 60.0 / v.tempo_at_bar(b)
        return v.measures, sec

    def bake_order(self):
        """曲順どおりに並べた小節で、タイムラインを置き換える (元に戻せる)"""
        s = self.song
        if not s.order_bars()[0]:
            messagebox.showinfo(APP, tr("曲順が空です。先に「曲 → 曲の組み立て」でパートを並べてください"))
            return
        if not messagebox.askokcancel(APP, tr("タイムラインを、曲順どおりに並べた小節で置き換えます。\n"
                                              "(パートは並べたとおりに付け直します。%sZ で元に戻せます)") % MODL):
            return
        self.stop()
        self.push_undo()
        flat, _ = s.arranged()
        secs = [dict(x) for x in flat.sections]   # 並べたとおりに、出てきた順にパートを付け直す
        s.notes = flat.notes
        s.meters, s.tempos = flat.meters, flat.tempos
        s.measures = flat.measures
        s.sections = secs
        s.order = [{"id": x["id"], "rep": 1} for x in secs]
        s.song_mode = False
        s.touch_meter()
        self.sel, self.start_tick, self.song_pos = None, 0, 0
        self.meas_var.set(str(s.measures))
        self.focus_changed()
        self.redraw_all()
        self.arr_refresh()
        self.status(tr("曲順どおりに %d 小節を並べました") % s.measures)

    def arr_refresh(self, sel=None):
        ui = getattr(self, "_arr_ui", None)
        if ui and self.arr_win is not None:
            ui["fill"](sel)

    def arr_show_playing(self):
        ui = getattr(self, "_arr_ui", None)
        if ui and self.arr_win is not None:
            ui["playing"]()

    def arrange_window(self):
        if self.arr_win is not None:
            try:
                self.arr_win.deiconify()
                self.arr_win.lift()
                return self.arr_win
            except tk.TclError:
                self.arr_win = None
        s_ = lambda: self.song
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("曲の組み立て"))
        top.transient(self.root)
        self.arr_win = top
        fr = ttk.Frame(top, padding=14)
        fr.pack(fill="both", expand=True)
        ttk.Label(fr, text=tr("ルーラーで小節を選んで「パートにする」。パートを曲順に並べると、曲を通して再生・書き出しできます"),
                  style="Dim.TLabel").grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 10))
        ttk.Label(fr, text=tr("パート"), font=FONTB).grid(row=1, column=0, sticky="w")
        ttk.Label(fr, text=tr("曲順"), font=FONTB).grid(row=1, column=2, sticky="w")
        pt = ttk.Treeview(fr, columns=("name", "bars", "meter"), show="headings", height=12, selectmode="browse")
        for c, w, t in (("name", 130, tr("名前")), ("bars", 90, tr("小節")), ("meter", 110, tr("拍子"))):
            pt.heading(c, text=t)
            pt.column(c, width=int(w * self.S), anchor="w")
        pt.grid(row=2, column=0, sticky="nsew")
        mid = ttk.Frame(fr)
        mid.grid(row=2, column=1, padx=10)
        ot = ttk.Treeview(fr, columns=("no", "name", "rep", "len"), show="headings", height=12, selectmode="browse")
        for c, w, t in (("no", 34, "#"), ("name", 150, tr("パート名")), ("rep", 60, tr("回数")), ("len", 80, tr("小節数"))):
            ot.heading(c, text=t)
            ot.column(c, width=int(w * self.S), anchor="w", stretch=c == "name")
        ot.grid(row=2, column=2, sticky="nsew")
        fr.columnconfigure(0, weight=1)
        fr.columnconfigure(2, weight=1)
        fr.rowconfigure(2, weight=1)

        def cur_part():
            sl = pt.selection()
            return int(sl[0][1:]) if sl else None

        def cur_row():
            sl = ot.selection()
            return int(sl[0]) if sl else None

        def fill(sel=None):
            s = s_()
            keep_p = cur_part()
            r0 = cur_row() if sel is None else sel
            pt.delete(*pt.get_children())
            for sec in s.sections:
                b = min(sec["b"], s.measures)
                ms = sorted({s.meter_label(s.meter_key(x)) for x in range(sec["a"], b)})
                pt.insert("", "end", iid="s%d" % sec["id"],
                          values=(sec["name"], "%d–%d" % (sec["a"] + 1, b), ", ".join(ms[:2]) + (" …" if len(ms) > 2 else "")))
            if keep_p is not None and s.section(keep_p):
                pt.selection_set("s%d" % keep_p)
            elif s.sections:
                pt.selection_set("s%d" % s.sections[0]["id"])
            ot.delete(*ot.get_children())
            for i, o in enumerate(s.order):
                sec = s.section(o["id"])
                n = max(0, min(sec["b"], s.measures) - sec["a"])
                ot.insert("", "end", iid=str(i), values=(i + 1, sec["name"], "×%d" % o.get("rep", 1), n * o.get("rep", 1)))
            if s.order:
                ot.selection_set(str(int(clamp(r0 if r0 is not None else 0, 0, len(s.order) - 1))))
            nb, secs = self.order_summary()
            if nb:
                summ.set(tr("曲の長さ: %d 小節 (%d:%02d)") % (nb, int(secs) // 60, int(secs) % 60))
            else:
                summ.set(tr("曲順はまだ空です。左のパートを選んで「曲順に足す →」"))
            mode.set(bool(s.song_mode))
            playing()

        def playing():
            v = self.play_view
            if v is None or not self.is_playing():
                now.set("")
                return
            bars, rows = s_().order_bars()
            k = v.bar_at(int(self._flat_tick))
            if 0 <= k < len(rows):
                o = s_().order[rows[k]]
                sec = s_().section(o["id"])
                now.set(tr("再生中: %d. %s") % (rows[k] + 1, sec["name"] if sec else ""))

        def add():
            sid = cur_part()
            if sid is not None:
                r = cur_row()
                self.order_add(sid, None if r is None else r + 1)
                fill(len(s_().order) - 1 if r is None else r + 1)

        def new_part():
            self.make_section()

        def rename():
            if cur_part() is not None:
                self.rename_section(cur_part())

        def remove():
            if cur_part() is not None:
                self.remove_section(cur_part())

        def show():
            if cur_part() is not None:
                self.select_section(cur_part())

        def edit(op):
            r = cur_row()
            if r is not None:
                self.order_edit(r, op)

        def play_row():
            r = cur_row()
            self.play_order_row(r if r is not None else 0)

        for i, (t, fn) in enumerate(((tr("曲順に足す →"), add), (tr("新しいパート…"), new_part),
                                     (tr("名前を変える…"), rename), (tr("小節を選ぶ"), show), (tr("パートを外す"), remove))):
            ttk.Button(mid, text=t, command=fn).grid(row=i, column=0, sticky="ew", pady=2)
        rb = ttk.Frame(fr)
        rb.grid(row=3, column=2, sticky="w", pady=(6, 0))
        for t, op in (("↑", "up"), ("↓", "down"), (tr("回数 −"), "less"), (tr("回数 ＋"), "more"),
                      (tr("複製"), "dup"), (tr("曲順から外す"), "del")):
            ttk.Button(rb, text=t, command=lambda op=op: edit(op)).pack(side="left", padx=(0, 4))
        ttk.Button(rb, text=tr("▶ ここから再生"), command=play_row).pack(side="left", padx=(8, 0))
        summ, now = tk.StringVar(), tk.StringVar()
        mode = tk.BooleanVar(value=bool(s_().song_mode))
        bot = ttk.Frame(fr)
        bot.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(12, 0))

        def on_mode():
            self.song_mode_var.set(mode.get())
            self.on_song_mode()
        ttk.Checkbutton(bot, text=tr("曲順どおりに再生・書き出し"), variable=mode, command=on_mode).pack(side="left")
        ttk.Label(bot, textvariable=summ, style="Dim.TLabel").pack(side="left", padx=(14, 0))
        ttk.Label(bot, textvariable=now).pack(side="left", padx=(14, 0))

        def close():
            self.arr_win = None
            self._arr_ui = None
            top.destroy()
        ttk.Button(bot, text=tr("閉じる"), command=close).pack(side="right")
        ttk.Button(bot, text=tr("並べ直す…"), command=self.bake_order).pack(side="right", padx=(0, 8))
        top.protocol("WM_DELETE_WINDOW", close)
        pt.bind("<Double-1>", lambda e: add())
        ot.bind("<Double-1>", lambda e: play_row())
        self._arr_ui = {"fill": fill, "playing": playing, "parts": pt, "order": ot, "add": add, "edit": edit,
                        "play_row": play_row, "mode": mode, "on_mode": on_mode, "summary": summ, "now": now,
                        "close": close}
        fill()
        return top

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
        self.song_pos = 0
        song.focus_bar = 0
        self.sel_row = 38 if 38 in song.rows else song.rows[0]
        self.sync_vars()
        if self.out[0] == "midi":
            self.midi.send(0xC0 | CH, song.kit)
        self.redraw_all()
        self.xview("moveto", 0)
        self.yview("moveto", 0)
        self.update_title()
        self.update_out_label()
        self.arr_refresh()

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
                f.write(build_smf(self.export_song(), self.swing_export.get(), base, self.map_export.get()))
            self.status((tr("曲順どおりに") if self.song.uses_order() else "") + tr("MIDIファイルを書き出しました: ") + p)
        except Exception as ex:
            messagebox.showerror(APP, tr("書き出せませんでした:\n%s") % ex)

    # ------------------------------------------------ DAW へのドラッグ&ドロップ
    def drag_mid_file(self):
        """ドラッグ用の MIDI ファイルを一時フォルダに書く (毎回同じ名前で上書き)"""
        import tempfile
        d = os.path.join(tempfile.gettempdir(), "Tsucchi")
        os.makedirs(d, exist_ok=True)
        base = self.base_name()
        safe = "".join(c for c in base if c not in '\\/:*?"<>|').strip() or "drums"
        p = os.path.join(d, safe + ".mid")
        with open(p, "wb") as f:
            f.write(build_smf(self.export_song(), self.swing_export.get(), base, self.map_export.get()))
        return p

    def setup_dnd(self, w):
        """tkdnd が使えれば、ボタンをドラッグ元にする"""
        if _TkDnD is None:
            return False
        try:
            _TkDnD._require(self.root)
            self.root.tk.call("tkdnd::drag_source", "register", w._w, "DND_Files")

            def init(*_):
                try:
                    p = self.drag_mid_file()
                except Exception as ex:
                    self.status(tr("書き出せませんでした:\n%s") % ex)
                    return "refuse_drop"
                return ("copy", "DND_Files", (p,))
            cmd = self.root.register(init)
            self.root.tk.call("bind", w._w, "<<DragInitCmd>>", cmd)
            return True
        except Exception:
            return False

    def dnd_click(self):
        if self.dnd_ok:
            self.status(tr("DAW のトラックへドラッグしてください (クリックではなく、押したまま引っ張ります)"))
            return
        try:                    # ドラッグが使えない環境: ファイルを書いて、フォルダで選んだ状態にする
            p = self.drag_mid_file()
            import subprocess
            if IS_MAC:
                subprocess.Popen(["open", "-R", p])
            elif IS_WIN:
                subprocess.Popen(["explorer", "/select,", p])
            else:
                subprocess.Popen(["xdg-open", os.path.dirname(p)])
            self.status(tr("MIDIファイルを用意しました。表示されたファイルを DAW のトラックへドラッグしてください: ") + p)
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
        instr = self.make_instr(sr)
        if self.out[0] == "midi":
            self.status(tr("MIDI出力中のため、内蔵ドラム音源で書き出します"))
        self.exporting = True
        self.export_prog = 0.0
        self.export_err = None
        song = self.export_song()
        in_order = self.song.uses_order()

        def work():
            try:
                seq = Sequencer(song, sr, 0, 0, song.total(), False)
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
                self.exporting = False

        threading.Thread(target=work, daemon=True).start()

        def watch():
            if self.exporting:
                self.status(tr("WAV書き出し中… %d%%") % int(self.export_prog * 100))
                self.root.after(150, watch)
            else:
                if self.export_err:
                    messagebox.showerror(APP, tr("書き出せませんでした:\n%s") % self.export_err)
                else:
                    self.status((tr("曲順どおりに") if in_order else "") + tr("WAVを書き出しました: ") + p)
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

    def show_licenses(self):
        """Tsucchi の利用規約と、同梱ライブラリのライセンス (アプリに同梱した LICENSE.txt / THIRD_PARTY_NOTICES.txt)"""
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        txt = []
        for nm in ("LICENSE.txt", "THIRD_PARTY_NOTICES.txt"):
            try:
                with open(os.path.join(base, nm), encoding="utf-8") as f:
                    txt.append(f.read())
            except OSError:
                if nm == "THIRD_PARTY_NOTICES.txt":
                    txt.append(tr("(同梱ライブラリのライセンス一覧は、配布用のビルドに含まれます)"))
        top = tk.Toplevel(self.root, bg=C_BAR)
        top.title(tr("ライセンス情報"))
        top.transient(self.root)
        fr = ttk.Frame(top)
        fr.pack(fill="both", expand=True)
        t = tk.Text(fr, width=90, height=36, wrap="word", font=FONT, padx=16, pady=12,
                    bg=C_PANEL, fg=C_TEXT, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(fr, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.insert("1.0", ("\n\n").join(txt))
        t.config(state="disabled")
        sb.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)

    def save_tap_sound(self):
        self.cfg["tap_sound"] = bool(self._tapsnd_var.get())
        save_config(self.cfg)

    def ui_engine(self):
        """確認音・試聴用のオーディオ。MIDI出力を選んでいても、パソコンのスピーカーから鳴らす"""
        if not self.audio_ok():
            return None
        if self.engine is None:
            try:
                self.engine = AudioEngine(self.cfg.get("audio_device"))
            except Exception:
                return None
            if self.out[0] != "synth":
                self.engine.paused = True
        return self.engine

    def tap_sound(self, kind):
        """タップ拍子の確認音"""
        if not self.cfg.get("tap_sound", True):
            return
        eng = self.ui_engine()
        try:
            if eng is not None:
                eng.ui_sound(kind)
        except Exception:
            pass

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
    main()
