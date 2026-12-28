"""No RSoft calls. Two scalar integrations per predeclared arm, no partial claim if an endpoint fails."""
import os,sys,math,time,datetime,hashlib,traceback,json,platform,concurrent.futures
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='1'
from pathlib import Path
import field,scipy,numpy as np
here=Path(__file__).resolve().parent
field.LEVELS.update(F28=field.Config(.25,.5,28,10),T28=field.Config(.25,.25,28,10),U28=field.Config(.175,.375,28,10),X28=field.Config(.125,.25,28,10))
protocol=json.loads((here/'protocol_mesh.json').read_bytes())
def save(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=lambda x:x.item(),allow_nan=False),encoding='utf8')
def hash_file(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build(entry):
 k,R,h,L=entry
 single=field.vertical(h,R*1000.)
 seq=single+([[1000.*L,0.,0.]]+single if L else [])
 return seq,field.LEVELS[k]
def job(args):
 j,entry,base=args
 k,R,h,L=entry
 tag=f'{j:02d}_{k}_R{R}_h{h}_L{L}'
 path=base/tag;path.mkdir()
 start=time.perf_counter()
 try:
  seq,cfg=build(entry);control=[[d,0.,0.] for d,kx,ky in seq]
  save(path/'input.json',dict(tag=tag,settings=field.asdict(cfg),entry=entry,seq=seq,straight=control,seed_eigen=[711,712]))
  sample,tr=field.integrate(seq,cfg,True)
  ref,blank=field.integrate(control,cfg,True)
  modes=field.basis(cfg)[2]
  np.savez_compressed(path/'raw.npz',**{'sample_'+k:v for k,v in tr.items()},**{'reference_'+k:v for k,v in blank.items()},modes=modes)
  assert abs(ref['length_um']-sample['length_um'])<1e-6
  out=dict(tag=tag,pair=entry,status='computed',elapsed_s=time.perf_counter()-start,sha256=hash_file(path/'raw.npz'),sample=sample,reference=ref)
  for m in ['fund','guided','window']:out[m+'_db']=-10*math.log10(sample[m]/ref[m])
  save(path/'result.json',out);print(tag,round(out['elapsed_s'],1),round(out['fund_db'],7),flush=True)
  return dict(tag=tag,ok=True,elapsed_s=out['elapsed_s'])
 except Exception:
  (path/'failure.log').write_text(traceback.format_exc(),encoding='utf8');print('failed',tag,flush=True)
  return dict(tag=tag,ok=False,elapsed_s=time.perf_counter()-start)
if __name__=='__main__':
 assert len(protocol['cases'])==16 and all(hash_file(here/k)==v['sha256'] for k,v in protocol['source'].items())
 dest=Path(sys.argv[1]).resolve()
 dest.mkdir(parents=True,exist_ok=False)
 save(dest/'run.json',dict(cmd=[sys.executable,'-B','-u',*sys.argv],cwd=os.getcwd(),protocol=hash_file(here/'protocol_mesh.json'),driver_sha256=hash_file(Path(__file__)),numpy=np.__version__,scipy=scipy.__version__,python=sys.version,platform=platform.platform(),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),workers=2,threads=1))
 jobs=[]
 with concurrent.futures.ProcessPoolExecutor(2) as pool:
  for z in pool.map(job,[(i+1,e,dest) for i,e in enumerate(protocol['cases'])]):
   jobs.append(z);save(dest/'disposition.json',jobs)
 assert all(v['ok'] for v in jobs)
