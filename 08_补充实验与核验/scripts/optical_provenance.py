"""Join native solver ledgers without adding overlapping planning rows. Verify local raw archive SHA-256 using streaming reads."""
from oe_data import *
import concurrent.futures
ph5=T/'RSoft_OPTICAL_VALIDATION_PHASE5'
old=T/'RSoft_FINAL'
def ledgers():
 groups=[];allrecords=[]
 for name,path,phase,status,solver,id0 in [
 ('Native I–IV',old/'evidence/native_run_ledger.csv','phase','status','solver','attempt_identity'),
 ('Native V',ph5/'archive/native_attempt_index.csv','stage','final_state','solver','path'),
 ('Angle controls',ra/'evidence/native_attempts.csv','phase','status','solver','source_attempt'),
 ('Spatial v3',sp/'native_simulation_ledger.csv','series','disposition','solver','attempt_dir'),
 ('GPU 2026 native',R/'NATIVE_SIMULATION_LEDGER.csv','section','status','solver','id'),
 ('Phase V log (overlap)',ph5/'execution_index.csv','stage','status',None,'job'),
 ('Angle schedule (overlap)',ra/'EXPERIMENT_STATUS.csv','phase','closeout_status','solver','case_id'),
 ('2026 schedule (overlap)',R/'EXPERIMENT_STATUS.csv','section','status','solver','id'),
 ('2026 failures (subset)',R/'FAILED_CASES.csv','section','status','solver','id')]:
  data=c(path);g=Counter();fname=ref(path)
  for lineno,x in enumerate(data,2):
   who=x[solver] if solver else 'event'
   who={'bsimw32.EXE':'BeamPROP','fullwave.exe':'FullWAVE','femsim.EXE':'FemSIM'}.get(who,who)
   key=(x[phase],who,x[status],x.get('process',''))
   g[key]+=1
   allrecords.append(dict(family=name,stage=x[phase],solver=who,state=x[status],process=x.get('process',''),key=x[id0],detail=x.get('detail') or x.get('reason') or x.get('notes') or '',return_code=x.get('return_code',x.get('rc','')),source=fname,row=lineno))
  for (p,sol,s,proc),num in sorted(g.items()):
   groups.append(dict(family=name,stage=p,solver=sol,state=s,process=proc,n=num,source=fname))
 table('optical_ledger.csv.gz',allrecords);table('optical_status.csv',groups)
 return allrecords
def checks():
 roots={1:P('仿真/RSoft_OPTICAL_VALIDATION_1024'),2:P('experiments/RSoft_OPTICAL_VALIDATION_PHASE2'),3:P('experiments/RSoft_OPTICAL_VALIDATION_PHASE3'),4:P('experiments/RSoft_OPTICAL_VALIDATION_PHASE4')}
 tasks=[]
 for v in c(old/'evidence/native_run_ledger.csv'):
  if v['input_project'] and v['input_sha256']:
   p=roots[int(v['phase'])]/v['input_project']
   if p.is_file():tasks.append(('early inputs',ref(p),p,v['input_sha256']))
 for v in c(R/'NATIVE_SIMULATION_LEDGER.csv'):
  for file,key in [('design.ind','input_sha256'),('out.mon','mon_sha256'),('out.tmn','tmn_sha256')]:
   if v[key]:
    p=R/v['evidence']/file
    assert p.resolve().is_relative_to(R.resolve())
    tasks.append(('GPU 2026 '+file,ref(p),p,v[key]))
 base=P.home()/'sp3d_1212'
 for v in c(sp/'evidence/native_files.csv.gz'):
  part=P(v['path']);assert not part.is_absolute() and '..' not in part.parts
  tasks.append(('v3 raw','SPRAW/'+part.as_posix(),base/part,v['sha256']))
 def dig(t):
  fam,name,p,h=t;size=None;calc='';error=''
  try:
   hasher=hashlib.sha256();size=p.stat().st_size
   with p.open('rb') as fd:
    for chunk in iter(lambda:fd.read(1024*1024),b''):hasher.update(chunk)
   calc=hasher.hexdigest()
  except Exception as e:error=str(e)[:250]
  return dict(archive=fam,path=name,size=size,expected=h,actual=calc,matched=calc==h,error=error)
 results=[]
 with concurrent.futures.ThreadPoolExecutor(2) as pool:
  for n,d in enumerate(pool.map(dig,tasks)):
   results.append(d)
   if n%5000==0:print(n,len(tasks),flush=True)
 table('optical_file_hashes.csv.gz',results)
 summary=pd.DataFrame(results).groupby('archive').agg(objects=('path','size'),matched=('matched','sum'),read_bytes=('size','sum'),read_errors=('error',lambda x:(x!='').sum())).reset_index()
 print(summary.to_string(index=False),flush=True)
 table('optical_files_by_source.csv',summary.to_dict('records'))
 table('optical_file_exceptions.csv',[v for v in results if not v['matched']],list(results[0]))
if __name__=='__main__':
 run_log('optical_provenance');ledgers()
 if 'full' in sys.argv:checks()
