"""Audit all archived whole-route integer proofs with their shipped checker. No project writes."""
from oe_data import *
import glob,concurrent.futures
master=OPT/'master'
dest=a/'checks/finite_libraries'
HIST=['master/core','master/hybrid','master/newest','master/slim','result']
def spawn(name,args,cwd):
 cmd=[sys.executable,'-B',*args]
 details={'start':datetime.datetime.now(datetime.timezone.utc).isoformat(),'cmd':cmd,'cwd':str(cwd.resolve()),'sha256':sha(cwd/args[0])}
 t=time.perf_counter();log=dest/(name+'.log')
 with log.open('wb')as fp:run=subprocess.run(cmd,cwd=cwd,stdout=fp,stderr=subprocess.STDOUT,env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONUTF8='1'))
 details.update(log=ref(log),seconds=time.perf_counter()-t,rc=run.returncode)
 dump(dest/(name+'.json'),details)
 print(name,run.returncode,r(log)[-118:].strip(),flush=True)
 return details
def audit(k):
 p=OPT/k
 log=spawn(p.name,['check.py',str(p.resolve())],master)
 v=j(p/'validation.json')
 data=j(p/'proof.json')
 dom=data['domains']
 options={(i+1,item['sha256'])for i,opts in enumerate(dom)for item in opts}
 flat_sha=hashlib.sha256('\n'.join('%d,%s'%x for x in sorted(options)).encode()).hexdigest()
 assert len(dom)==1024 and len(options)==v['unique_variants']
 assert v['board_sha256']==sha(p/'routes_ramp.json')
 assert v['proof_sha256']==sha(p/'proof.json')
 assert sum(min(x['lifts'] for x in opts) for opts in dom)==data['routewise_lower_bound']
 assert sum(opts[c]['lifts']for c,opts in zip(data['selected_indices'],dom))==v['lifts']
 inputs=[]
 for i,entry in enumerate(data['inputs']):
  original=(p/entry['directory']/entry['file']).resolve()
  status=original.parent/'validation.json'
  valid=j(status)
  assert sha(original)==valid['board_sha256']==entry['board_sha256']
  assert entry['lifts']==valid['lifts']
  inputs.append(dict(pool=k,source_index=i,geometry=ref(original),sha256=entry['board_sha256'],lifts=entry['lifts'],validation=ref(status),verified=valid['experimental_geometry_pass']))
 best=min(entry['lifts']for entry in inputs)
 row=dict(pool=k,reported_five=k in HIST,boards=len(inputs),options=len(options),best_input=best,relaxed=data['routewise_lower_bound'],lower=data['lower_bound'],upper=data['upper_bound'],selected=v['lifts'],savings=best-v['lifts'],witnesses=v['witnessed_conflicts'],output_length_mm=v['length_mm'],relative_to_first=v['old_lifts'],changed_vs_first=v['changed_routes'],longer_vs_first=v['routes_with_more_length'],more_lifts_vs_first=v['routes_with_more_lifts'],domains_sha256=flat_sha,geometry=ref(p/'routes_ramp.json'),sha256=v['board_sha256'],validation=ref(p/'validation.json'),proof=ref(p/'proof.json'),proof_sha=v['proof_sha256'],log=log['log'],rc=log['rc'])
 return row,options,inputs
if __name__=='__main__':
 dest.mkdir(parents=True,exist_ok=True)
 run_log('finite_library_audit')
 pools=sorted(p.parent.relative_to(OPT).as_posix()for p in OPT.rglob('proof.json'))
 assert all(k in pools for k in HIST)
 test=spawn('small_exhaustive',['test_master.py'],master)
 with concurrent.futures.ThreadPoolExecutor(2) as ex:
  data=list(ex.map(audit,pools))
 final=next(entry for entry in data if entry[0]['pool']=='result')
 seen={}
 for row,options,inputs in sorted(data,key=lambda t:(t[0]['pool']!='result',t[0]['pool'])):
  row['domain_representative']=seen.setdefault(row['domains_sha256'],row['pool'])
  row['shared_with_final']=len(final[1]&options)
  row['unique_to_pool_vs_final']=len(options-final[1])
  row['final_not_in_this_pool']=len(final[1]-options)
  row['shared_inputs']=len(set(v['sha256']for v in inputs)&set(v['sha256']for v in final[2]))
 table('finite_library_pools.csv',[v[0] for v in data])
 table('finite_library_inputs.csv',[e for _,__,items in data for e in items])
 print(len(data),len(seen),'unique domains')
 assert test['rc']==0 and all(x['rc']==0 and x['lower']==x['upper']==x['selected']for x,_,u in data)

