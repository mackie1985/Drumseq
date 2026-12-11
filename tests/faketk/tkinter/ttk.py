from tkinter import Misc, Entry as _E
class Style(Misc): pass
class Frame(Misc): pass
class Label(Misc): pass
class Button(Misc): pass
class Checkbutton(Misc): pass
class Scale(Misc): pass
class Scrollbar(Misc): pass
class Entry(_E): pass
class Spinbox(Entry): pass
class Combobox(Entry): pass
class Radiobutton(Misc): pass
class Treeview(Misc):
    def __init__(s, *a, **k): super().__init__(*a, **k); s.rows = []; s.sel = ()
    def insert(s, parent, index, iid=None, values=()): s.rows.append(iid); return iid
    def get_children(s, item=''): return tuple(s.rows)
    def delete(s, *items): s.rows = [r for r in s.rows if r not in items]
    def selection(s): return s.sel
    def selection_set(s, iid): s.sel = (iid,)
