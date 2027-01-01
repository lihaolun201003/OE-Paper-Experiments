"""Descriptive interaction check matching the uniform missing-first sensitivity."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from study import *
from priority_solver import allowed
from concurrent.futures import ProcessPoolExecutor
import statistics,math
from scipy.stats import t
root=RESULTS/sys.argv[1];dst=BASE/'diagnostics'/sys.argv[1];before=dst/'interaction';after=dst/'interaction_priority'
def one(s):
    d=before/str(s)/'SymF'
    sub=after/str(s)/'SymF'
    if next(int(x['routed'])for x in rows(d/'progress.csv') if x['stage']=='initial')==1024:return d
    CFG['methods']['SymF']='symmetric';CFG['banks']['SymF']='F'
    if not (sub/'done.json').exists():
        shutil.copytree(d.parent/'symmetric',sub.parent/'symmetric',dirs_exist_ok=True)
        result=allowed(after,s,'SymF')
        assert sha(sub/'initial.json')==sha(d/'initial.json')
        assert len(rows(sub/'evaluations.csv'))==10240
        write(sub/'done.json',dict(result=result,files={p.name:sha(p)for p in sub.glob('*')if p.is_file()}))
        print(s,result,flush=True)
    return sub
def study():
    shutil.copytree(before/'shared/F',after/'shared/F',dirs_exist_ok=True)
    seeds=CFG['seeds'];data=[];stats=[];coverage=[]
    with ProcessPoolExecutor(6)as pool:dirs=list(pool.map(one,seeds))
    for s,u in zip(seeds,dirs):
        a=root/str(s);f=dst/'priority'/str(s)/'A2'
        if not (f/'done.json').exists():f=a/'A2'
        z=[read(x/'validation.json')for x in (a/'B0',a/'B3',u,f)]
        coverage.append(dict(seed=s,full_symmetric=rel(u),full_sa=rel(f),routed_symmetric=z[2]['routed'],routed_sa=z[3]['routed']))
        if not all(v['passed']for v in z):continue
        for k in ['crossings','crossing_pairs','transitions','length_m','mean_loss_db']:
            s0,s1,f0,f1=[v[k]for v in z]
            data.append(dict(seed=s,metric=k,symmetric_basic=s0,sa_basic=s1,symmetric_full=f0,sa_full=f1,sa_delta_basic=s1-s0,sa_delta_full=f1-f0,interaction=(f1-f0)-(s1-s0)))
    for key in sorted(set(x['metric']for x in data)):
        a=[x for x in data if x['metric']==key];n=len(a)
        u=[x['interaction']for x in a];h=float(t.ppf(.975,n-1))*statistics.stdev(u)/math.sqrt(n)
        stats.append(dict(metric=key,n=n,**{k:statistics.mean(x[k]for x in a)for k in list(a[0])[2:]},ci95_lo=statistics.mean(u)-h,ci95_hi=statistics.mean(u)+h))
    table(after/'coverage.csv',coverage);table(after/'interaction_by_seed.csv',data);table(after/'interaction_means.csv',stats)
if __name__=='__main__':study()
