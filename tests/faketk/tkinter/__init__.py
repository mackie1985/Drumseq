import itertools
class TclError(Exception): pass
_ids = itertools.count(1)
AFTER = []
class Misc:
    def __init__(self, master=None, cnf=None, **kw):
        self.master = master; self.opts = dict(kw); self._w = '.w%d' % next(_ids)
    def bind(self, *a, **k):
        # 本物の tkinter と同じく、_w (部品の名前) が壊れているとエラーにする
        if not isinstance(self.__dict__.get('_w'), str):
            raise TclError('wrong # args: should be "bind window ?pattern? ?command?"')
    def __getattr__(self, name):
        if name.startswith('__'): raise AttributeError(name)
        return lambda *a, **k: None
    def config(self, cnf=None, **kw): self.opts.update(kw)
    configure = config
    def __setitem__(self, k, v): self.opts[k] = v
    def __getitem__(self, k): return self.opts.get(k)
    def cget(self, k): return self.opts.get(k)
    def after(self, ms, fn=None, *a):
        i = next(_ids); AFTER.append((i, fn, a)); return i
    def after_cancel(self, i):
        AFTER[:] = [x for x in AFTER if x[0] != i]
    def winfo_fpixels(self, s): return 96.0
    def winfo_width(self): return 1000
    def winfo_height(self): return 600
    def state(self, *a): return ()
    def winfo_children(self): return []
class Tk(Misc):
    def __init__(self, *a, **k): super().__init__(None, **k)
class Toplevel(Misc): pass
class Frame(Misc): pass
class Label(Misc): pass
class Text(Misc): pass
class Entry(Misc): pass
class Spinbox(Entry): pass
class Listbox(Misc):
    def __init__(s, *a, **k): super().__init__(*a, **k); s.items = []; s.sel = set()
    def insert(s, i, v): s.items.append(v)
    def selection_set(s, i): s.sel.add(i)
    def curselection(s): return tuple(sorted(s.sel))
class Menu(Misc): pass
class Canvas(Misc):
    def __init__(s, *a, **k):
        super().__init__(*a, **k); s.items = {}; s.ox = 0.0; s.oy = 0.0
    def _c(s, kind, *a, **k):
        i = next(_ids); s.items[i] = (kind, a, k); return i
    def create_rectangle(s, *a, **k): return s._c('rect', *a, **k)
    def create_line(s, *a, **k): return s._c('line', *a, **k)
    def create_text(s, *a, **k): return s._c('text', *a, **k)
    def create_polygon(s, *a, **k): return s._c('poly', *a, **k)
    def delete(s, *tags):
        for t in tags:
            if t == 'all': s.items.clear()
            elif isinstance(t, int): s.items.pop(t, None)
            else:
                for i in [i for i, v in s.items.items() if t in str(v[2].get('tags', ''))]: s.items.pop(i)
    def find_withtag(s, t): return [i for i, v in s.items.items() if t in str(v[2].get('tags', ''))]
    def canvasx(s, x): return s.ox + x
    def canvasy(s, y): return s.oy + y
class Variable:
    def __init__(s, master=None, value=None): s.v = value
    def get(s): return s.v
    def set(s, v): s.v = v
class StringVar(Variable):
    def __init__(s, master=None, value=''): super().__init__(master, value)
class IntVar(Variable):
    def __init__(s, master=None, value=0): super().__init__(master, value)
    def get(s):
        try: return int(s.v)
        except Exception: raise TclError('expected integer')
class DoubleVar(Variable):
    def __init__(s, master=None, value=0.0): super().__init__(master, value)
    def get(s): return float(s.v)
class BooleanVar(Variable):
    def __init__(s, master=None, value=False): super().__init__(master, value)
    def get(s): return bool(s.v)
class PhotoImage:
    def __init__(self, *a, **k): self.k = k
    def subsample(self, n): return self
    def width(self): return 560
    def height(self): return 373
