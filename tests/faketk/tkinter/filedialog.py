NEXT=[]
def _p(*a, **k): return NEXT.pop(0) if NEXT else ''
askopenfilename=asksaveasfilename=askdirectory=_p
def askopenfilenames(*a, **k):
    v = NEXT.pop(0) if NEXT else ()
    return tuple(v) if isinstance(v, (list, tuple)) else (v,)
