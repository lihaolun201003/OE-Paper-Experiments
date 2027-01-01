"""One-time source extraction, not called by any routing experiment."""
from pathlib import Path
import sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
p=BASE.parent
codes=[(p/'OE-Paper-Experiments/08_补充实验与核验/P0/code/elegant_3d_1024/spatial/skew.py',81,203),
       (p/'experiments/optimize_1024/merge/kernel.py',29,130),(p/'experiments/optimize_1024/merge/bend.py',5,60)]
hdr='''"""Analytic shapes imported for unpriced local stress tests. See 00_Audit/window_sources.csv."""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
import math,sys
from wg import require
from continuous import add,sub,dot,cross
R=15.
MIN_SLOPE=.0005
K=(0.,0.,1.)
HALF=math.pi*.5
g=sys.modules[__name__]
'''
def extract():
    s=hdr
    for f,a,b in codes:
        s+='\n\n'+'\n'.join(f.read_text('utf-8-sig').splitlines()[a-1:b])+'\n'
    table(BASE/'00_Audit/window_sources.csv',[dict(file=str(f),first=a,last=b,sha256=sha(f))for f,a,b in codes])
    atomic(BASE/'03_Geometry/free_shapes.py',s.encode())
if __name__=='__main__':extract()
