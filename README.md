# Tsucchi — Simple Drum Seq

**English** | [日本語](README.ja.md) | [Website](https://mackie1985.github.io/Drumseq/)

<img src="assets/icon.png" width="128" align="right" alt="Tsucchi icon">

**A simple MIDI sequencer made only for drum tracks.**
Runs on Windows, macOS (Apple silicon and Intel) and Linux. Free.

Quick, grid-based drum programming in the spirit of classic step sequencers, plus a few things
drummers actually need: odd meters you can tap in, recording from MIDI pads, and a drum sampler
that takes your own WAV files.

Try Tap Meter in your browser: https://mackie1985.github.io/Drumseq/

<p align="center"><img src="docs/screenshot-main-en.png" width="820" alt="Tsucchi main window"></p>

## How Tap Meter works (video)

<!-- EN_VIDEO: ここに英語の動画の URL (https://github.com/user-attachments/assets/...) を入れる -->
Watch it on the website: https://mackie1985.github.io/Drumseq/


## What it does

**Programming**
- Click and drag on the grid to place hits (Shift for accents, Ctrl or Option on Mac for ghost notes)
- Select mode: box-select, move, copy and paste; duplicate, insert and delete bars; undo and redo
- Draw velocities in the lane below, and humanize per drum (variation and accents on group starts)
- Grid from 1/4 to 1/32 with triplets, swing on 8ths or 16ths

**Meter and tempo**
- Change meter and tempo anywhere in the song (7/8, or a repeating 3/16 3/16 2/16)
- Beat groupings such as 3+3+2 or 3+3+2+2 shade the grid so you can see the beat
- **Tap Tempo** and **Tap Meter**: tap J for the start of each group and F for the other notes, and the meter is set

**Song builder**
- Turn bars into named sections (Intro, Verse, Chorus…) and put them in order with repeats
- Play and export (MIDI, WAV, Drag to DAW) the whole song in that order. Section names become MIDI markers
- The pattern library has Intro, Verse, Pre-chorus and Chorus versions of every meter and genre, inserted as ready-made sections

**MIDI pads**
- Pads play their sound and light up the row they're mapped to
- Real-time recording snapped to the grid (layer on each loop) and step recording

**Sound**
- **Built-in drum sampler**: click a part of the kit picture and load your own WAV for each articulation.
  Adjust volume, pan and pitch, add parts, and save the kit. Empty slots use the built-in sounds
- **MIDI output**: drive your DAW or drum software (BFD and others) through the virtual port "Tsucchi"
- Drum maps: change the output note per row to match any drum library

**Files**
- MIDI file (.mid, channel 10) export and import, including meter and tempo changes
- Audio (.wav) export

**Also**
- Dark and light themes, Japanese and English (Settings menu)

<p align="center"><img src="docs/screenshot-kit-en.png" width="720" alt="Drum kit sampler window"></p>

## Download

Open the [Releases](../../releases) page and download the file for your computer from "Assets".

| OS | File | How to start |
|---|---|---|
| Windows | `Tsucchi-Windows.zip` | Double-click `Tsucchi.exe` |
| macOS (Apple silicon) | `Tsucchi-macOS-AppleSilicon.zip` | Right-click `Tsucchi.app` → Open |
| macOS (Intel) | `Tsucchi-macOS-Intel.zip` | Same as above. Also runs on Apple silicon Macs through Rosetta |
| Linux | `Tsucchi-Linux.tar.gz` | `./Tsucchi`. For sound: `sudo apt install libportaudio2` |

Not sure which Mac you have? Open Apple menu → About This Mac. "Chip: Apple M…" means Apple silicon;
"Processor: … Intel" means Intel.

### Opening it the first time

The app is not signed, so your OS warns you the first time.

- **macOS**: right-click the app → Open → Open. If it still won't open, go to System Settings →
  Privacy & Security and click Open Anyway. If you see "is damaged and can't be opened", run
  `xattr -dr com.apple.quarantine Tsucchi.app` in Terminal, then open it
- **Windows**: if you see "Windows protected your PC", click More info → Run anyway

## Getting started

1. Click the grid to place hits. Space plays and stops, Enter goes back to the start
2. Tap "Tap Tempo" in quarter notes to set the tempo
3. For odd meters, press "Tap Meter" and tap one bar: J for group starts, F for the rest
4. Click "Kit…" to load your own drum samples
5. File → Export MIDI to take it into your DAW

Help → How to use in the app covers everything else.

## Playing external drum software (BFD3 and others)

1. Set the source to "MIDI: Create virtual port "Tsucchi""
2. In your drum software (standalone or in a DAW), choose "Tsucchi" as the MIDI input
3. If instruments don't line up, change the keymap in your drum software (in BFD3, "Logic X" is close to GM),
   or right-click a row in Tsucchi → Change output note, then Kit → Save drum map

## License

Tsucchi is free to use for personal and commercial music production. Songs, MIDI, WAV and other files you
make with it are yours.

The source code is published for viewing only; it is not open source. Modifying, redistributing, selling
and reverse engineering are not permitted. See [LICENSE.txt](LICENSE.txt).

Licenses of bundled software (Python, numpy and others) are in `THIRD_PARTY_NOTICES.txt` in the download,
and in the app under Help → Licenses.

Bug reports and requests are welcome in [Issues](../../issues).

Copyright (c) 2026 Studio Doreddo (mackie1985). All rights reserved.

---

## Notes for developers

```
pip install -r requirements.txt     # needed for sound (not for editing and saving)
python DrumSeq.py
```

On Linux you also need `sudo apt install python3-tk libportaudio2`; with Homebrew Python on Mac, `brew install python-tk`.

`.github/workflows/build.yml` builds for Windows, macOS (Intel and Apple silicon) and Linux on GitHub Actions.

- Every push to `main` builds the app; download it from "Artifacts" on the Actions run page
- Publishing a release (tag such as `v1.0.0`) attaches each OS's file to the release as soon as it's built
- `THIRD_PARTY_NOTICES.txt` is generated on every build by `tools/make_notices.py`
- The website in `docs/` is generated by `tools/build_site.py` and served by GitHub Pages. Screenshots: `docs/screenshot-main-en.png`, `docs/screenshot-kit-en.png` (and `-ja`)
