# Tsucchi — Simple Drum Seq

<img src="assets/icon.png" width="128" align="right" alt="Tsucchi のアイコン">

ドラムトラックの打ち込みだけに絞った MIDI シーケンサーです。Windows / macOS / Linux で動きます。

- グリッドをクリックやドラッグして打ち込み (Shift でアクセント、Ctrl / Mac は Option でゴースト)
- ベロシティレーンをなぞって強弱を一括調整
- 小節単位のコピー・貼り付け・複製・挿入・削除、元に戻す / やり直し
- グリッド 1/4〜1/32・3連、スウィング (8分 / 16分)
- タップテンポ (クリック / T キー / MIDI パッド)。1拍目を区別して叩くと拍子も自動で設定
- 音源: 内蔵ドラム音源 / MIDI 出力 (仮想ポート「Tsucchi」で DAW や BFD などの音源を鳴らせます)
- ドラムマップ: 行ごとに送るノート番号を変えて、どんなドラム音源にも合わせられる
- 書き出し: MIDI (.mid, ch10) / オーディオ (.wav)、MIDI の読み込み

## ダウンロードして使う (Python 不要)

[Releases](../../releases) ページから、使っている OS のファイルをダウンロードしてください。

| OS | ファイル | 起動のしかた |
|---|---|---|
| Windows | `Tsucchi-Windows.zip` | 展開して `Tsucchi.exe` をダブルクリック。「Windows によって PC が保護されました」と出たら「詳細情報 → 実行」 |
| macOS (Intel) | `Tsucchi-macOS-Intel.zip` | 展開して `Tsucchi.app` を右クリック →「開く」。M1 以降の Mac でも Rosetta で動きます |
| macOS (Apple シリコン) | `Tsucchi-macOS-AppleSilicon.zip` | 同上 (ビルドできたリリースのみ) |
| Linux | `Tsucchi-Linux.tar.gz` | 展開して `./Tsucchi`。音を出すには `sudo apt install libportaudio2` |

署名していないアプリのため、初回起動時に OS の警告が出ます。
Mac で「壊れているため開けません」と出たときは、ターミナルで `xattr -dr com.apple.quarantine Tsucchi.app` を実行してから開いてください。

どちらの Mac か分からないときは、アップルメニュー →「この Mac について」で「チップ」が Apple M〜 なら Apple シリコン、「プロセッサ」が Intel なら Intel 版です。

## 外部のドラム音源 (BFD3 など) で鳴らす

1. 音源を「MIDI: 仮想ポート「Tsucchi」を作成」にする
2. ドラム音源 (単体版や DAW) の MIDI 入力に「Tsucchi」を選ぶ
3. 楽器の割り当てが合わないときは、音源側のキーマップを変えるか (BFD3 は「Logic X」が GM 配列にほぼ一致)、Tsucchi の行を右クリック →「送るノート番号を変更」で合わせ、キット →「ドラムマップを保存」

## Python から直接動かす

```
pip install -r requirements.txt     # 音を出すのに必要 (打ち込み・保存だけなら不要)
python DrumSeq.py
```

Linux では `sudo apt install python3-tk libportaudio2` も必要です。
Mac で Homebrew の Python を使う場合は `brew install python-tk` が必要です。

## ビルドのしくみ

`.github/workflows/build.yml` が GitHub Actions で Windows / macOS (Intel・Apple シリコン) / Linux 向けにビルドします。

- `main` にプッシュするたびにビルドされ、Actions の実行結果ページの「Artifacts」からダウンロードできます
- Releases ページで「Draft a new release」→ タグに `v1.0.0` のような名前を入れて「Publish release」すると、各 OS のファイルが出来しだいリリースに添付されます
- アイコンは `assets/` (icon.ico / icon.icns / icon.png / icon.svg)
