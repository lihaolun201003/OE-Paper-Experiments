"""Generate integer certificates or replay them without loading a solver."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from wg import *
from count_bound import certify
import argparse,traceback
def domains(name):
    base=RESULTS/name
    if (base/'locked.json').exists():
        for k,j in read(base/'tasks.json').items():
            if j['kind'] in ('select','frozen'):yield base/k
    else:
        for k in read(base/'lock.json')['order']:yield base/k/'fresh'
def run(names,out,generate=True,partial=False):
    results=[];missing=[];fail=[];seen=0
    for name in names:
        for d in domains(name):
            if not (d/'summary.json').exists():
                missing.append(rel(d));continue
            q=out/d.relative_to(RESULTS)
            try:
                z=certify(d,q,generate)
                results+=z;seen+=1
                print(seen,rel(d),[a['nodes'] for a in z],flush=True)
            except Exception:
                error=dict(utc=timestamp(),library=rel(d),trace=traceback.format_exc())
                print(error,flush=True);fail.append(error)
    tag='_'.join(names)+('_generation' if generate else '_verification')
    table(out/(tag+'.csv'),results)
    log=dict(libraries=seen,proofs=len(results),problems=fail,missing=missing)
    write(out/(tag+'.json'),log)
    require(not fail and (not missing or partial),'certificate job not complete')
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaign',nargs='+',default=['formal'])
    p.add_argument('--out',type=Path,default=RESULTS/'integer_proofs')
    p.add_argument('--check-only',action='store_true');p.add_argument('--partial',action='store_true')
    args=p.parse_args()
    run(args.campaign,ensure(args.out),not args.check_only,args.partial)
