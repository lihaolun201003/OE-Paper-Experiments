"""Matched null that retains the loading of every family and every height."""
from pathlib import Path as P
import os,sys,random,hashlib,json,subprocess,concurrent.futures,zipfile,time,shutil
D=P(__file__).resolve().parent;backend=D.parent/'Topology/frozen_backend.zip'
sys.path.insert(0,str(D.parent/'scripts'))
from oe_data import *
rule=j(D/'protocol.json')
def archived(seed):return (HC/'04_initial_3d_and_e5_repair/nonc4_programme'/f'E3_family_pure_sa_seed{seed}').resolve()
def worker(work,dest,seed,arm):
 work=P(work);dest=P(dest)
 orig=archived(seed)
 os.chdir(work);sys.path.insert(0,str(work))
 from four_side_1024.fanout1024.coldstart20 import run_nonc4 as n
 n.B.assert_20_height_profile('alignment')
 repo=n._nonc4();data=repo['data']
 original=orig/'assignment_plan.json';z=j(original)
 labels={int(k):int(v)for k,v in z['route_planes'].items()}
 groups=data.family_members(data.load_baseline_assignment())
 assert len(groups)==6
 plan=labels.copy();gen=random.Random(700000+seed)
 audit=[];mutable=set()
 for fam in sorted(groups):
  ids=sorted(int(t['route_id'])for t in groups[fam]);mutable.update(ids)
  vs=[labels[k] for k in ids];assert set(vs)==set(z['allocation'][fam]),(fam,vs[:3])
  shuffled=vs.copy();gen.shuffle(shuffled)
  if arm=='shuffled':plan.update(dict(zip(ids,shuffled)))
  assert Counter(vs)==Counter(plan[k]for k in ids)
  audit.append(dict(family=fam,n=len(ids),load=dict(Counter(vs)),changed=sum(labels[k]!=plan[k] for k in ids)))
 manual=set(labels)-mutable
 assert len(mutable)==656 and len(manual)==368 and all(labels[k]==plan[k]for k in manual)
 runid=f'pair_{seed}_{arm}'
 result=work/'result'
 dump(dest/'input.json',dict(assignment_seed=seed,random_seed=700000+seed,arm=arm,histograms=audit,manual_count=len(manual),source=ref(original),source_sha=sha(original),original=labels,used=plan,allocation=z['allocation'],order=z['order']))
 assert z['order']=='route_id'
 core=repo['run_nc'].run_standard(runid,plan=plan,allocation=z['allocation'],order='route_id',experiment_dir=result,log=print,budgets=(600,1200),max_iters=2,fixed_manual=True,notes=['Matched family-height load control'])
 print('routed',len(core['routes']),'failed',len(core['failed']),flush=True)
 print(n._crossings_of(result))
 audit=n._validate_dir(repo,result,print)
 print('validator',audit.get('validation_pass'),audit.get('geometry_pass'),audit.get('contract_pass'),flush=True)
def runone(base,outdir,seed,arm):
 tag=f'{seed}_{arm}'
 work=base/tag;dest=outdir/tag;work.mkdir();dest.mkdir()
 command=[sys.executable,'-B','-u',str(P(__file__).resolve()),'worker',str(work),str(dest),str(seed),arm]
 with zipfile.ZipFile(backend) as f:f.extractall(work)
 env=dict(os.environ,PYTHONHASHSEED='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
 meta=dict(seed=seed,arm=arm,perm_seed=700000+seed,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),python=sys.version,cwd=str(work),cmd=command,backend_sha256=sha(backend),source_sha256=sha(P(__file__)),protocol_sha256=sha(D/'protocol.json'),env={k:env[k]for k in ('PYTHONHASHSEED','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS')})
 dump(dest/'command.json',meta)
 t=time.perf_counter()
 with (dest/'driver.log').open('wb')as f:rc=subprocess.call(command,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT)
 meta.update(rc=rc,elapsed=time.perf_counter()-t)
 dump(dest/'command.json',meta)
 if (work/'result').exists():
  shutil.copytree(work/'result',dest/'output',ignore=shutil.ignore_patterns('plots','__pycache__'))
 print(tag,rc,r(dest/'driver.log')[-325:],flush=True)
 return rc
if __name__=='__main__':
 if sys.argv[1]=='worker':worker(sys.argv[2],sys.argv[3],int(sys.argv[4]),sys.argv[5])
 else:
  base=P(sys.argv[1]).resolve();outdir=P(sys.argv[2]).resolve()
  assert not base.exists() and not outdir.exists()
  base.mkdir(parents=True);outdir.mkdir(parents=True)
  dump(outdir/'driver.json',dict(cmd=[sys.executable,'-B','-u',*sys.argv],cwd=str(root),utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
  with concurrent.futures.ThreadPoolExecutor(max_workers=2)as pool:
   futures=[pool.submit(runone,base,outdir,seed,arm)for seed in rule['seeds']for arm in rule['arms']]
   rc=[f.result()for f in futures]
  print(rc)
  sys.exit(int(any(rc)))

