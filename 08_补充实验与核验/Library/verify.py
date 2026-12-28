"""LIB-03. Reread both certificates, form the common set, and verify matching bounds.
The historical wide pool serves only as a superset of the ablated domain.
Run with --out to write a new report folder. The original data remain read-only."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sys,os,datetime,json,csv,hashlib,tempfile,zipfile,gzip,subprocess,time,argparse,traceback,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'scripts'))
from restore_snapshots import digest,unpack,records
def j(p):return json.loads(p.read_bytes())
def canonical(r):return hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False),encoding='utf8')
def csvout(p,rows):
 with (gzip.open if p.suffix=='.gz'else open)(p,'wt',encoding='utf-8-sig',newline='')as f:
  w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
def launch(root,target,tag,args):
 cmd=[sys.executable,'-B',*map(str,args)]
 stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
 t=time.monotonic()
 with (target/(tag+'.log')).open('wb')as f:
  ret=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,cwd=root,env={**os.environ,'PYTHONUTF8':'1','OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1'})
 dump(target/(tag+'.json'),dict(cmd=cmd,rc=ret.returncode,cwd=str(root),start=stamp,seconds=time.monotonic()-t,script_sha256=digest(Path(cmd[2]))))
 if ret.returncode:raise RuntimeError('See '+tag+'.log')
 print(tag,'checked',flush=True)
def compute(tmp,out):
 cfg=j(here/'protocol.json')
 archive=here/'inputs.zip'
 assert digest(archive)==j(here/'archive.json')['input']
 assert digest(here/'files.csv')==j(here/'archive.json')['manifest']
 with zipfile.ZipFile(archive)as z:unpack(z,tmp)
 for v in records(here/'files.csv'):assert digest(tmp/v['file'])==v['sha256']
 for k,h in cfg['inputs'].items():assert digest(tmp/k[5:])==h
 base=tmp/'experiments/optimize_1024'
 read=base/'master/check.py'
 folders={k:base/cfg['sets'][k] for k in ('W','F')}
 book={k:j(d/'proof.json') for k,d in folders.items()}
 def run(k):
  launch(tmp,out,'proof_'+k,[read,folders[k]])
 with ThreadPoolExecutor(2) as pool:list(pool.map(run,folders))
 # Recreate the entire domains from raw route objects independently of the proof reader.
 raw={}
 cert={}
 piecehash={}
 for k,pr in book.items():
  cert[k]={(rid,op['sha256']):dict(lifts=op['lifts'],sources=op['sources'],idx=ix)for rid,group in enumerate(pr['domains'],1)for ix,op in enumerate(group)}
  assert len(cert[k])==pr['unique_routes']
  raw[k]={}
  for ordinal,record in enumerate(pr['inputs']):
   path=folders[k]/record['directory']/record['file']
   assert digest(path)==record['board_sha256']
   routes=j(path)['routes']
   assert sorted(r['route_id']for r in routes)==list(range(1,1025))
   for r in routes:
    key=r['route_id'],canonical(r)
    piecehash[key]=canonical(r['parts'])
    raw[k].setdefault(key,[]).append(ordinal)
  assert raw[k]=={key:item['sources'] for key,item in cert[k].items()}
 W,F=set(raw['W']),set(raw['F']);C=F&W
 assert len(F-C)==1
 special,=F-C
 assert special[0]==741
 assert piecehash[special]not in {piecehash[v]for v in W if v[0]==741}
 assert all(cert['F'][key]['lifts']==cert['W'][key]['lifts']for key in C)
 def cost(key):return (cert['F'].get(key)or cert['W'][key])['lifts']
 columns=[]
 for key in sorted(W|F):
  columns.append(dict(route_id=key[0],route_sha256=key[1],parts_sha256=piecehash[key],lifts=cost(key),in_F=key in F,in_W=key in W,in_C=key in C,removed=key==special,F_index=cert['F'].get(key,{}).get('idx',''),W_index=cert['W'].get(key,{}).get('idx','')))
 csvout(out/'candidate_membership.csv.gz',columns)
 assert {x[0]for x in C}==set(range(1,1025))
 allowed={'C':C,'F':F,'selected':F}
 check=here.parent/'Warm/warmcheck.py'
 verified={};choices={}
 for arm,key in cfg['witnesses'].items():
  p=base/key
  src=p/'routes_ramp.json'
  assert j(p/'validation.json')['board_sha256']==digest(src)
  dest=out/arm;dest.mkdir()
  shutil.copyfile(src,dest/'routes.json')
  launch(tmp,out,'geometry_'+arm,[check,dest/'routes.json','20'])
  case=j(dest/'validation.json')
  assert case['passed']and case['routed']==1024 and case['crossings']==case['unresolved']==case['violations']==0
  data=j(src)['routes']
  selected={(item['route_id'],canonical(item)) for item in data}
  assert len(selected)==1024 and selected<=allowed[arm]
  assert sum(cost(i)for i in selected)==case['lifts']
  choices[arm]=dict(selected)
  verified[arm]=dict(source=key,sha256=digest(src),lifts=case['lifts'],length_mm=case['length_mm'],route741=choices[arm][741],max_step_um=case['max_height_change_um'],minimum_3d_radius_mm=case['min_3d_radius_mm'],crossings=case['crossings'],verified=case['passed'])
 assert [i for i in sorted(choices['C'])if choices['C'][i]!=choices['F'][i]]==[741]
 assert choices['F'][741]==special[1]==choices['selected'][741]
 csvout(out/'witnesses.csv',[dict(arm=k,**v)for k,v in verified.items()])
 csvout(out/'selections.csv',[dict(route_id=i,C=choices['C'][i],F=choices['F'][i],final=choices['selected'][i],lift_C=cost((i,choices['C'][i])),lift_F=cost((i,choices['F'][i])),lift_final=cost((i,choices['selected'][i])))for i in range(1,1025)])
 lower={k:v['lower_bound'] for k,v in book.items()}
 assert verified['C']['lifts']==lower['W'] and verified['F']['lifts']==verified['selected']['lifts']==lower['F']
 delta=lower['W']-lower['F']
 assert delta>0
 stats=dict(W=len(W),F=len(F),common=len(C),only_W=len(W-C),only_F=len(F-C),removed_id=special[0],removed_route_sha=special[1],removed_parts_sha=piecehash[special],removed_lifts=cost(special),route741_options_before=sum(x[0]==741 for x in F),route741_options_after=sum(x[0]==741 for x in C),changed=[741],F_count=lower['F'],C_lower_from_superset=lower['W'],C_upper_from_witness=verified['C']['lifts'],increase=delta,source_zero_based=cert['F'][special]['sources'],witnesses=verified,proof='C is a subset of W. Every C assignment is in W, with unchanged incompatibilities and cost. The verified W lower bound applies to C. A feasible input attains it in C. The full F certificate has a lower optimum. Every optimum in F must therefore use the excluded route.',scope='Post hoc exact necessity in this library for the transition-count minimum. No uniqueness of the board and no necessity outside F.')
 dump(out/'result.json',stats)
 print('W, F, C',len(W),len(F),len(C),'removed route',special[0],'minimum without and with',lower['W'],lower['F'])
if __name__=='__main__':
 if not __debug__:raise SystemExit('Do not run with -O')
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--out',type=Path,required=True)
 out=ap.parse_args().out.resolve()
 out.mkdir(parents=True,exist_ok=False)
 dump(out/'invocation.json',dict(cmd=[sys.executable,'-B',*sys.argv],python=sys.version,start=datetime.datetime.now(datetime.timezone.utc).isoformat(),cwd=str(Path.cwd()),protocol=digest(here/'protocol.json'),script=digest(Path(__file__))))
 try:
  with tempfile.TemporaryDirectory(prefix='oe_lib03_')as folder:compute(Path(folder),out)
 except Exception:
  (out/'failure.log').write_text(traceback.format_exc(),encoding='utf8')
  raise

