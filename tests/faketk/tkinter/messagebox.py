LOG=[]
def _f(name, ret):
    def f(*a, **k): LOG.append((name, a)); return ret
    return f
showinfo=_f('info',None); showwarning=_f('warn',None); showerror=_f('error',None)
askyesno=_f('yesno',True); askyesnocancel=_f('ync',False)
