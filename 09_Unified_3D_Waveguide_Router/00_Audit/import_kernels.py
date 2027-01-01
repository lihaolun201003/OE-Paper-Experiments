"""One-time import from local, hash-audited material. No cold launch calls this script."""
from inspect_sources import *
import shutil,math
C=E/'P0/code'
def w(name,txt):
 d=HERE.parent/name;d.parent.mkdir(exist_ok=True,parents=True)
 if d.exists():raise FileExistsError(d)
 d.write_text(txt,encoding='utf8')
def part(q,a,b):
 return '\n'.join((C/q).read_text('utf-8-sig').splitlines()[a-1:b])+'\n\n'
def cp(src,name):
 d=HERE.parent/name;d.parent.mkdir(exist_ok=True,parents=True)
 if d.exists():raise FileExistsError(d)
 shutil.copyfile(src,d)
cp(E/'P0/input/connectivity_1024.csv','01_Inputs/connections.csv')
cp(S/'device_library.csv.gz','05_Optical_Model/devices.csv.gz')
cp(S/'crossing_nodes.csv','05_Optical_Model/crossing_nodes.csv')
# Preserve a separate copy of the exact frozen controls, never imported by the generator.
cp(E/'Library/inputs.zip','01_Inputs/frozen/inputs.zip')
cp(S/'library_costs.csv.gz','01_Inputs/frozen/check_prices.csv.gz')
cp(S/'curve_metrics.py','06_Validation/curve_metrics.py')
cp(F/'conflicts.py','06_Validation/strict/conflicts.py')
cp(F/'d56/index.py','06_Validation/strict/d56/index.py')
w('06_Validation/strict/__init__.py','')
w('06_Validation/strict/d56/__init__.py','')
Z='zero_crossing_1024/certify.py'
A='elegant_3d_1024/spatial/audit.py'
B='elegant_3d_1024/spatial/skew.py'
M='optimize_1024/master/solve.py'
txt='''"""Pure continuous-curve predicates from the P0 audit snapshots. See 00_Audit/import_kernels.py."""
from __future__ import annotations
import math, re, sys
from collections import Counter
from fractions import Fraction
from dataclasses import dataclass
import numpy as np
import shapely
GUARD=1e-9
MAX_NODES=4096
HALF=math.pi/2
K = (0.,0.,1.)
LEVELS = {(50*k-325)/1000 for k in range(20)}
g=sys.modules[__name__]
'''
txt+=part(Z,34,211)+part(B,81,86)+part(B,134,135)+part(B,201,202)+part(B,221,271)
txt+=part('ten_ideas_1024/ramp/ramp.py',72,83)+part(A,11,14)
txt+=part(A,81,162).replace('def expand(','def expand_ordinary(')
txt+=part(M,27,150).replace('g.expand(','expand_ordinary(')
w('06_Validation/continuous.py',txt)
w('02_Router/returns.py','"""Interval solver from P0/corner.py, without any solution data."""\nfrom bisect import bisect_left\n'+part('optimize_1024/proof/corner.py',130,171))
w('03_Geometry/tangents.py',(C/'direct_8204/tangents.py').read_text('utf8').replace('from paths import line, simple','from primitives import line, simple'))
q='zero_crossing_1024/paths.py'
src=(C/q).read_text('utf8')
w('03_Geometry/primitives.py','"""Analytic R15 primitives extracted from the archived netlist solver."""\nfrom math import atan2, cos, sin, pi, acos, dist\n'+src[src.index('def heights'):src.index('def paths(')]+src[src.index('def point'):src.index('def restore')])
q='ten_ideas_1024/corridor/bands.cpp'
w('02_Router/primitives.hpp','#pragma once\n// Circular and R15 vertical-arc kernels, from P0 corridor/bands.cpp\n'+part(q,1,45).split('struct Bar')[0]+'constexpr int N=1024;\n'+'struct Bar{double lo,hi;};\n'+part(q,95,114))
# Strip all world coordinates, board names, endpoint numbers and occurrence information.
bank={}
for key,t in read(X/'01_geometry_extraction/centerlines.json').items():
 if t['kind'] not in ('skew_turn','through_ramp'):continue
 s=t['stats']
 if int(s['n_inclined_arcs'])<1 or abs(s['theta_xy_net_deg'])<.01:continue
 a=s['start_mm'];cx,cy,_=s['t_in']
 def local(p):
  x,y,z=[o-v for o,v in zip(p,a)]
  return [cx*x+cy*y,-cy*x+cx*y,z]
 seq=[]
 for o in t['analytic']:
  d=dict(kind=o['kind'],start=local(o['p']),end=local(o['q']))
  if o['center'] is not None:d.update(center=local(o['center']),radius_mm=o['radius_mm'],sweep_rad=o['angle_rad'])
  seq.append(d)
 bank[key]=dict(kind=t['kind'],turn=math.radians(s['theta_xy_net_deg']),dz=round(s['dz_um']/50),pieces=seq,sequence=t['sequence'])
w('05_Optical_Model/registered_local.json',json.dumps(bank,separators=(',',':'),allow_nan=False))
print('Local spatial devices',collections.Counter(v['kind'] for v in bank.values()))
