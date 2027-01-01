"""Collect read-only source evidence. Not imported by the cold router."""
from pathlib import Path
import csv,json,gzip,zipfile,hashlib,collections,sys,os,datetime,subprocess
import openpyxl
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
EXP=ROOT/'OE-Paper-Experiments'
E=EXP/'08_补充实验与核验'
R=ROOT/'tmp/oe_audit_1228/1217/experiments'
S=ROOT/'OE_Paper/Revision_03/03_Supplementary/Supporting_Data'
F=ROOT/'OpticalWaveguideRouter2D/four_side_1024'
L=ROOT/'OpticalWaveguideRouter2D/outputs/manual_c4_new_connectivity'
T=ROOT/'work/1130-report-materials/experiments'
N=ROOT/'work/11.9-second-report-all-work/experiments'
H=ROOT/'experiments'
X=R/'RSoft_SPATIAL_BEND_LOSS_AND_OPTIMAL_ROUTING_1024'
sig='a4c9333742e46dbd3531b35ede0aa411c493515a2e57c33f8c30af06224f5dd1'
def read(p):return json.loads(p.read_bytes())
def rel(p):return p.relative_to(ROOT).as_posix()
def digest(p):
 h=hashlib.sha256()
 with p.open('rb')as f:
  while v:=f.read(2**20):h.update(v)
 return h.hexdigest()
def rows(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(path,v):path.write_text(json.dumps(v,indent=2,ensure_ascii=False,default=str),encoding='utf8')
def save(p,rs):
 with (HERE/p).open('w',encoding='utf-8-sig',newline='') as f:
  d=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rs for k in r)));d.writeheader();d.writerows(rs)
def fingerprint(p):return dict(path=rel(p),size=p.stat().st_size,sha256=digest(p))
def table_audit():
 meta={}
 for p in sorted(EXP.glob('0[1-7]*')):
  d=meta[p.name]=fingerprint(p)
  if p.suffix=='.xlsx':
   w=openpyxl.load_workbook(p,read_only=True,data_only=True)
   tabs=d['tabs']={}
   for s in w:
    v=list(s.values); tabs[s.title]=dict(rows=len(v),cols=max(map(len,v)),filled=sum(x is not None for r in v for x in r),first_nonblank=next(str(x)[:180] for rr in v for x in rr if x is not None))
   w.close()
  elif p.suffix=='.csv':
   data=rows(p);d.update(rows=len(data),ids=collections.Counter(x['Experiment ID'] for x in data))
  else:
   txt=p.read_text(encoding='utf-8-sig');d.update(lines=len(txt.splitlines()),sections=[x for x in txt.splitlines() if x.startswith('## ')])
 write(HERE/'mapping_checks.json',meta)
 def ends(p):
  return {tuple(sorted(tuple(r[t+'_'+k] for k in ('connector','row','column')) for t in ('source','target'))) for r in rows(p)}
 primary=L/'NEW_MANUAL_CSV_1024_FULL_CAMPAIGN/inputs/connectivity_1024.csv'
 ref=ends(primary); asserts=[]
 for p in [primary,S/'connections.csv',E/'P0/input/connectivity_1024.csv',L/'inputs/connectivity_1024.csv']:
  a=ends(p)
  asserts.append(dict(**fingerprint(p),pairs=len(a),endpoints=len({c for pair in a for c in pair}),matches=len(a&ref),use=digest(p)==sig))
 assert sum(d['use'] for d in asserts)==3 and len(ref)==1024
 save('netlist_comparison.csv',asserts)
 # Validate the referenced evidence without following file-system links outside the project.
 stats={};matched=collections.Counter()
 for item in rows(next(EXP.glob('06_*.csv'))):
  k=item['路径（前缀见 08 README）'];refsha=item['文件 SHA-256']
  if (k,refsha) in stats:continue
  base,_,name=k.partition('/')
  source={'ROOT':ROOT,'NEW':E}.get(base)
  p=(source/name).resolve() if source else None
  record=dict(reference=k,expected=refsha,observed='',status='external_or_snapshot',id=item['Experiment ID'])
  if p and p.is_relative_to(ROOT):
   if p.is_file():
    record['observed']=digest(p);record['status']='match' if refsha==record['observed'] else 'different'
   else:record['status']='absent_at_old_path'
  stats[k,refsha]=record;matched[record['status']]+=1
 save('evidence_check.csv',list(stats.values()))
 print('Unique evidence file references',matched,flush=True)
def code_checks():
 anchors={'AutoRouter-decompiled':ROOT/'work/autorouter-upload-20261019','OpticalWaveguideRouterNative3D':ROOT/'OpticalWaveguideRouterNative3D','11.9-second-report-all-work':N.parent,'1130-report-materials':T.parent,'1217-report-materials':R.parent,'OE_Paper':ROOT/'OE_Paper','OE-Paper-Experiments':EXP}
 seen=[]
 for name in ('remote_files','remote_other'):
  for record in read(HERE/(name+'.json')):
   p=anchors[record['repo']]/record['path']
   d={key:value for key,value in record.items() if key!='excerpt'}
   if p.is_file():
    b=p.read_bytes()
    def blob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
    d.update(**{f'local_{k}':v for k,v in fingerprint(p).items()},comparison='identical' if blob(b)==d.get('blob') else 'LF' if blob(b.replace(b'\r\n',b'\n'))==d.get('blob') else 'different_or_unavailable')
   else:d['comparison']='no_local_at_path'
   seen.append(d)
 save('git_blob_checks.csv',seen)
 groups=[
 ('legacy2D',anchors['AutoRouter-decompiled']/'OpticalWaveguideRouter2D/_reference','problem_graph.py'),
 ('native',anchors['OpticalWaveguideRouterNative3D']/'src/native3d','search/astar.py multinet/sequential.py multinet/reroute.py'),
 ('11.9',N,'non_c4_crossing_opt_1024/code/assign_opt.py native_3d_joint_opt_1024/code/joint_reroute.py native_3d_joint_opt_1024/code/excursion2.py'),
 ('11.30',T/'COLD_START_20_HEIGHT_1024','code_snapshot/coldstart20/run_initial.py code_snapshot/coldstart20/run_nonc4.py code_snapshot/coldstart20/run_g4.py 02_annealing/selection.json'),
 ('local',F,'fanout1024/layer2d.py fanout1024/nonc4/assign_opt.py fanout1024/xyzrouter/validate_xyz.py d56/index.py conflicts.py'),
 ('P0',E/'P0','raw.py run.py check.py protocol.json cold/runs.csv'),
 ('P0 kernels',E/'P0/code',' '.join(p.relative_to(E/'P0/code').as_posix() for p in (E/'P0/code').rglob('*') if p.suffix in ('.py','.cpp'))),
 ('rechecks',E,'P1/factorial.cpp P1/protocol.json Topology/matched.py Alignment/run.py ArcCut/recover.py Warm/sweep.cpp Turns/protocol.json Library/check_selection.py Library/replay.py Library/inputs.zip Library/devices.zip scripts/reprice.py tables/topology.csv tables/turns_20_arms.csv tables/boards.csv'),
 ('local_search',H,'zero_crossing_1024/weave.cpp zero_crossing_1024/reproduce.py direct_8204/turns/turns.py direct_8204/turns/run.py ten_ideas_1024/corridor/bands.cpp ten_ideas_1024/ramp/ramp.py optimize_1024/rebuild.py optimize_1024/geometry.py optimize_1024/search.cpp optimize_1024/chain.cpp optimize_1024/merge/merge.py optimize_1024/master/solve.py optimize_1024/master/check.py optimize_1024/result/validation.json'),
 ('12.17',R,'variable_bend_radius_1024/02_engine/vbr/router.py variable_bend_radius_1024/02_engine/vbr/geometry.py LOSS_AWARE_NATIVE_3D_ROUTING_1024/proxy.py LOSS_AWARE_NATIVE_3D_ROUTING_1024/experiment.py INCLINED_TURNS_1024/direct_8204/turns/run.py ZERO_CROSSING_1024/master/solve.py RSoft_CROSSING_ANGLE_CONVERGENCE/experiment_matrix.csv RSoft_2026_GPU_COMPLETE_OPTICAL_VALIDATION_1024/EXPERIMENT_STATUS.csv'),
 ('optics',X,'scripts/opt_problem.py scripts/opt_solve.py scripts/acceptance.py scripts/board.py scripts/build_db.py 01_geometry_extraction/centerlines.json 01_geometry_extraction/planar_domains.csv'),
 ('paper',S,'connections.csv curve_metrics.py replay.py device_library.csv.gz library_costs.csv.gz crossing_nodes.csv library_lineage.csv library_sources.csv')]
 out=[]
 for label,base,names in groups:
  for name in names.split():
   p=base/name
   if not p.is_file():out.append(dict(group=label,path=rel(p),status='missing'));continue
   d=dict(group=label,status='read',**fingerprint(p))
   if p.suffix in ('.cpp','.py'):
    import re
    lines=p.read_text('utf-8-sig',errors='replace').splitlines()
    expr=r'^(?:def |class |struct |void |int |double |bool |inline \w+ )(\w+)'
    d.update(lines=len(lines),symbols=' '.join(f'{m[1]}@{i}' for i,s in enumerate(lines,1) if (m:=re.search(expr,s))))
   out.append(d)
 save('source_fingerprints.csv',out)
 print('inspected',len(out),'missing', [r['path'] for r in out if r['status']=='missing'])
def protect():
 dest=HERE/'protected_before.csv'
 if not dest.exists():
  files=[p for p in (ROOT/'OE_Paper').rglob('*') if p.is_file() and '.git' not in p.parts]
  files.extend(ROOT/x['path'] for x in rows(HERE/'source_fingerprints.csv') if x['status']=='read' and not x['path'].startswith('OE_Paper/'))
  files.extend([p for p in EXP.glob('0[1-7]*')if p.is_file()])
  save(dest.name,[fingerprint(p) for p in sorted(set(files))])
 else:
  old=rows(dest)
  changes=[x['path'] for x in old if not (ROOT/x['path']).is_file() or digest(ROOT/x['path'])!=x['sha256']]
  write(HERE/'protection_check.json',dict(utc=str(datetime.datetime.now(datetime.timezone.utc)),checked=len(old),changed=changes))
  print('Protected files:',len(old),'changed',len(changes))
if __name__=='__main__':
 if '--check' not in sys.argv:code_checks();table_audit()
 protect()
