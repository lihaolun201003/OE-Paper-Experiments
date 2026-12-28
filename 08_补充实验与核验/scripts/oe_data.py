from pathlib import Path as P
import os,sys,re,hashlib,json,csv,collections,subprocess,math,gzip,itertools,datetime,time,traceback
a=P(__file__).resolve().parents[1];out=a.parent;root=out.parents[2];w=root/'tmp/oe_audit_1228';os.chdir(root)
def ls(p,pat='*',n=35):print(str(p),[i.name for i in list(p.glob(pat))[:n]])
def j(p):return json.loads(p.read_bytes())
def c(p):return list(csv.DictReader((gzip.open if p.suffix=='.gz' else open)(p,'rt',encoding='utf-8-sig')))
def r(p):return p.read_text(encoding='utf-8-sig',errors='replace')
def head(d,n=400):print(str(d)[:n])
b=P('OE_Paper/Revision_03/03_Supplementary/Supporting_Data'); f=P('OE_Paper/Revision_03/02_Figures/data');R1=w/'119';R2=P('work/1130-report-materials');R3=w/'1217';J=R1/'experiments';T=R3/'experiments';M=R2/'experiments/20H_G4_MULTI_ARC_ABLATION_FINAL_1024'; H=R2/'experiments/COLD_START_20_HEIGHT_1024'; A4=H/'04_initial_3d_and_e5_repair/nonc4_programme';Z=H/'08_g4'; L=P('LOSS_AWARE_NATIVE_3D_ROUTING_1024');R=P('RSoft_2026_GPU_COMPLETE_OPTICAL_VALIDATION_1024');sp=T/'RSoft_SPATIAL_BEND_LOSS_AND_OPTIMAL_ROUTING_1024';ra=T/'RSoft_CROSSING_ANGLE_CONVERGENCE';rb=R3/'REAL512_TOPOLOGY_MIGRATION_20H_R15';V=T/'variable_bend_radius_1024'; OPT=P('experiments/optimize_1024');D8=P('experiments/direct_8204');q=a/'tables';loc=P('OpticalWaveguideRouter2D/outputs/manual_c4_new_connectivity');non=J/'non_c4_crossing_opt_1024'

import numpy as np, pandas as pd
from collections import Counter,defaultdict
from functools import lru_cache
q.mkdir(exist_ok=True)
D2=P('OpticalWaveguideRouter2D'); HC=D2/'experiments/COLD_START_20_HEIGHT_1024'
campaign=loc/'NON_C4_CROSSING_OPT_1024'
raw=loc/'NEW_MANUAL_CSV_1024_FULL_CAMPAIGN/inputs/connectivity_1024.csv'
RALL=P('RSoft_2026_GPU_COMPLETE_OPTICAL_VALIDATION_1024')
def sha(path):return hashlib.sha256(P(path).read_bytes()).hexdigest()
def dump(path,v):
 path=P(path);path.parent.mkdir(exist_ok=True,parents=True)
 path.write_text(json.dumps(v,ensure_ascii=False,indent=2,default=lambda x:x.item() if hasattr(x,'item') else str(x)),encoding='utf8')
def table(name,rows,fields=None):
 path=q/name; path.parent.mkdir(parents=True,exist_ok=True)
 if not isinstance(rows,list):rows=list(rows)
 if not fields:fields=list(dict.fromkeys(k for d in rows for k in d))
 with (gzip.open if path.suffix=='.gz' else open)(path,'wt',encoding='utf-8-sig',newline='') as fp:
  writer=csv.DictWriter(fp,fieldnames=fields,extrasaction='ignore')
  writer.writeheader();writer.writerows(rows)
 return path
def df(p):return pd.read_csv(p,encoding='utf-8-sig',float_precision='round_trip',low_memory=False)
def geom(path):
 return json.loads((gzip.open(path,'rb').read() if path.suffix=='.gz' else path.read_bytes()))['routes']
def height_steps(rr):
 for t in rr:
  heights=[float(i['z_mm']) for i in t['parts'] if i['kind']=='flat']
  for z0,z1 in zip(heights,heights[1:]):
   if z0!=z1:yield int(t['route_id']),round((z1-z0)*1000,5)
def ref(p):
 p=P(p).resolve()
 for base,name in [(a,'NEW'),(R1,'GH119'),(R3,'GH1217'),(root,'ROOT')]:
  if p.is_relative_to(base.resolve()):return name+'/'+p.relative_to(base.resolve()).as_posix()
 return p.as_posix()
def run_log(name):
 dump(a/'checks'/(name+'_invocation.json'),dict(cmd=[sys.executable,'-B',*sys.argv],cwd=str(P.cwd()),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),python=sys.version,numpy=np.__version__,pandas=pd.__version__,sha256=sha(sys.argv[0])))

