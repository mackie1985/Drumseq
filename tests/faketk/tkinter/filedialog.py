NEXT=[]
def _p(*a, **k): return NEXT.pop(0) if NEXT else ''
askopenfilename=asksaveasfilename=askdirectory=_p
