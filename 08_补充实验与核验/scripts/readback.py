"""Read-only roundtrip of individual route, curve, field and stress ledgers."""
from oe_data import *
from check_archives import check
import concurrent.futures
v3=P.home()/'.codex/worktrees/sp3d/1217-report-materials/experiments/RSoft_SPATIAL_BEND_LOSS_AND_OPTIMAL_ROUTING_1024'
spold=P.home()/'sp3d_1212'
od=w/'readback/data'
def compare(p):
 original=f/p.name
 d=dict(extract=p.name,source=ref(original),size=p.stat().st_size,computed=sha(p),frozen=sha(original) if original.is_file() else None)
 if d['frozen']==d['computed']: d.update(result='identical')
 elif not original.is_file():d.update(result='no published counterpart')
 else:
  try:
   if p.suffix=='.npz':
    new=np.load(p);prev=np.load(original)
    assert set(new)==set(prev)
    for k in new:np.testing.assert_equal(new[k],prev[k])
   elif p.suffix=='.json':
    assert j(p)==j(original)
   else:pd.testing.assert_frame_equal(df(p),df(original),rtol=1.e-10,atol=1.e-11,check_dtype=False)
   d.update(result='numerically equal')
  except Exception as e:d.update(result='review',details=str(e)[:300])
 return d
if __name__=='__main__':
 run_log('readback')
 refs=[]
 for row in c(b/'source_manifest.csv'):
  p=P(row['source']);h=sha(p) if p.is_file() else ''
  refs.append(dict(**row,actual=h,match=h==row['sha256']))
 table('frozen_sources.csv',refs)
 print('matched hashes',sum(i['match'] for i in refs),len(refs),flush=True)
 od.mkdir(exist_ok=True,parents=True)
 jobs=[]
 for name in ['geometry','optics','stress','output']:
  args=['extract_'+name+'.py',('--root' if name=='geometry' else '--project'),str(root),'--output',str(od)]
  if name in ['optics','stress']:args+=['--v3',str(v3)]
  if name=='optics':args+=['--sp3d',str(spold)]
  jobs.append(('extract_'+name,(f.parent/'code').resolve(),args))
 with concurrent.futures.ThreadPoolExecutor(2) as pool:result=list(pool.map(check,jobs))
 checks=[compare(p) for p in sorted(od.iterdir()) if p.is_file()]
 table('derived_readback.csv',checks)
 print(Counter(x['result'] for x in checks))
