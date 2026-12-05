# Tsucchi — Simple Drum Seq

<img src="assets/icon.png" width="128" align="right" alt="Tsucchi のアイコン">

**ドラムの打ち込みだけに絞った、シンプルな MIDI シーケンサー。**
Windows / macOS (Apple シリコン・Intel) / Linux で動きます。無料です。

昔ながらの「Cherry」のような打ち込みの手軽さで、変拍子もタップで決められて、
MIDI パッドからの録音や、自分の WAV を割り当てるドラムサンプラーまで、ドラムのための機能だけを入れています。

<p align="center"><img src="assets/screenshot-main.png" width="820" alt="Tsucchi のメイン画面"></p>
## タップ拍子の使い方 (動画)


https://github.com/user-attachments/assets/88ee749d-2cc6-4e96-989b-987d8608eb57


## できること

**打ち込み**
- グリッドをクリック・ドラッグで打ち込み (Shift でアクセント、Ctrl / Mac は Option でゴースト)
- 選択モードで囲んで選択・移動・コピー・貼り付け、小節単位の複製・挿入・削除、元に戻す / やり直し
- ベロシティレーンをなぞって強弱を一括調整、音色ごとのヒューマナイズ (ばらつき・拍の頭の強調)
- グリッド 1/4〜1/32・3連、スウィング (8分 / 16分)

**拍子とテンポ**
- 曲の途中で拍子・テンポを変更 (7/8、3/16 3/16 2/16 のような並びのくり返しも)
- 3+3+2 や 3+3+2+2 などの拍のまとまりを、グリッドの線と色分けで表示
- **タップテンポ** と **タップ拍子** (J = まとまりの頭、F = それ以外を叩くだけで拍子が決まる)

**MIDI パッド**
- 叩くとその音が鳴り、割り当てた行が光る (パッドの割り当て確認に)
- リアルタイム録音 (グリッドに合わせて記録、ループで重ね録り) と、ステップ録音

**音源**
- **内蔵ドラムサンプラー**: キットの絵の部位をクリックして、叩き方ごとに自分の WAV を割り当て。
  音量・パン・音程の調整、部位の追加、キットの保存ができます。割り当てのない音は内蔵音源で鳴ります
- **MIDI 出力**: 仮想ポート「Tsucchi」で、DAW や BFD などのドラム音源を鳴らせます
- ドラムマップで、行ごとに送るノート番号を変えて、どんなドラム音源にも合わせられます

**読み書き**
- MIDI ファイル (.mid、ch10) の書き出し・読み込み (曲の途中の拍子・テンポ変更も含む)
- オーディオ (.wav) の書き出し

**そのほか**
- ダーク / ライトテーマ、日本語 / English (設定メニュー)

<p align="center"><img src="assets/screenshot-kit.png" width="720" alt="ドラムキット (サンプラー) の画面"></p>

## ダウンロード

[Releases](../../releases) ページの「Assets」から、使っている OS のファイルをダウンロードして展開してください。

| OS | ファイル | 起動のしかた |
|---|---|---|
| Windows | `Tsucchi-Windows.zip` | `Tsucchi.exe` をダブルクリック |
| macOS (Apple シリコン) | `Tsucchi-macOS-AppleSilicon.zip` | `Tsucchi.app` を右クリック →「開く」 |
| macOS (Intel) | `Tsucchi-macOS-Intel.zip` | 同上。Apple シリコンの Mac でも Rosetta で動きます |
| Linux | `Tsucchi-Linux.tar.gz` | `./Tsucchi`。音を出すには `sudo apt install libportaudio2` |

どちらの Mac か分からないときは、アップルメニュー →「この Mac について」を見てください。
「チップ」が Apple M〜 なら Apple シリコン、「プロセッサ」が Intel なら Intel 版です。

### 初めて起動するとき

署名していないアプリなので、初回だけ OS の警告が出ます。

- **macOS**: アプリを右クリック →「開く」→「開く」。開けないときは、システム設定 →「プライバシーとセキュリティ」→「このまま開く」。
  「壊れているため開けません」と出たときは、ターミナルで `xattr -dr com.apple.quarantine Tsucchi.app` を実行してから開いてください
- **Windows**: 「Windows によって PC が保護されました」と出たら、「詳細情報」→「実行」

## はじめの一歩

1. グリッドをクリックして打ち込み、Space で再生 / 停止、Enter で先頭へ
2. 「タップテンポ」を4分音符で叩いてテンポを決める
3. 変拍子なら「タップ拍子」を押して、J (まとまりの頭) と F (それ以外) で1小節分を叩く
4. 「キット…」で自分のドラムの WAV を割り当てる
5. 「ファイル → MIDI ファイルに書き出し」で DAW へ

くわしい操作は、アプリの「ヘルプ → 操作方法」にまとめてあります。

## 外部のドラム音源 (BFD3 など) で鳴らす

1. 音源を「MIDI: 仮想ポート「Tsucchi」を作成」にする
2. ドラム音源 (単体版や DAW) の MIDI 入力に「Tsucchi」を選ぶ
3. 楽器の割り当てが合わないときは、音源側のキーマップを変えるか (BFD3 は「Logic X」が GM 配列にほぼ一致)、
   Tsucchi の行を右クリック →「送るノート番号を変更」で合わせ、キット →「ドラムマップを保存」

## ライセンス

Tsucchi は無料で使えます (個人・商用の音楽制作に)。作った曲や MIDI・WAV などのデータは、作った人のものです。

ソースコードは閲覧用に公開していますが、オープンソースではありません。
改変・再配布・販売・リバースエンジニアリングは禁止です。詳しくは [LICENSE.txt](LICENSE.txt) を見てください。

同梱しているほかのソフトウェア (Python、numpy など) のライセンスは、配布ファイルに入っている
`THIRD_PARTY_NOTICES.txt` と、アプリの「ヘルプ → ライセンス情報」で見られます。

不具合の報告や要望は [Issues](../../issues) へどうぞ。

Copyright (c) 2026 Studio Doreddo (mackie1985). All rights reserved.

---

## English

**Tsucchi** is a simple, free MIDI sequencer just for drum tracks, for Windows, macOS and Linux.

- Grid entry with accents and ghost notes, selection, copy and paste, velocity lane, humanize
- Meter and tempo changes mid-song, beat groupings such as 3+3+2, **Tap Tempo** and **Tap Meter**
- Real-time and step recording from MIDI pads
- Built-in drum sampler: assign your own WAV files to each part of the kit picture
- MIDI output through the virtual port "Tsucchi" to drive your DAW or drum software
- MIDI file import / export, WAV export, dark / light theme, Japanese / English

Download the file for your OS from [Releases](../../releases). The app is not signed:
on macOS right-click the app → Open; on Windows click "More info" → "Run anyway".

Free to use for personal and commercial music production. The source is published for viewing only;
modification, redistribution and resale are not permitted. See [LICENSE.txt](LICENSE.txt).

---

## 開発者向けメモ

```
pip install -r requirements.txt     # 音を出すのに必要 (打ち込み・保存だけなら不要)
python DrumSeq.py
```

Linux では `sudo apt install python3-tk libportaudio2`、Mac で Homebrew の Python を使う場合は `brew install python-tk` も必要です。

`.github/workflows/build.yml` が GitHub Actions で Windows / macOS (Intel・Apple シリコン) / Linux 向けにビルドします。

- `main` にプッシュするたびにビルドされ、Actions の実行結果ページの「Artifacts」からダウンロードできます
- Releases ページで「Draft a new release」→ タグに `v1.0.0` のような名前を入れて「Publish release」すると、
  各 OS のファイルが出来しだいリリースに添付されます
- 同梱ライブラリのライセンス一覧 (`THIRD_PARTY_NOTICES.txt`) は、ビルドのたびに `tools/make_notices.py` が作ります
