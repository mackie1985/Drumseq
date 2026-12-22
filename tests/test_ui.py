"""画面の操作を偽の tkinter でひと通り実行し、例外が出ないことを確かめる (python tests/test_ui.py)"""
import sys, os, time, types, threading
os.environ.setdefault("TSUCCHI_LANG", "ja")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'faketk')); sys.path.insert(1, os.path.join(HERE, '..'))
import numpy as np
# fake sounddevice
sdm = types.SimpleNamespace()
class OS:
    def __init__(s, **k): s.cb = k['callback']; s.latency = 0.01
    def start(s): pass
    def stop(s): pass
    def close(s): pass
sdm.OutputStream = OS
sdm.query_devices = lambda dev=None, kind=None: ({'default_samplerate': 48000.0, 'name': 'x', 'max_output_channels': 2} if kind else [{'name': 'Out', 'max_output_channels': 2}])
import DrumSeq as D
import tkinter as tk
from tkinter import filedialog, messagebox
D.sd = sdm
D.save_config = lambda c: None
D.load_config = lambda: {}
class E:
    def __init__(s, x=0, y=0, state=0, delta=0): s.x=x; s.y=y; s.state=state; s.delta=delta; s.x_root=0; s.y_root=0; s.widget=None; s.keysym='a'
root = tk.Tk(); app = D.App(root)
app.cfg["real_drums"] = False          # テストを速くするため (リアルな音は test_core で確かめる)
print('init ok, out =', app.out, '|', app.status_var.get())
RH = app.RH; ppx = app.ppx
cell = lambda step: step * 120 * ppx + 2
row = lambda i: i * RH + 3
# paint a beat
for i, n in enumerate(app.song.rows):
    pass
ki = app.song.rows.index(36); si = app.song.rows.index(38); hi = app.song.rows.index(42)
app.g_press(E(cell(0), row(ki)), 1); app.g_release(E())
app.g_press(E(cell(4), row(si), state=1), 1); app.g_release(E())
app.g_press(E(cell(7), row(si), state=0x4), 1); app.g_release(E())
app.g_press(E(cell(0), row(hi)), 1)
for st in range(1, 16): app.g_drag(E(cell(st), row(hi)))
app.g_release(E())
print('notes', {n: sorted(d.items()) for n, d in app.song.notes.items() if d})
app.g_press(E(cell(5), row(hi)), 3); app.g_release(E())
app.g_hover(E(cell(2), row(hi)))
app.h_press(E(10, row(hi))); app.h_press(E(app.HW - 5, row(hi)))
app.l_press(E(cell(0), 20)); app.l_drag(E(cell(15), 80))
print('hh vel after lane', sorted(app.song.notes[42].items())[:4], 'mute', app.song.mute)
app.on_wheel(E(delta=120)); app.on_wheel(E(delta=-120, state=1)); app.on_wheel(E(delta=120, state=4)); app.on_wheel(E(), 1)
app.zoom(1.25)
# ruler select 1 measure and copy/dup
tpm_px = app.song.tpm() * app.ppx
app.r_press(E(5, 5)); app.r_drag(E(tpm_px * 0.5, 5)); app.r_release(E())
app.r_press(E(5, 5)); app.r_drag(E(tpm_px * 1.5, 5)); app.r_release(E())
print('sel', app.sel)
app.r_press(E(5, 5)); app.r_drag(E(tpm_px * 0.3, 5)); app.r_drag(E(tpm_px*0.1+1,5)); app.r_release(E())
app.sel = (0, 1); app.copy_sel(); app.duplicate(); app.paste(); app.insert_measures(); app.delete_measures()
app.humanize(); app.scale_vel(); app.clear_sel(); app.undo(); app.undo(); app.redo()
app.grid_var.set('1/8 3連'); app.on_grid(); app.grid_var.set('1/16'); app.on_grid()
app.num_var.set('7'); app.den_var.set('8'); app.on_ts(); app.num_var.set('4'); app.den_var.set('4'); app.on_ts()
app.meas_var.set('8'); app.on_measures(); app.tempo_var.set('abc'); app.on_tempo(); app.tempo_var.set('140'); app.on_tempo()
app.swing_var.set(62); app.swu_var.set('8分'); app.on_swing()
app.kit_var.set('TR-808 (25)'); app.on_kit()
app.v_norm.set(''); print('vget fallback', app.vget(app.v_norm, 100))
app.move_row(0, 1); app.clear_row(36); app.undo(); app.hide_row(57); app.reset_rows()
app.rows_dialog(); app.show_help(); app.show_deps(); app.fill_out_combo(); app.fill_src_menu(); app.fill_adev_menu()
app.select_all(); app.clear_selection(); app.to_start()
# playback with fake engine
print('choices', [c[0] for c in app.out_choices()])
app.out_var.set('内蔵ドラム音源'); app.on_out_combo(); print('out', app.out)
app.play(); print('playing', app.is_playing())
out = np.zeros((512, 2), np.float32)
for _ in range(300): app.engine.stream.cb(out, 512, None, None)
app.poll(); print('tick', round(app.current_tick() or 0), 'err', app.engine.error)
app.h_press(E(10, row(ki)))
app.r_press(E(tpm_px*2+3, 5)); app.r_release(E())  # restart from measure 3 while playing
app.toggle_play(); print('stopped', not app.is_playing()); app.poll()
app.set_audio_device(0); print('dev switch out', app.out)
# files
import tempfile; td = tempfile.mkdtemp()
filedialog.NEXT[:] = [td + '/a.dseq']; app.save_as()
filedialog.NEXT[:] = [td + '/a.mid']; app.export_mid()
filedialog.NEXT[:] = [td + '/a.wav']; app.export_wav()
for _ in range(200):
    if not app.exporting: break
    time.sleep(0.05)
for i, fn, a in list(tk.AFTER):
    pass
print('wav', os.path.getsize(td + '/a.wav'), 'err', app.export_err)
app.dirty = False
filedialog.NEXT[:] = [td + '/a.dseq']; app.open_file(); print('reopened notes', sum(len(d) for d in app.song.notes.values()))
filedialog.NEXT[:] = [td + '/a.mid']; app.import_mid(); print('imported notes', sum(len(d) for d in app.song.notes.values()))
app.new()
app.open_kit_window(); kw = app.kit_win
for pid in ("hihat", "ride", "kick", "perc"):
    kw.select(pid)
kw.set_param(38, "vol", -3); kw.set_param(38, "pan", 20); kw.set_param(38, "tune", 1)
kw.flash(38)
import DrumSeq as _D
_ans = iter(["タム 4", 60])
_D.simpledialog.askstring = lambda *a, **k: next(_ans)
_D.simpledialog.askinteger = lambda *a, **k: next(_ans)
kw.add_piece("tom", 450, 150)
assert _D.kit_hit(kw.regions, 450, 150) == "x1" and 60 in app.song.rows
import wave as _wave, numpy as _np
def _mk(path, amp):
    with _wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes((_np.sin(_np.arange(4000) / 7.0) * amp * 32767).astype("<i2").tobytes())
    return path
_fs = [_mk(td + "/k_%s_rr%d.wav" % (l, i), a) for l, a in (("p", .2), ("f", .8)) for i in (1, 2)]
filedialog.NEXT[:] = [_fs]; kw.select("kick"); kw.pick_file(36)
assert len(app.kit["slots"]["36"]["zones"]) == 4 and app.kit["slots"]["36"]["seq_len"] == 2
kw.build_cards()
with open(td + "/t.sfz", "w") as fp:
    fp.write("<region> sample=k_p_rr1.wav key=38\n<region> sample=k_f_rr1.wav key=c3\n<region> sample=x.flac key=40\n")
filedialog.NEXT[:] = [td + "/t.sfz"]; kw.import_sfz()
assert app.kit["name"] == "t" and set(app.kit["slots"]) == {"38", "48"}
app.save_kit(td + "/t.tkit"); app.open_kit(td + "/t.tkit")
assert os.path.isabs(app.kit["slots"]["38"]["zones"][0]["file"])
print('zones/sfz ui ok', app.status_text if hasattr(app, "status_text") else "")
kw.scroll(1); kw.close()
# 変拍子パターン集とフィル
s = app.song
n0 = s.measures
app.start_tick = 0
top = app.pattern_dialog()
ui = app._pattern_ui
assert len(ui["tv"].get_children()) == len(D.pattern_catalog()) > 700
ui["mf"].set("7/8 (2+2+3)"); ui["fill"]()
assert len(ui["tv"].get_children()) == 11 * 3                     # 8分の拍子はシャッフルなし
ui["sf"].set(D.tr(D.STYLE_LABELS["metal"])); ui["fill"]()
assert len(ui["tv"].get_children()) == 3
ui["mf"].set(D.tr("すべて")); ui["fill"](); ui["sort"]("style"); ui["sort"]("style")
ev, length = ui["events"]()
loop = app.render_events(ev, length, 22050)
assert loop.shape == (int(length * 22050), 2) and abs(loop).max() > 0.05
ui["audition"]()                                  # オーディオが無い環境: 止まらずに案内が出る
PM = {m[0]: m for m in D.PATTERN_METERS}
app.apply_pattern(PM["7/8 (2+2+3)"], "rock", 4, "insert", True, 0)
assert s.measures == n0 + 4 and s.meter_of(0)[:2] == (7, 8) and s.meter_of(0)[2] == [2, 2, 3]
assert s.meter_of(4)[:2] != (7, 8) or n0 == 0
assert any(0 <= t < s.bar_start(4) for t in s.notes.get(38, {}))
app.sel = (1, 3)
app.apply_pattern(PM["5/4 (3+2)"], "funk", 2, "over", False, 1, 2)
assert s.meter_of(1)[:2] == (5, 4) and s.meter_of(3)[:2] == (7, 8)
for _ in range(2):
    app.undo()
assert s.measures == n0
app.sel = None; app.start_tick = 0
before = sum(len(d) for d in s.notes.values())
ft = app.fill_dialog()
after = sum(len(d) for d in s.notes.values())
app.make_fill_at(0, "accent", "bar", 3)
app.undo()
assert sum(len(d) for d in s.notes.values()) == before
print("pattern/fill ui ok")
_mid = app.drag_mid_file()
assert open(_mid, "rb").read(4) == b"MThd"
app.dnd_ok = True; app.dnd_click()
print('drag file', os.path.basename(_mid))

# 曲の組み立て
app.new()
s = app.song
app.meas_var.set('6'); app.on_measures()
for b in range(6):
    s.put(36, s.bar_start(b), 100)
app.sel = (0, 2)
_D.simpledialog.askstring = lambda *a, **k: k.get("initialvalue")
app.make_section(); su = app._sec_ui
assert su["name"].get() == "イントロ" and su["kind"].get() == "intro" and not su["fill"].get()   # ノートがあるので既定はオフ
su["ok"](); pa = s.sections[-1]
assert pa["name"] == "イントロ" and (pa["a"], pa["b"]) == (0, 2) and pa["kind"] == "intro"
assert len(s.notes[36]) == 6                                  # パターンは入れていない
app.sel = (2, 4); app.make_section(); su = app._sec_ui
su["kind"].set("chorus"); su["on_kind"](); assert su["name"].get() == "サビ"
su["kind"].set("verse"); su["on_kind"](); su["fill"].set(True); su["style"].set(D.tr(D.STYLE_LABELS["funk"])); su["ok"]()
pb = s.sections[-1]
assert pb["name"] == "Aメロ" and pb["kind"] == "verse" and pb["style"] == "funk"
assert any(s.bar_start(2) <= t < s.bar_start(4) for t in s.notes.get(42, {}))       # Aメロらしいハイハット
assert not any(s.bar_start(2) <= t < s.bar_start(4) for n in (49, 57) for t in s.notes.get(n, {}))
before = {n: dict(d) for n, d in s.notes.items()}
app.refill_section(pb["id"]); app.undo(); assert {n: d for n, d in s.notes.items() if d} == {n: d for n, d in before.items() if d}
pb = s.section(pb["id"]); pa = s.section(pa["id"])
app.section_dialog(sid=pa["id"]); su = app._sec_ui
assert su["name"].get() == "イントロ" and not su["fill"].get()
su["kind"].set("other"); su["ok"](); assert "kind" not in s.section(pa["id"])
app.undo(); pa = s.section(pa["id"]); assert pa["kind"] == "intro"
app.make_section(4, 5); app._sec_ui["cancel"](); assert len(s.sections) == 2
app.draw_ruler()
top = app.arrange_window(); ui = app._arr_ui
assert len(ui["parts"].get_children()) == 2
ui["parts"].selection_set("s%d" % pa["id"]); ui["add"]()
ui["parts"].selection_set("s%d" % pb["id"]); ui["add"]()
assert [o["id"] for o in s.order] == [pa["id"], pb["id"]] and s.song_mode and app.song_mode_var.get()
ui["order"].selection_set("1"); ui["edit"]("more")
assert s.order[1]["rep"] == 2
ui["edit"]("up"); assert [o["id"] for o in s.order] == [pb["id"], pa["id"]]
ui["edit"]("dup"); ui["edit"]("del"); assert len(s.order) == 2
assert app.export_song().measures == 2 * 2 + 2 and "6 小節" in ui["summary"].get()
app.undo(); app.redo()
app.play(); assert app.play_view is not None
for _ in range(400): app.engine.stream.cb(out, 512, None, None)
app.poll(); t = app.current_tick()
assert t is not None and 0 <= t < s.total() and ui["now"].get().startswith("再生中")
app.stop_here(); assert app.song_pos > 0
ui["order"].selection_set("1"); ui["play_row"](); assert app.is_playing(); app.stop(); app.poll()
filedialog.NEXT[:] = [td + '/song.mid']; app.export_mid()
_ppq, _tempo, _ts, _notes = D.parse_smf(open(td + '/song.mid', 'rb').read())
assert len(_notes) == sum(len(d) for d in app.export_song().notes.values()) > 6
ui["mode"].set(False); ui["on_mode"](); assert not s.uses_order()
filedialog.NEXT[:] = [td + '/tl.mid']; app.export_mid()
assert len(D.parse_smf(open(td + '/tl.mid', 'rb').read())[3]) == sum(len(d) for d in s.notes.values())
ui["mode"].set(True); ui["on_mode"]()
app.rename_section(pb["id"], "サビ"); assert s.section(pb["id"])["name"] == "サビ"
app.select_section(pa["id"]); assert app.sel == (0, 2)
filedialog.NEXT[:] = [td + '/song.dseq']; app.save_as(); app.dirty = False
filedialog.NEXT[:] = [td + '/song.dseq']; app.open_file()
assert [x["name"] for x in app.song.sections] == ["イントロ", "サビ"] and app.song.uses_order()
s = app.song
_D.messagebox.askokcancel = lambda *a, **k: True
app.bake_order()
assert s.measures == 6 and not s.song_mode and [x["name"] for x in s.sections] == ["サビ", "サビ", "イントロ"]
app.undo(); assert s.measures == 6 and s.song_mode and len(s.sections) == 2
app.remove_section(pa["id"]); assert [o["id"] for o in s.order] == [pb["id"]]
ui["close"](); assert app.arr_win is None
print("song builder ui ok")
print('messageboxes', messagebox.LOG)
app.quit(); print('ALL UI PATHS OK')
