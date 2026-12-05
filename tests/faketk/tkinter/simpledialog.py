def askinteger(*a, **k): return k.get('initialvalue', 1)
def askstring(*a, **k): return 'テスト名'
ANSWERS = []
def askfloat(*a, **k): return ANSWERS.pop(0) if ANSWERS else k.get('initialvalue')
_askstring = askstring
def askstring(*a, **k): return ANSWERS.pop(0) if ANSWERS else _askstring(*a, **k)
