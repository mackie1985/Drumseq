# DrumSeq

ドラムトラックの打ち込みだけに絞った MIDI シーケンサーです。Windows / macOS / Linux で動きます。

- グリッドをクリックやドラッグして打ち込み (Shift でアクセント、Ctrl / Mac は Option でゴースト)
- ベロシティレーンをなぞって強弱を一括調整
- 小節単位のコピー・貼り付け・複製・挿入・削除、元に戻す / やり直し
- グリッド 1/4〜1/32・3連、スウィング (8分 / 16分)
- 音源: 内蔵ドラム音源 / VST3・AU プラグイン / MIDI出力
- 書き出し: MIDI (.mid, ch10) / オーディオ (.wav)、MIDI の読み込み

## ダウンロードして使う (Python 不要)

[Releases](../../releases) ページから、使っている OS のファイルをダウンロードしてください。

| OS | ファイル | 起動のしかた |
|---|---|---|
| Windows | `DrumSeq-Windows.zip` | 展開して `DrumSeq.exe` をダブルクリック。「Windows によって PC が保護されました」と出たら「詳細情報 → 実行」 |
| macOS (M1 以降の Apple シリコン) | `DrumSeq-macOS-AppleSilicon.zip` | 展開して `DrumSeq.app` を右クリック →「開く」。初回だけ確認が出ます |
| macOS (Intel) | `DrumSeq-macOS-Intel.zip` | 同上 |
| Linux | `DrumSeq-Linux.tar.gz` | 展開して `./DrumSeq`。音を出すには `sudo apt install libportaudio2` |

署名していないアプリのため、初回起動時に OS の警告が出ます。

## Python から直接動かす

```
pip install -r requirements.txt     # 音を出すのに必要 (打ち込み・保存だけなら不要)
python DrumSeq.py
```

Linux では `sudo apt install python3-tk libportaudio2` も必要です。
Mac で Homebrew の Python を使う場合は `brew install python-tk` が必要です。

## ビルドのしくみ

`.github/workflows/build.yml` が GitHub Actions で Windows / macOS (Apple シリコン・Intel) / Linux 向けにビルドします。

- `main` にプッシュするたびにビルドされ、Actions の実行結果ページの「Artifacts」からダウンロードできます
- `v1.0.0` のように `v` で始まるタグをプッシュすると、Releases ページに公開されます

```
git tag v1.0.0
git push origin v1.0.0
```

どちらの Mac か分からないときは、アップルメニュー →「この Mac について」で「チップ」が Apple M〜 なら Apple シリコン、「プロセッサ」が Intel なら Intel 版です。
