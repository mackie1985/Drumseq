"""GitHub Pages 用の紹介ページ (docs/index.html = 英語、docs/ja.html = 日本語) を作る。

    python tools/build_site.py

文章は下の TEXT にまとめてあり、両方のページは同じ見た目・同じ仕組みで作られる。
先頭のパターン集のデータと個数 ({count}) は docs/grooves/ から読む (tools/build_grooves.py で作る)。
"""
import html
import json
import os

REPO = "https://github.com/mackie1985/Drumseq"
RELEASES = REPO + "/releases/latest"
DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
with open(os.path.join(DOCS, "grooves", "index.json"), encoding="utf-8") as _f:
    GROOVES = json.load(_f)
COUNT = "{:,}".format(GROOVES["count"])

TEXT = {
    "en": dict(
        lang="en", file="index.html", other="ja.html", other_label="日本語",
        title="Tsucchi — a free drum sequencer with %s grooves for odd meters" % COUNT,
        desc="A free MIDI sequencer just for drum tracks, with %s ready-made grooves built for odd meters. "
             "Listen to them here, then drag them into your DAW." % COUNT,
        nav_dl="Download", nav_src="GitHub",
        h1="%s drum grooves built for odd meters." % COUNT,
        lead="Tsucchi is a free drum sequencer that comes with the grooves. Pick a meter and a style, "
             "add a verse or a chorus version, and drag it into your DAW as MIDI.",
        lib_title="Hear any of them",
        lib_meter="Meter", lib_style="Style", lib_variant="Variation",
        lib_play="Play", lib_stop="Stop", lib_random="Random groove",
        lib_no="No. %s of %s", lib_err="The groove didn't load. Check your connection and try again.",
        tap_h="Your own meter? Just tap it.",
        tap_p="Set 3+3+2 by tapping it, not by doing the math.",
        cta="Download for free", cta_sub="Windows, macOS and Linux",
        demo_title="Try Tap Meter right here",
        demo_help="Tap one bar: <kbd>J</kbd> for the start of each group, <kbd>F</kbd> for every other note. "
                  "Each tap is an 8th note, and rhythm doesn't matter. Stop to confirm.",
        demo_idle="Waiting for your first tap",
        demo_wait="Stop tapping to confirm",
        demo_done="Set to",
        demo_reset="Clear",
        demo_try="Try these",
        demo_presets=[("J F F J F F J F", "4/4 (3+3+2)"), ("J F J F J F F", "2+2+3/8"),
                      ("J F F J F F J F F J F", "3+3+3+2/8")],
        key_f="other notes", key_j="group start",
        shot_alt="Tsucchi main window",
        feat_h="Everything a drum part needs, nothing else",
        feats=[
            ("Draw beats on a grid", "Click and drag to place hits, Shift for accents, Option or Ctrl for ghost notes. "
             "Select, copy, nudge and draw velocities in the lane below."),
            ("Change meter and tempo anywhere", "7/8 in bar 9, 120 BPM in bar 17, or a repeating 3/16 3/16 2/16. "
             "Groupings like 3+3+2 shade the grid so you can see the beat."),
            ("Record from MIDI pads", "Pads light up the row they play. Record in real time snapped to the grid, "
             "or step through one hit at a time."),
            ("Humanize per drum", "Add a little variation and accent the start of each group, "
             "with different amounts for hi-hats, snares and kicks."),
            ("Send it anywhere", "Play your drum software over MIDI, export MIDI with "
             "meter and tempo changes, or render a WAV."),
        ],
        kit_h="A drum sampler that looks like a drum kit",
        kit_p="Click the snare, the ride or the hi-hat and load your own WAV for each way of hitting it: "
              "head, rim, bell, closed, open. Set volume, pan and pitch, add more toms and cymbals with a right-click, "
              "and save the kit. Anything you leave empty plays the built-in sounds.",
        kit_alt="Tsucchi drum kit sampler",
        video_h="Watch how Tap Meter works", video_src="tap-meter-en.mp4",
        dl_h="Download",
        dl_p="Free to use for personal and commercial music. Pick the file for your computer on the Releases page. "
             "Macs with Apple silicon (M1 and later) run the Intel version through Rosetta.",
        dl_rows=[("Windows", "Tsucchi-Windows.zip"), ("Mac, Intel or Apple silicon", "Tsucchi-macOS-Intel.zip"),
                 ("Linux", "Tsucchi-Linux.tar.gz")],
        dl_btn="Open the Releases page",
        first_h="Opening it the first time",
        first=[("macOS", "Right-click Tsucchi.app, choose Open, then Open again. If it still won't open, "
                         "go to System Settings, Privacy &amp; Security, and click Open Anyway."),
               ("Windows", "If you see “Windows protected your PC”, click More info, then Run anyway.")],
        lic="Tsucchi is free to use. The source is published for viewing only; modifying, redistributing or "
            "selling it is not allowed. Songs and files you make are yours. "
            "<a href=\"%s/blob/main/LICENSE.txt\">License</a>" % REPO,
        sound="Drum sounds on this page: MuseScore General "
              "(<a href=\"grooves/kit/LICENSE.txt\">MIT License</a>), the same kit that is built into Tsucchi.",
        copy="© 2026 Studio Doreddo",
        msgs=dict(groups="groups of %s"),
    ),
    "ja": dict(
        lang="ja", file="ja.html", other="index.html", other_label="English",
        title="Tsucchi — 変拍子に強い %s パターン入りの無料ドラムシーケンサー" % COUNT,
        desc="変拍子に強いドラムパターンが %s 個入った、無料の MIDI シーケンサー。"
             "このページで試聴して、アプリから DAW へドラッグで持っていけます。" % COUNT,
        nav_dl="ダウンロード", nav_src="GitHub",
        h1="変拍子に強い<br>ドラムパターン<br>%s個。" % COUNT,
        lead="Tsucchi は、パターン集が入った無料のドラムシーケンサーです。"
             "拍子とジャンルを選び、Aメロやサビの形を足して、MIDI のまま DAW へドラッグできます。",
        lib_title="ここで試聴できます",
        lib_meter="拍子", lib_style="ジャンル", lib_variant="形",
        lib_play="再生", lib_stop="止める", lib_random="おまかせ再生",
        lib_no="%s / %s", lib_err="パターンを読み込めませんでした。通信を確かめて、もう一度押してください。",
        tap_h="自分の拍子は、<br>叩いて決める。",
        tap_p="3+3+2 も、計算しないで叩くだけで設定できます。",
        cta="無料でダウンロード", cta_sub="Windows / macOS / Linux",
        demo_title="ここでタップ拍子を試せます",
        demo_help="1小節分を叩いてください。<kbd>J</kbd> がまとまりの頭、<kbd>F</kbd> がそれ以外。"
                  "1打は8分音符で、リズムは関係ありません。手を止めると決まります。",
        demo_idle="最初の1打を待っています",
        demo_wait="手を止めると決定します",
        demo_done="決定:",
        demo_reset="クリア",
        demo_try="例",
        demo_presets=[("J F F J F F J F", "4/4 (3+3+2)"), ("J F J F J F F", "2+2+3/8"),
                      ("J F F J F F J F F J F", "3+3+3+2/8")],
        key_f="それ以外", key_j="まとまりの頭",
        shot_alt="Tsucchi のメイン画面",
        feat_h="ドラムに要るものだけ",
        feats=[
            ("グリッドに打ち込む", "クリックとドラッグでノートを置き、Shift でアクセント、Option / Ctrl でゴースト。"
             "選択・コピー・移動、下のレーンをなぞってベロシティも。"),
            ("どこでも拍子とテンポを変える", "9小節目から 7/8、17小節目から 120 BPM、3/16 3/16 2/16 のくり返しも。"
             "3+3+2 などのまとまりはグリッドの色分けで見えます。"),
            ("MIDI パッドで録音", "叩いたパッドの行が光るので割り当ても一目で分かります。"
             "グリッドに合わせたリアルタイム録音と、1打ずつのステップ録音。"),
            ("音色ごとのヒューマナイズ", "強さのばらつきと、まとまりの頭の強調を、ハイハット・スネア・キックで別々に。"),
            ("どこへでも持っていく", "MIDI で BFD や DAW の音源を鳴らし、"
             "拍子・テンポ変更ごと MIDI に書き出し、WAV にも。"),
        ],
        kit_h="ドラムセットの形をしたサンプラー",
        kit_p="スネアやライド、ハイハットをクリックして、ヘッド・リム・ベル・クローズ・オープンなど叩き方ごとに自分の WAV を割り当て。"
              "音量・パン・音程を調整し、右クリックでタムやシンバルを足して、キットとして保存できます。"
              "割り当てていない音は内蔵音源で鳴ります。",
        kit_alt="Tsucchi のドラムキット (サンプラー) 画面",
        video_h="動画で見る", video_src="tap-meter-ja.mp4",
        dl_h="ダウンロード",
        dl_p="個人でも商用の音楽制作でも無料で使えます。Releases ページから、お使いのパソコンのファイルを選んでください。"
             "Apple シリコン (M1 以降) の Mac では、Intel 版が Rosetta で動きます。",
        dl_rows=[("Windows", "Tsucchi-Windows.zip"), ("Mac (Intel / Apple シリコン)", "Tsucchi-macOS-Intel.zip"),
                 ("Linux", "Tsucchi-Linux.tar.gz")],
        dl_btn="Releases ページを開く",
        first_h="初めて開くとき",
        first=[("macOS", "Tsucchi.app を右クリックして「開く」をもう一度「開く」。それでも開けないときは、"
                         "システム設定の「プライバシーとセキュリティ」で「このまま開く」。"),
               ("Windows", "「Windows によって PC が保護されました」と出たら、「詳細情報」から「実行」。")],
        lic="Tsucchi は無料で使えます。ソースコードは閲覧用の公開で、改変・再配布・販売はできません。"
            "作った曲やファイルはあなたのものです。<a href=\"%s/blob/main/LICENSE.txt\">利用規約</a>" % REPO,
        sound="このページのドラムの音は、Tsucchi の内蔵キットと同じ MuseScore General "
              "(<a href=\"grooves/kit/LICENSE.txt\">MIT ライセンス</a>) です。",
        copy="© 2026 Studio Doreddo",
        msgs=dict(groups="まとまり %s"),
    ),
}

CSS = r"""
:root{
  --bg:#16181d; --raise:#1f2229; --line:#2e333d; --ink:#eceef2; --dim:#9aa1ad;
  --acc:#ff8a3d; --band-a:#232730; --band-b:#353b48; --head:#ff8a3d;
  --font:"Bricolage Grotesque","Zen Kaku Gothic New",system-ui,sans-serif;
}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--ink);font-family:var(--font);font-size:17px;line-height:1.6;
  -webkit-font-smoothing:antialiased}
body{margin:0}
a{color:var(--acc);text-underline-offset:3px}
a:focus-visible,button:focus-visible{outline:2px solid var(--acc);outline-offset:3px;border-radius:6px}
img,video{max-width:100%;display:block}
.wrap{max-width:1120px;margin:0 auto;padding:0 28px}
header.top{display:flex;align-items:center;gap:14px;padding:22px 0}
header.top img{width:40px;height:40px}
header.top .name{font-weight:700;font-size:1.25rem;letter-spacing:-.01em}
header.top nav{margin-left:auto;display:flex;gap:22px;font-size:.95rem;white-space:nowrap}
header.top nav a{color:var(--dim);text-decoration:none}
header.top nav a:hover{color:var(--ink)}

/* ヒーロー: 見出しと、その場で試聴できるパターン集 */
.hero{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:56px;align-items:center;padding:48px 0 72px}
.hero h1{font-size:clamp(2.5rem,4.9vw,3.9rem);line-height:1.04;letter-spacing:-.035em;margin:0 0 22px;font-weight:800}
:lang(ja) .hero h1{letter-spacing:-.02em;line-height:1.18;font-size:clamp(2.1rem,4.4vw,3.5rem);word-break:keep-all;overflow-wrap:anywhere}
.hero p.lead{font-size:1.15rem;color:#c9cdd5;max-width:30em;margin:0 0 30px}
.cta{display:inline-flex;flex-direction:column;background:var(--acc);color:#1a1208;text-decoration:none;
  padding:14px 24px;border-radius:14px;font-weight:700;font-size:1.05rem}
.cta small{font-weight:500;font-size:.8rem;opacity:.75}
.cta:hover{background:#ff9d5c}

.lib{background:var(--raise);border:1px solid var(--line);border-radius:22px;padding:24px}
.lib .top{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin:0 0 14px}
.lib h2{font-size:1.05rem;margin:0;font-weight:700;white-space:nowrap}
.lib .no{color:var(--dim);font-size:.88rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.lib .pick{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-bottom:14px}
.lib label{display:block;color:var(--dim);font-size:.82rem}
.lib select{display:block;width:100%;margin-top:3px;font:inherit;font-size:.95rem;color:var(--ink);background:#2b303a;
  border:1px solid var(--line);border-radius:10px;padding:9px 10px;text-overflow:ellipsis}
.lib .grid{background:#181a20;border:1px solid var(--line);border-radius:12px;overflow:hidden;height:252px}
.lib .grid svg{display:block}
.lib .grid text{font-family:var(--font);font-size:12px;fill:var(--ink)}
.lib .btns{display:flex;flex-wrap:wrap;gap:12px;margin-top:16px}
.lib .btns button{font:inherit;font-weight:700;border-radius:12px;padding:10px 20px;cursor:pointer;color:var(--ink);
  background:none;border:1px solid var(--line)}
.lib .btns button:hover{border-color:var(--acc)}
.lib .btns .play{min-width:7.2em;border-color:var(--acc);color:var(--acc)}
.lib .btns .play.on{background:var(--acc);color:#1a1208}
.lib .err{color:var(--acc);font-size:.9rem;margin:12px 0 0}

.tap{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,6fr);gap:56px;align-items:center}
.tap h2.big{margin-bottom:14px}
.tap p.sub{color:#c3c8d1;font-size:1.1rem;margin:0;max-width:26em}
.demo{background:var(--raise);border:1px solid var(--line);border-radius:22px;padding:26px}
.demo h2{font-size:1.05rem;margin:0 0 6px;font-weight:700}
.demo .help{color:var(--dim);font-size:.92rem;margin:0 0 20px}
kbd{font-family:inherit;font-weight:700;background:#2b303a;border:1px solid var(--line);border-bottom-width:3px;
  border-radius:6px;padding:0 7px;color:var(--ink)}
.track{display:flex;gap:4px;min-height:92px;align-items:stretch;margin-bottom:8px}
.grp{display:flex;border-radius:12px;padding:0 4px;position:relative;transition:background .2s}
.grp:nth-child(odd){background:var(--band-a)} .grp:nth-child(even){background:var(--band-b)}
.grp .n{position:absolute;top:-1.55em;left:0;right:0;text-align:center;color:var(--acc);font-weight:700;font-size:.9rem}
.cell{width:38px;display:grid;place-items:center}
.cell i{display:block;width:10px;height:10px;border-radius:50%;background:var(--dim)}
.cell.h i{width:22px;height:22px;background:var(--head)}
.cell.new i{animation:pop .25s ease-out}
@keyframes pop{from{transform:scale(1.7)}to{transform:scale(1)}}
.track-wrap{padding-top:1.7em;overflow-x:auto}
.empty{color:var(--dim);font-size:.95rem;align-self:center}
.readout{display:flex;align-items:baseline;gap:12px;min-height:3.2rem;margin:6px 0 18px}
.readout .lab{color:var(--dim);font-size:.95rem}
.readout .val{font-size:2rem;font-weight:800;letter-spacing:-.02em;color:var(--ink)}
.readout.done .val{color:var(--acc)}
.meter-bar{height:4px;background:var(--line);border-radius:2px;overflow:hidden;margin-bottom:20px}
.meter-bar span{display:block;height:100%;width:0;background:var(--acc)}
.keys{display:flex;gap:14px;align-items:flex-end}
.key{flex:1;max-width:150px;border:1px solid var(--line);border-bottom-width:5px;background:#2b303a;color:var(--ink);
  border-radius:16px;padding:14px 10px 10px;font:inherit;cursor:pointer;text-align:center}
.key b{display:block;font-size:2rem;line-height:1}
.key span{font-size:.82rem;color:var(--dim)}
.key.j{border-color:#7a4a28;background:#3a2a1f}
.key.j span{color:var(--acc)}
.key.down{transform:translateY(3px);border-bottom-width:2px}
.key.j.down{background:var(--acc);color:#1a1208}
.key.j.down span{color:#1a1208}
.side{margin-left:auto;display:flex;flex-direction:column;gap:8px;align-items:flex-end}
.reset{background:none;border:1px solid var(--line);color:var(--dim);border-radius:10px;padding:6px 12px;font:inherit;
  font-size:.85rem;cursor:pointer}
.presets{font-size:.85rem;color:var(--dim);margin-top:18px}
.presets button{background:none;border:none;color:var(--ink);font:inherit;cursor:pointer;padding:2px 0;
  text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px;margin-right:14px}
.presets button:hover{text-decoration-color:var(--acc)}

.shot{margin:0 0 96px;border-radius:16px;overflow:hidden;border:1px solid var(--line)}
section{padding:0 0 96px}
section h2{font-size:clamp(1.7rem,3vw,2.4rem);letter-spacing:-.025em;line-height:1.15;margin:0 0 28px;max-width:20em}
.feats{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:34px 56px}
.feats h3{font-size:1.1rem;margin:0 0 6px}
.feats p{margin:0;color:#c3c8d1}
.kit{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:48px;align-items:center}
.kit p{color:#c3c8d1;max-width:34em}
.kit img.art{width:100%}
.kit img.ui{border:1px solid var(--line);border-radius:12px;margin-top:20px}
video{border-radius:14px;border:1px solid var(--line);width:100%;max-width:860px}
.dl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:48px}
.dl p{color:#c3c8d1;margin-top:0}
.files{border-top:1px solid var(--line)}
.files div{display:flex;justify-content:space-between;gap:16px;padding:12px 0;border-bottom:1px solid var(--line)}
.files code{color:var(--dim);font-size:.9rem}
.btn2{display:inline-block;margin-top:22px;color:var(--ink);border:1px solid var(--acc);border-radius:12px;padding:10px 18px;
  text-decoration:none;font-weight:600}
.btn2:hover{background:#2a2119}
dl.first{margin:0}
dl.first dt{font-weight:700;margin-top:14px}
dl.first dd{margin:2px 0 0;color:#c3c8d1}
footer{border-top:1px solid var(--line);padding:28px 0 48px;color:var(--dim);font-size:.9rem}
footer p{max-width:46em;margin:0 0 8px}
@media (max-width:860px){
  .hero,.tap,.kit,.dl{grid-template-columns:minmax(0,1fr)}
  .hero{padding-top:16px;gap:32px}
  .tap{gap:28px}
  header.top nav{gap:14px;font-size:.88rem}
  header.top .name{font-size:1.1rem}
}
@media (max-width:560px){
  .wrap{padding:0 20px}
  .hero h1{margin-bottom:16px}
  .hero p.lead{font-size:1.05rem;margin-bottom:22px}
  header.top{gap:10px;padding:16px 0}
  header.top img{width:32px;height:32px}
  header.top nav{gap:12px;font-size:.82rem}
  .lib{padding:18px 16px;display:flex;flex-direction:column}      /* スマホは絵と再生ボタンを先に */
  .lib .top{margin-bottom:10px}
  .lib .grid{height:206px;order:1}
  .lib .btns{order:2;margin-top:12px}
  .lib .pick{order:3;margin:14px 0 0;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  .lib .err{order:4}
  .lib .pick label:last-child{grid-column:1/-1}
  .lib .btns button{flex:1;padding:12px 8px;white-space:nowrap}
  .lib .btns .play{min-width:0}
}
@media (prefers-reduced-motion:reduce){.cell.new i{animation:none}}
"""

JS = r"""
(function(){
  const M = window.TS_MSGS;
  const track = document.getElementById('track'), val = document.getElementById('val'),
        lab = document.getElementById('lab'), ro = document.getElementById('readout'),
        bar = document.getElementById('bar'), keyF = document.getElementById('kf'), keyJ = document.getElementById('kj');
  let taps = [], timer = null, t0 = 0, raf = 0, done = false, actx = null;
  const WAIT = 1500;

  function click(head){
    try{
      actx = actx || new (window.AudioContext || window.webkitAudioContext)();
      const o = actx.createOscillator(), g = actx.createGain();
      o.frequency.value = head ? 1500 : 900;
      g.gain.setValueAtTime(head ? .25 : .15, actx.currentTime);
      g.gain.exponentialRampToValueAtTime(.001, actx.currentTime + .08);
      o.connect(g).connect(actx.destination); o.start(); o.stop(actx.currentTime + .09);
    }catch(e){}
  }
  // アプリと同じ決め方: 先頭は必ず頭、くり返しは1回分にまとめる
  function groups(h){
    if(!h.length) return [];
    h = [true].concat(h.slice(1));
    const idx = []; h.forEach((x,i)=>{ if(x) idx.push(i); }); idx.push(h.length);
    const g = idx.slice(1).map((b,i)=>b-idx[i]);
    const closed = g.slice(0,-1), last = g[g.length-1];
    for(let p=2; p<=Math.floor(closed.length/2); p++){
      const pat = closed.slice(0,p);
      if(new Set(pat).size>1 && closed.every((x,i)=>x===pat[i%p]) && last<=pat[closed.length%p]) return pat;
    }
    return g;
  }
  function meter(g){
    const n = g.reduce((a,b)=>a+b,0), uniq = new Set(g).size, grp = uniq>1;
    if(g.length===1 && (n*4)%8===0) return (n/2)+'/4';
    if(uniq===1 && g[0]===2) return (n/2)+'/4';
    if(grp && (n===4||n===8)) return (n/2)+'/4 ('+g.join('+')+')';
    return grp ? g.join('+')+'/8' : n+'/8';
  }
  function draw(fresh){
    const g = groups(taps);
    track.innerHTML = '';
    if(!taps.length){ track.innerHTML = '<div class="empty">'+M.idle+'</div>'; return g; }
    let k = 0;
    const heads = [true].concat(taps.slice(1));
    const runs = []; heads.forEach((h,i)=>{ if(h||!runs.length) runs.push([i,1]); else runs[runs.length-1][1]++; });
    runs.forEach(([s,ln])=>{
      const d = document.createElement('div'); d.className = 'grp';
      d.innerHTML = '<div class="n">'+ln+'</div>';
      for(let i=s;i<s+ln;i++){
        const c = document.createElement('div');
        c.className = 'cell'+(heads[i]?' h':'')+(fresh && i===taps.length-1?' new':'');
        c.innerHTML = '<i></i>'; d.appendChild(c);
      }
      track.appendChild(d);
    });
    return g;
  }
  function tick(){
    const p = Math.min(1,(performance.now()-t0)/WAIT);
    bar.style.width = (p*100)+'%';
    if(p<1) raf = requestAnimationFrame(tick);
  }
  function commit(){
    const g = groups(taps);
    if(!g.length) return;
    done = true; ro.classList.add('done'); lab.textContent = M.done; val.textContent = meter(g);
    bar.style.width = '100%';
  }
  function tap(head){
    if(done){ taps = []; done = false; ro.classList.remove('done'); }
    if(taps.length>=32) return;
    taps.push(head); click(head || taps.length===1);
    const g = draw(true);
    lab.textContent = M.wait; val.textContent = meter(g);
    clearTimeout(timer); cancelAnimationFrame(raf);
    t0 = performance.now(); tick(); timer = setTimeout(commit, WAIT);
  }
  function reset(){
    clearTimeout(timer); cancelAnimationFrame(raf);
    taps = []; done = false; ro.classList.remove('done'); bar.style.width = '0';
    lab.textContent = ''; val.textContent = ''; draw();
  }
  function flash(k){ k.classList.add('down'); setTimeout(()=>k.classList.remove('down'),110); }
  keyF.addEventListener('click',()=>{ flash(keyF); tap(false); });
  keyJ.addEventListener('click',()=>{ flash(keyJ); tap(true); });
  document.getElementById('reset').addEventListener('click',reset);
  document.addEventListener('keydown',e=>{
    if(e.repeat || e.metaKey || e.ctrlKey || e.altKey) return;
    const t = e.target; if(t && (t.tagName==='INPUT'||t.tagName==='TEXTAREA'||t.tagName==='SELECT')) return;
    const k = e.key.toLowerCase();
    if(k==='j'){ flash(keyJ); tap(true); }
    else if(k==='f'){ flash(keyF); tap(false); }
    else if(k==='enter' && taps.length && !done){ clearTimeout(timer); cancelAnimationFrame(raf); commit(); }
    else if(k==='escape'||k==='backspace'){ if(k==='backspace' && taps.length && !done){ taps.pop(); draw(); val.textContent = taps.length?meter(groups(taps)):''; } else reset(); }
  });
  // 例を自動で叩いて見せる
  document.querySelectorAll('.presets button').forEach(b=>b.addEventListener('click',()=>{
    reset(); const seq = b.dataset.seq.split(' ');
    seq.forEach((s,i)=>setTimeout(()=>{ const k = s==='J'?keyJ:keyF; flash(k); tap(s==='J'); }, 180*i));
  }));
  reset();
})();
"""

# パターン集の試聴。データも音もアプリと同じもの (docs/grooves/)
LIB_JS = r"""
(function(){
  const G = window.TS_GROOVES, M = G.msgs, NS = 'http://www.w3.org/2000/svg', BARS = 2, BPM = 120;
  const $ = id => document.getElementById(id);
  const sm = $('gm'), ss = $('gs'), sv = $('gv'), box = $('ggrid'), no = $('gno'), play = $('gplay'), err = $('gerr');
  const files = {}, bufs = {}, NV = G.variants.length, BEATS = 24;
  let cur = null, ask = 0, line = null, geo = null;
  let actx = null, out = null, on = false, t0 = 0, evs = [], next = 0, timer = 0, live = [];

  const opt = (sel, items) => { sel.innerHTML = ''; items.forEach(([v, t]) => sel.add(new Option(t, v))); };
  opt(sm, G.meters.map((m, i) => [i, m.label]));
  opt(sv, G.variants.map((v, i) => [i, v]));
  function styles(keep){
    const m = G.meters[+sm.value];
    opt(ss, m.styles.map(s => [s, G.styles[s]]));
    ss.value = m.styles.includes(keep) ? keep : m.styles[0];
  }
  function load(i){
    files[i] = files[i] || fetch('grooves/' + i + '.json').then(r => { if(!r.ok) throw 0; return r.json(); })
      .catch(e => { delete files[i]; throw e; });
    return files[i];
  }
  async function show(){
    const id = ++ask, i = +sm.value, m = G.meters[i], s = ss.value, v = +sv.value;
    let d;
    try{ d = await load(i); }catch(e){ if(id === ask) err.hidden = false; return false; }
    if(id !== ask) return false;
    err.hidden = true;
    cur = {m, rows: d[s][v]};
    no.textContent = M.no.replace('%s', (m.first + m.styles.indexOf(s)*NV + v + 1).toLocaleString('en-US'))
                         .replace('%s', G.count.toLocaleString('en-US'));
    draw();
    return true;
  }
  function el(p, tag, at, txt){
    const e = document.createElementNS(NS, tag);
    for(const k in at) e.setAttribute(k, at[k]);
    if(txt) e.textContent = txt;
    p.appendChild(e); return e;
  }
  function blend(c, a){            // アプリと同じ: 強いほど明るい
    const p = x => [1,3,5].map(i => parseInt(x.slice(i, i+2), 16)), x = p('#181a20'), y = p(c);
    return 'rgb(' + x.map((q, i) => Math.round(q + (y[i]-q)*a)).join(',') + ')';
  }
  function draw(){
    if(!cur) return;
    const W = box.clientWidth, H = box.clientHeight, L = cur.m.len, small = W < 420, lw = small ? 98 : 112;
    const notes = G.rows.filter(n => cur.rows[n]), rh = Math.min(46, H/notes.length), cw = (W-lw)/(BARS*L), top = (H-rh*notes.length)/2;
    box.innerHTML = '';
    const g = el(box, 'svg', {width: W, height: H, role: 'img', 'aria-label': sm.selectedOptions[0].text + ' ' + ss.selectedOptions[0].text + ' ' + sv.selectedOptions[0].text});
    const edge = cur.m.heads.concat(L);
    for(let b=0; b<BARS; b++){
      for(let i=0; i<edge.length-1; i++)
        el(g, 'rect', {x: lw+(b*L+edge[i])*cw, y: 0, width: (edge[i+1]-edge[i])*cw, height: H, fill: i%2 ? '#353b48' : '#232730'});
      el(g, 'rect', {x: lw+b*L*cw-1, y: 0, width: 2, height: H, fill: '#b4bccc'});
    }
    const nw = Math.max(3, cw*BEATS/4-1);
    notes.forEach((n, r) => {
      const y = top+r*rh, e = cur.rows[n];
      el(g, 'text', {x: small ? 8 : 10, y: y+rh/2+4, style: small ? 'font-size:11.5px' : ''}, G.names[n]);
      for(let k=0; k<e.length; k+=2)
        el(g, 'rect', {x: lw+e[k]*cw+1, y: y+2, width: Math.min(nw, 14), height: rh-4, rx: 2, fill: blend(G.colors[n], .3+.7*e[k+1]/127)});
    });
    line = el(g, 'rect', {x: -9, y: 0, width: 2, height: H, fill: '#fff'});
    geo = {lw, cw};
  }

  function unlock(){               // スマホでは、押した瞬間に音を使えるようにしておかないと鳴らない
    if(!actx){
      actx = new (window.AudioContext || window.webkitAudioContext)();
      const c = actx.createDynamicsCompressor(); out = actx.createGain(); out.gain.value = .55;
      out.connect(c).connect(actx.destination);
    }
    actx.resume();
  }
  async function sounds(){
    const want = [];
    for(const n in G.kit) for(const z of G.kit[n]) if(!bufs[z[0]]) want.push(z[0]);
    await Promise.all(want.map(async f => {
      const r = await fetch('grooves/kit/' + f); if(!r.ok) throw 0;
      const a = await r.arrayBuffer();
      bufs[f] = await new Promise((ok, ng) => actx.decodeAudioData(a, ok, ng));
    }));
  }
  function fade(v, t){
    v.g.gain.setTargetAtTime(0, t, .012); try{ v.s.stop(t+.12); }catch(e){}
  }
  function hit(n, v, t){
    if(n === 42 || n === 44) live.filter(x => x.n === 46 && x.t < t).forEach(x => fade(x, t));   // 閉じたらオープンを止める
    G.kit[n].forEach(z => {
      if(v < z[1] || v > z[2]) return;
      const s = actx.createBufferSource(), g = actx.createGain(), vt = z[3]/100;
      s.buffer = bufs[z[0]];
      g.gain.value = (1 - vt*(1-(v/127)**2)) * 10**(z[4]/20);
      s.connect(g).connect(out); s.start(t);
      const o = {s, g, n, t}; live.push(o); s.onended = () => { live = live.filter(x => x !== o); };
    });
  }
  const sec = () => 60/BPM/BEATS;
  function restart(){
    const now = actx.currentTime + .06;
    live.forEach(x => fade(x, now));
    evs = [];
    for(const n in cur.rows){ const e = cur.rows[n]; for(let k=0; k<e.length; k+=2) evs.push([e[k], +n, e[k+1]]); }
    evs.sort((a, b) => a[0]-b[0]); next = 0; t0 = now;
  }
  function pump(){
    const len = BARS*cur.m.len*sec();
    for(;;){
      const e = evs[next % evs.length], t = t0 + Math.floor(next/evs.length)*len + e[0]*sec();
      if(t > actx.currentTime + .2) break;
      hit(e[1], e[2], Math.max(t, actx.currentTime)); next++;
    }
  }
  function frame(){
    if(!on) return;
    const n = BARS*cur.m.len, p = ((actx.currentTime-t0)/sec()) % n;
    if(line && p >= 0) line.setAttribute('x', geo.lw + p*geo.cw);
    requestAnimationFrame(frame);
  }
  function label(){ play.textContent = on ? '■ ' + M.stop : '▶ ' + M.play; play.classList.toggle('on', on); }
  function stop(){
    if(!on) return;
    on = false; clearInterval(timer); live.forEach(x => fade(x, actx.currentTime));
    if(line) line.setAttribute('x', -9);
    label();
  }
  async function start(){
    if(on) return;
    on = true; label();
    try{ await sounds(); }catch(e){ on = false; label(); err.hidden = false; return; }
    if(!cur && !await show()){ on = false; label(); return; }
    if(!on) return;
    err.hidden = true; restart(); pump(); clearInterval(timer); timer = setInterval(pump, 50); frame();
  }
  async function change(){ if(await show() && on && timer){ restart(); pump(); } }
  sm.addEventListener('change', () => { styles(ss.value); change(); });
  ss.addEventListener('change', change); sv.addEventListener('change', change);
  play.addEventListener('click', () => { unlock(); if(on) stop(); else start(); });
  $('grand').addEventListener('click', async () => {
    unlock();
    let k = Math.floor(Math.random()*G.count), i = G.meters.length-1;
    while(G.meters[i].first > k) i--;
    k -= G.meters[i].first;
    sm.value = i; styles(G.meters[i].styles[Math.floor(k/NV)]); sv.value = k % NV;
    await change(); start();
  });
  document.addEventListener('visibilitychange', () => { if(document.hidden) stop(); });
  window.addEventListener('resize', draw);
  sm.value = G.meters.findIndex(m => m.label === '7/8 (2+2+3)'); styles('funk'); label(); show();
})();
"""


def groove_data(t):
    """ページに入れる、その言語の一覧"""
    lg = t["lang"]
    d = {k: GROOVES[k] for k in ("count", "meters", "rows", "kit", "colors")}
    d.update(names=GROOVES["names"][lg], styles=GROOVES["styles"][lg], variants=GROOVES["variants"][lg],
             msgs=dict(play=t["lib_play"], stop=t["lib_stop"], no=t["lib_no"]))
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def shot(name, lang):
    """言語ごとのスクリーンショット (docs/screenshot-main-en.png など)。なければもう一方の言語のもの"""
    docs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
    for lg in (lang, "ja", "en"):
        f = "screenshot-%s-%s.png" % (name, lg)
        if os.path.exists(os.path.join(docs, f)):
            return f
    return "screenshot-%s-%s.png" % (name, lang)


def fallback(name, lang):
    """その言語の画像がまだ置かれていなければ、もう一方の言語の画像を出す"""
    other = "ja" if lang == "en" else "en"
    return "this.onerror=null;this.src='screenshot-%s-%s.png'" % (name, other)


def page(t):
    e = html.escape
    feats = "".join('<div><h3>%s</h3><p>%s</p></div>' % (e(h), e(p)) for h, p in t["feats"])
    files = "".join('<div><span>%s</span><code>%s</code></div>' % (e(a), e(b)) for a, b in t["dl_rows"])
    first = "".join("<dt>%s</dt><dd>%s</dd>" % (e(a), b) for a, b in t["first"])
    presets = "".join('<button type="button" data-seq="%s">%s</button>' % (e(s), e(m)) for s, m in t["demo_presets"])
    video = ""
    if t["video_src"]:
        video = ('<section><h2>%s</h2><video src="%s" poster="%s" controls preload="none" playsinline></video></section>'
                 % (e(t["video_h"]), t["video_src"], t["video_src"].replace(".mp4", "-poster.jpg")))
    msgs = '{"idle":%r,"wait":%r,"done":%r}' % (t["demo_idle"], t["demo_wait"], t["demo_done"])
    msgs = msgs.replace("'", '"')
    return """<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:image" content="{shot_main}">
<link rel="icon" href="icon.png">
<link rel="alternate" hreflang="{olang}" href="{other}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,400;12..96,600;12..96,700;12..96,800&family=Zen+Kaku+Gothic+New:wght@400;500;700;900&display=swap" rel="stylesheet">
<style>{css}</style>
</head>
<body>
<div class="wrap">
<header class="top">
  <img src="icon.png" alt=""><span class="name">Tsucchi</span>
  <nav><a href="#download">{nav_dl}</a><a href="{repo}">{nav_src}</a><a href="{other}" hreflang="{olang}">{other_label}</a></nav>
</header>

<main>
<div class="hero">
  <div>
    <h1>{h1}</h1>
    <p class="lead">{lead}</p>
    <a class="cta" href="{rel}">{cta}<small>{cta_sub}</small></a>
  </div>
  <div class="lib">
    <div class="top"><h2>{lib_title}</h2><span class="no" id="gno"></span></div>
    <div class="pick">
      <label>{lib_meter}<select id="gm"></select></label>
      <label>{lib_style}<select id="gs"></select></label>
      <label>{lib_variant}<select id="gv"></select></label>
    </div>
    <div class="grid" id="ggrid"></div>
    <div class="btns">
      <button type="button" class="play" id="gplay">▶ {lib_play}</button>
      <button type="button" id="grand">{lib_random}</button>
    </div>
    <p class="err" id="gerr" role="alert" hidden>{lib_err}</p>
  </div>
</div>

<section class="tap">
  <div>
    <h2 class="big">{tap_h}</h2>
    <p class="sub">{tap_p}</p>
  </div>
  <div class="demo" aria-live="polite">
    <h2>{demo_title}</h2>
    <p class="help">{demo_help}</p>
    <div class="track-wrap"><div class="track" id="track"></div></div>
    <div class="readout" id="readout"><span class="lab" id="lab"></span><span class="val" id="val"></span></div>
    <div class="meter-bar"><span id="bar"></span></div>
    <div class="keys">
      <button type="button" class="key" id="kf"><b>F</b><span>{key_f}</span></button>
      <button type="button" class="key j" id="kj"><b>J</b><span>{key_j}</span></button>
      <div class="side"><button type="button" class="reset" id="reset">{demo_reset}</button></div>
    </div>
    <div class="presets">{demo_try}: {presets}</div>
  </div>
</section>

<img class="shot" src="{shot_main}" onerror="{fb_main}" alt="{shot_alt}" loading="lazy">

<section>
  <h2>{feat_h}</h2>
  <div class="feats">{feats}</div>
</section>

<section class="kit">
  <div>
    <h2>{kit_h}</h2>
    <p>{kit_p}</p>
  </div>
  <div>
    <img class="art" src="kit.png" alt="" loading="lazy">
    <img class="ui" src="{shot_kit}" onerror="{fb_kit}" alt="{kit_alt}" loading="lazy">
  </div>
</section>

{video}

<section id="download" class="dl">
  <div>
    <h2>{dl_h}</h2>
    <p>{dl_p}</p>
    <div class="files">{files}</div>
    <a class="btn2" href="{rel}">{dl_btn}</a>
  </div>
  <div>
    <h2>{first_h}</h2>
    <dl class="first">{first}</dl>
  </div>
</section>
</main>

<footer>
  <p>{lic}</p>
  <p>{sound}</p>
  <p>{copy}</p>
</footer>
</div>
<script>window.TS_MSGS={msgs};</script>
<script>{js}</script>
<script>window.TS_GROOVES={grooves};</script>
<script>{lib_js}</script>
</body>
</html>
""".format(css=CSS, js=JS, lib_js=LIB_JS, grooves=groove_data(t), msgs=msgs, repo=REPO, rel=RELEASES, feats=feats, files=files, first=first,
           presets=presets, video=video, shot_main="screenshot-main-%s.png" % t["lang"], shot_kit="screenshot-kit-%s.png" % t["lang"],
           fb_main=fallback("main", t["lang"]), fb_kit=fallback("kit", t["lang"]), olang="ja" if t["lang"] == "en" else "en",
           **{k: v for k, v in t.items() if isinstance(v, str)})


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
    for t in TEXT.values():
        with open(os.path.join(out, t["file"]), "w", encoding="utf-8") as f:
            f.write(page(t))
        print("wrote docs/" + t["file"])
